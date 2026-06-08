import os
import configparser
import os
from typing import Any, Dict, List, Optional

import docker

from besser.BUML.metamodel.structural import DomainModel
from besser.generators import GeneratorInterface
from besser.generators.backend.docker_files import generate_docker_files
from besser.generators.json.policy_json_generator import PolicyJSONGenerator
from besser.generators.pydantic_classes import PydanticGenerator
from besser.generators.rest_api import RESTAPIGenerator
from besser.generators.sql_alchemy import SQLAlchemyGenerator


_ALLOWED_HTTP_METHODS = ["GET", "POST", "PUT", "DELETE"]


class BackendGenerator(GeneratorInterface):
    """
    BackendGenerator implements GeneratorInterface and generates
    backend code with a REST API using FastAPI framework,
    SQLAlchemy and a Pydantic model based on the input B-UML model.

    Args:
        model (DomainModel): The B-UML model.
        http_methods (list[str] | None): HTTP methods to expose. Defaults to all.
        nested_creations (bool): Link strategy for request payloads.
        output_dir (str | None): Output folder for generated code.
        docker_image (bool): Whether to generate/push a Docker image.
        docker_config_path (str | None): Optional path to docker config file.
    """

    # NOTE: Signature kept for backward compatibility.
    # pylint: disable=too-many-arguments
    def __init__(
        self,
        model: DomainModel,
        http_methods: Optional[List[str]] = None,
        nested_creations: bool = False,
        output_dir: Optional[str] = None,
        docker_image: bool = False,
        docker_config_path: Optional[str] = None,
        policy_model: Any = None,
    ):
        super().__init__(model, output_dir)
        self.policy_model = policy_model
        if not http_methods:
            http_methods = _ALLOWED_HTTP_METHODS
        else:
            http_methods = [method for method in http_methods if method in _ALLOWED_HTTP_METHODS]
        self.http_methods = http_methods
        self.nested_creations = nested_creations
        self.docker_image = docker_image
        self.docker_config_path = docker_config_path
        self.config = self.load_config()

    def load_config(self) -> Optional[Dict[str, str]]:
        """
        Loads the configuration from the specified config file path if provided.

        Returns:
            dict: A dictionary containing the Docker configuration, or None if the
            config file path is not provided or file not found.
        """
        if not self.docker_config_path:
            print("No configuration docker file.")
            return None

        if not os.path.exists(self.docker_config_path):
            print(f"Configuration file not found at path: {self.docker_config_path}")
            return None

        config = configparser.ConfigParser()
        config.read(self.docker_config_path)
        return {
            "docker_username": config.get("DEFAULT", "docker_username"),
            "docker_password": config.get("DEFAULT", "docker_password"),
            "docker_image_name": config.get("DEFAULT", "docker_image_name"),
            "docker_repository": config.get("DEFAULT", "docker_repository"),
            "docker_tag": config.get("DEFAULT", "docker_tag"),
            "docker_port": config.get("DEFAULT", "docker_port"),
        }

    def _ensure_backend_folder(self) -> str:
        if self.output_dir is not None:
            backend_folder_path = self.output_dir
        else:
            backend_folder_path = os.path.join(os.path.abspath(""), "output_backend")

        os.makedirs(backend_folder_path, exist_ok=True)
        print(f"Backend folder created at {backend_folder_path}")
        return backend_folder_path

    def _resolve_docker_port(self) -> int:
        if not self.config:
            return 8000
        try:
            return int(self.config["docker_port"])
        except (KeyError, TypeError, ValueError):
            return 8000

    def _generate_backend_artifacts(self, backend_folder_path: str, docker_port: int) -> None:
        rest_api = RESTAPIGenerator(
            model=self.model,
            http_methods=self.http_methods,
            nested_creations=self.nested_creations,
            output_dir=backend_folder_path,
            backend=True,
            port=docker_port,
        )
        rest_api.generate()

        SQLAlchemyGenerator(model=self.model, output_dir=backend_folder_path).generate()

        PydanticGenerator(
            model=self.model,
            output_dir=backend_folder_path,
            backend=True,
            nested_creations=self.nested_creations,
        ).generate()

        if self.policy_model is not None:
            PolicyJSONGenerator(
                model=self.policy_model,
                output_dir=backend_folder_path,
            ).generate()
            print(f"policies.json generated at {backend_folder_path}")

    def _write_dockerfile(self, backend_folder_path: str, docker_port: int) -> None:
        dockerfile_content = f"""
        FROM python:3.9-slim
        WORKDIR /app

        COPY main_api.py /app
        COPY pydantic_classes.py /app
        COPY sql_alchemy.py /app

        RUN pip install requests==2.31.0
        RUN pip install fastapi==0.110.0
        RUN pip install pydantic==2.6.3
        RUN pip install uvicorn==0.28.0
        RUN pip install SQLAlchemy==2.0.29
        RUN pip install httpx==0.27.0

        EXPOSE {docker_port}
        CMD ["python", "main_api.py"]
        """

        dockerfile_path = os.path.join(backend_folder_path, "Dockerfile")
        with open(dockerfile_path, "w", encoding="utf-8") as dockerfile:
            dockerfile.write(dockerfile_content)

    def _docker_full_image_name(self) -> str:
        image_name = self.config["docker_image_name"]
        repository = self.config["docker_repository"]
        tag = self.config["docker_tag"]
        return f"{repository}/{image_name}:{tag}"

    def _docker_login(self, client: docker.DockerClient) -> None:
        client.login(
            username=self.config["docker_username"],
            password=self.config["docker_password"],
        )

    def generate(self):
        """
        Generates backend code based on the provided B-UML model and saves it to
        the specified output directory.
        If the output directory was not specified, the code generated will be
        stored in the <current directory>/output_backend folder.

        Returns:
            None, but stores the generated code as files main_api.py,
            sql_alchemy.py and pydantic_classes.py.
        """
        backend_folder_path = self._ensure_backend_folder()
        docker_port = self._resolve_docker_port()
        self._generate_backend_artifacts(backend_folder_path, docker_port)

        if self.docker_image:
            if self.config:
                self.build_and_push_docker_image(backend_folder_path)
            else:
                generate_docker_files(backend_folder_path)

    def build_and_push_docker_image(self, backend_folder_path):
        """
        Builds and pushes the Docker image based on the provided backend folder path.

        Args:
            backend_folder_path (str): The path to the backend folder containing the generated code.

        Returns:
            None
        """
        docker_port = self._resolve_docker_port()

        self._write_dockerfile(backend_folder_path, docker_port)
        full_image_name = self._docker_full_image_name()

        # Create docker client
        client = docker.from_env()

        # Create docker image
        _, build_logs = client.images.build(path=backend_folder_path, rm=True, tag=full_image_name)

        for log in build_logs:
            print(log)

        # Docker login
        self._docker_login(client)

        # Push Docker image
        resp = client.api.push(full_image_name, stream=True, decode=True)
        for line in resp:
            print(line)
