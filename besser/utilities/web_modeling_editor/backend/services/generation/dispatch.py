"""Run the generator a request names on the diagram(s) it needs.

``generate_from_diagram`` serves ``/generate-output`` and
``generate_from_project`` serves ``/generate-output-from-project``. Both
dispatch on the generator's registry entry (``category``,
``required_diagram_type``, ``output_type``); the generators that read their
own options from the request config have a builder in
``_CLASS_DIAGRAM_BUILDERS``. Bad input raises ``ValidationError`` /
``ConversionError`` (HTTP 400, see ``routers/error_handler.py``).

Policy integration: web app generation builds backend RBAC and GUI-level
access-control policies from the class diagram's per-class matrices and the
GUI diagram's guiPolicy field (see policy_diagram_processor.py and
gui_policy_diagram_processor.py).
"""

import asyncio
import io
import importlib
import importlib.util
import json
import logging
import os
import re
import shutil
import tempfile
import uuid
from typing import Optional

try:
    from besser.utilities.secret_redaction import sanitize_config
except ImportError:
    _SENSITIVE_KEYS = {'api_key', 'openai_api_key', 'secret', 'password', 'token', 'apikey', 'api-key'}
    def sanitize_config(config: dict) -> dict:
        return {k: '***' if any(s in k.lower() for s in _SENSITIVE_KEYS) else v for k, v in config.items()}

from besser.utilities.web_modeling_editor.backend.config import (
    SUPPORTED_GENERATORS,
    get_generator_info,
    get_nn_filename,
    is_generator_supported,
)
from besser.utilities.web_modeling_editor.backend.constants.constants import (
    DEFAULT_DBMS,
    DEFAULT_DJANGO_APP_NAME,
    DEFAULT_DJANGO_PROJECT_NAME,
    DEFAULT_JAVA_VERSION,
    DEFAULT_JSONSCHEMA_MODE,
    DEFAULT_QISKIT_BACKEND,
    DEFAULT_QISKIT_SHOTS,
    DEFAULT_SPRING_APP_NAME,
    DEFAULT_SPRING_BOOT_VERSION,
    DEFAULT_SPRING_PACKAGE_NAME,
    DEFAULT_SPRING_PROJECT_NAME,
    DEFAULT_SQL_DIALECT,
    DEFAULT_SUPABASE_USER_ROOT,
    DEPLOYMENT_DIAGRAM_TYPE,
    TEMP_DIR_PREFIX,
)
from besser.utilities.web_modeling_editor.backend.constants.user_buml_model import (
    domain_model as user_reference_domain_model,
)
from besser.utilities.web_modeling_editor.backend.models import DiagramInput, ProjectInput
from besser.utilities.web_modeling_editor.backend.services.converters import (
    process_agent_diagram,
    process_class_diagram,
    process_gui_diagram,
    process_nn_diagram,
    process_object_diagram,
    process_quantum_diagram,
    process_bpmn_diagram,
    process_deployment_diagram,
    annotate_agent_with_a2a,
    link_method_neural_networks,
    build_policy_from_class_diagram,
)
from besser.utilities.web_modeling_editor.backend.services.converters.json_to_buml.gui_policy_diagram_processor import (
    build_gui_policy_from_gui_diagram,
)
from besser.utilities.web_modeling_editor.backend.services.exceptions import (
    ConversionError,
    GenerationError,
    ValidationError,
)
from besser.utilities.web_modeling_editor.backend.services.generation.agents import (
    generate_agent_output,
    has_agent_components,
)
from besser.utilities.web_modeling_editor.backend.services.generation.downloads import (
    GeneratedOutput,
    file_output,
    with_version_comment,
    zip_output,
)
from besser.utilities.web_modeling_editor.backend.services.utils.agent_generation_utils import (
    collect_agents_from_diagrams,
    normalize_personalization_mapping,
)
from besser.utilities.web_modeling_editor.backend.services.utils.user_profile_utils import (
    generate_user_profile_document as _generate_user_profile_document,
    normalize_user_model_output as _normalize_user_model_output,
    safe_path as _safe_path,
)

try:
    from besser.utilities.web_modeling_editor.backend.services.utils.user_profile_utils import (
        user_criteria_comparators as _user_criteria_comparators,
    )
    _HAS_USER_CRITERIA = True
except ImportError:
    _HAS_USER_CRITERIA = False

try:
    from besser.utilities.web_modeling_editor.backend.services.governance.swarm_bindings import (
        attach_entry_role_to_agents,
        attach_governance_to_agents,
    )
    _HAS_SWARM_BINDINGS = True
except ImportError:
    _HAS_SWARM_BINDINGS = False

try:
    from besser.generators.sql.sql_access_control_generator import SQLAccessControlGenerator
    _HAS_SQL_AC_GENERATOR = True
except ImportError:
    _HAS_SQL_AC_GENERATOR = False
    SQLAccessControlGenerator = None

logger = logging.getLogger(__name__)


async def generate_from_project(input_data: ProjectInput) -> GeneratedOutput:
    """Generate from a project: generators that need several diagrams (Web App,
    Docker Compose, the backend) or a non-class diagram, else the active diagram."""
    generator_type = input_data.settings.get("generator") if input_data.settings else None

    if not generator_type:
        raise ValidationError("Generator type is required in project settings")

    if not is_generator_supported(generator_type):
        raise ValidationError(
            f"Unsupported generator type: {generator_type}. Supported types: {list(SUPPORTED_GENERATORS.keys())}"
        )

    generator_info = get_generator_info(generator_type)
    config = input_data.settings.get("config", {}) if input_data.settings else {}

    if generator_type == "web_app":
        return await _handle_web_app_project_generation(input_data, generator_info, config)

    # Deployment-diagram generators run at project scope so the AgentDiagrams
    # (and the BPMN diagram that wires them) are available for baking agents.
    if generator_info.required_diagram_type == DEPLOYMENT_DIAGRAM_TYPE:
        return await _handle_deployment_project_generation(
            input_data, generator_info, generator_type,
        )

    # The backend runs methods implemented by a neural network, so it needs the
    # project's NNDiagrams next to its ClassDiagram.
    if generator_type == "backend":
        return await _handle_backend_project_generation(input_data, generator_info)

    required_diagram_type = generator_info.required_diagram_type
    if required_diagram_type:
        diagram = input_data.get_active_diagram(required_diagram_type)
        if not diagram:
            raise ValidationError(
                f"{required_diagram_type} is required for '{generator_type}' generator"
            )
        diagram_input = DiagramInput(
            id=diagram.id,
            title=diagram.title,
            model=diagram.model,
            lastUpdate=diagram.lastUpdate,
            generator=generator_type,
            config=config,
            referenceDiagramData=getattr(diagram, "referenceDiagramData", None),
        )
        return await generate_from_diagram(diagram_input)

    current_diagram = input_data.get_active_diagram(input_data.currentDiagramType)
    if not current_diagram:
        raise ValidationError(f"No diagram found for type: {input_data.currentDiagramType}")

    diagram_input = DiagramInput(
        id=current_diagram.id,
        title=current_diagram.title,
        model=current_diagram.model,
        lastUpdate=current_diagram.lastUpdate,
        generator=generator_type,
        config=config,
        referenceDiagramData=current_diagram.referenceDiagramData
    )
    return await generate_from_diagram(diagram_input)


async def generate_from_diagram(input_data: DiagramInput) -> GeneratedOutput:
    """Generate from one diagram with the generator ``input_data.generator`` names."""
    with tempfile.TemporaryDirectory(prefix=f"{TEMP_DIR_PREFIX}{uuid.uuid4().hex}_") as temp_dir:
        json_data = input_data.model_dump()
        generator_type = input_data.generator

        if not is_generator_supported(generator_type):
            raise ValidationError(
                f"Invalid generator type: {generator_type}. Supported types: {list(SUPPORTED_GENERATORS.keys())}"
            )

        generator_info = get_generator_info(generator_type)

        if generator_info.category == "ai_agent":
            return await generate_agent_output(json_data)

        if generator_info.category == "quantum":
            return await _generate_qiskit(json_data, generator_info.generator_class, input_data.config, temp_dir)

        if generator_info.category == "neural_network":
            return await _generate_nn(json_data, generator_type, generator_info.generator_class, input_data.config, temp_dir)

        # Handle BPMN generators
        if generator_info.category == "business_process":
            return await _generate_bpmn(json_data, generator_type, generator_info.generator_class, temp_dir)

        if generator_info.category == "object_model":
            diagram_type = _get_diagram_type(json_data)
            if diagram_type == "UserDiagram":
                return await _handle_user_diagram_generation(
                    json_data, generator_type, generator_info, input_data.config, temp_dir,
                )
            return await _handle_object_diagram_generation(
                json_data, generator_type, generator_info, input_data.config, temp_dir,
            )

        if generator_info.required_diagram_type == DEPLOYMENT_DIAGRAM_TYPE:
            return await _handle_deployment_diagram_generation(
                json_data, generator_type, generator_info, temp_dir,
            )

        return await _handle_class_diagram_generation(
            json_data, generator_type, generator_info, input_data.config, temp_dir
        )


async def _handle_web_app_project_generation(input_data: ProjectInput, generator_info, config: dict) -> GeneratedOutput:
    """Handle Web App generation from a complete project with both ClassDiagram and GUINoCodeDiagram.

    Policy integration:
    - Builds backend RBAC policy from per-class access-control matrices.
    - Builds GUI-level access-control policy from the guiPolicy field.
    - Optionally generates SQL access-control file (db_access_control=True in config).
    - Supports multi-version personalization via config["webAppVersions"].
    """
    gui_diagram = input_data.get_active_diagram("GUINoCodeDiagram")
    if not gui_diagram:
        raise ValidationError("GUINoCodeDiagram is required for Web App generator")

    class_diagram = input_data.get_referenced_diagram(gui_diagram, "ClassDiagram")
    if not class_diagram:
        raise ValidationError("ClassDiagram is required for Web App generator")

    # Multi-version personalization (new feature from BESSER-master).
    # Each version has a pre-assembled GUI model; policy integration is applied
    # to the first (base) version. When no webAppVersions are present, fall
    # through to the single-version policy-aware path.
    web_app_versions = config.get("webAppVersions") if isinstance(config, dict) else None
    if web_app_versions:
        version_specs = [
            (str(v.get("slug") or f"version-{i + 1}"), v.get("guiModel"))
            for i, v in enumerate(web_app_versions)
        ]
        generator_class = generator_info.generator_class

        with tempfile.TemporaryDirectory(prefix=TEMP_DIR_PREFIX) as temp_dir:
            for slug, gui_json in version_specs:
                buml_model = process_class_diagram(class_diagram.model_dump())
                link_method_neural_networks(buml_model, input_data.diagrams.get("NNDiagram", []))
                gui_model = process_gui_diagram(gui_json, class_diagram.model, buml_model)

                agent_models = []
                agent_configs = {}
                if has_agent_components(gui_model):
                    project_agent_config = config.get('agentConfig') if isinstance(config, dict) else None
                    default_cfg = project_agent_config or config
                    collect_result = collect_agents_from_diagrams(
                        input_data.diagrams.get("AgentDiagram", []),
                        default_config=default_cfg,
                    )
                    if isinstance(collect_result, tuple) and len(collect_result) >= 2:
                        agent_models, agent_configs = collect_result[:2]

                out_dir = _safe_path(temp_dir, os.path.basename(slug))
                os.makedirs(out_dir, exist_ok=True)
                await _run_web_app_generator(
                    buml_model, gui_model, generator_class, out_dir,
                    agent_models=agent_models, agent_configs=agent_configs,
                )

            options = {"versions": ", ".join(slug for slug, _ in version_specs)}
            return await zip_output(temp_dir, "web_app", options)

    # Single-version path with full policy integration
    with tempfile.TemporaryDirectory(prefix=TEMP_DIR_PREFIX) as temp_dir:
        class_diagram_json = class_diagram.model_dump()
        buml_model = process_class_diagram(class_diagram_json)

        # Build backend access-control policy from per-class matrices
        policy_model = build_policy_from_class_diagram(class_diagram_json)

        # Validate the policy before generation
        if policy_model is not None:
            try:
                from besser.generators.web_app.policy_validator import validate_policy
                issues = validate_policy(policy_model)
                errors = [i for i in issues if i.get("level") == "ERROR"]
                if errors:
                    from fastapi import HTTPException
                    detail = "; ".join(f"[{i.get('code')}] {i.get('message')}" for i in errors)
                    raise HTTPException(status_code=400, detail=f"Policy validation failed: {detail}")
            except ImportError:
                pass  # policy_validator may not exist in this version

        gui_model = process_gui_diagram(gui_diagram.model, class_diagram.model, buml_model)

        # Build GUI-level access-control policy
        gui_policy_model = build_gui_policy_from_gui_diagram(gui_diagram.model_dump())

        # Collect AgentDiagrams if the GUI uses agent components
        agent_models = []
        agent_configs = {}
        if has_agent_components(gui_model):
            project_agent_config = config.get('agentConfig') if isinstance(config, dict) else None
            default_cfg = project_agent_config or config
            collect_result = collect_agents_from_diagrams(
                input_data.diagrams.get("AgentDiagram", []),
                default_config=default_cfg,
            )
            if isinstance(collect_result, tuple) and len(collect_result) == 3:
                agent_models, agent_configs, _ = collect_result
            else:
                agent_models, agent_configs = collect_result[:2]

            for name, cfg in agent_configs.items():
                logger.debug("[WebApp agent] resolved config for %s: %s",
                             name,
                             json.dumps(sanitize_config(cfg), indent=2, default=str) if cfg else 'None')
            if not agent_models:
                logger.warning(
                    "GUI contains agent components but no AgentDiagram was found. "
                    "Agent components will not be functional."
                )

        generator_class = generator_info.generator_class
        return await _generate_web_app(
            buml_model, gui_model, generator_class, config, temp_dir,
            agent_models=agent_models, agent_configs=agent_configs,
            policy_model=policy_model,
            gui_policy_model=gui_policy_model,
        )


async def _handle_backend_project_generation(input_data: ProjectInput, generator_info) -> GeneratedOutput:
    """Generate the FastAPI backend from the project's active ClassDiagram, with
    NN-implemented methods linked to the project's NNDiagrams."""
    class_diagram = input_data.get_active_diagram("ClassDiagram")
    if not class_diagram:
        raise ValidationError("ClassDiagram is required for Backend generator")

    with tempfile.TemporaryDirectory(prefix=f"{TEMP_DIR_PREFIX}{uuid.uuid4().hex}_") as temp_dir:
        buml_model = process_class_diagram(class_diagram.model_dump())
        link_method_neural_networks(buml_model, input_data.diagrams.get("NNDiagram", []))
        return await _generate_standard(
            buml_model, generator_info.generator_class, "backend", generator_info, temp_dir
        )


async def _handle_deployment_project_generation(
    input_data: ProjectInput, generator_info, generator_type: str
) -> GeneratedOutput:
    """Generate Docker Compose output with the project's AgentDiagrams in scope.

    Resolves ``Artifact.agent_model_ref`` values against AgentDiagram ids, and
    optionally binds BPMN governance rules onto those agents.
    """
    deployment_diagram = input_data.get_active_diagram(DEPLOYMENT_DIAGRAM_TYPE)
    if not deployment_diagram:
        raise ValidationError("DeploymentDiagram is required for the Docker Compose generator")

    with tempfile.TemporaryDirectory(prefix=f"{TEMP_DIR_PREFIX}{uuid.uuid4().hex}_") as temp_dir:
        deployment_model = _process_deployment_payload(deployment_diagram.model_dump())

        agent_models_by_id: dict = {}
        agent_configs_by_id: dict = {}
        agent_config_yamls_by_id: dict = {}
        for entry in input_data.diagrams.get("AgentDiagram", []):
            entry_dict = entry.model_dump()
            model = entry_dict.get("model")
            if not entry_dict.get("id") or not (isinstance(model, dict) and model.get("elements")):
                continue
            agent_config = entry_dict.get("config")
            if isinstance(agent_config, dict) and isinstance(agent_config.get("personalizationMapping"), list):
                normalize_personalization_mapping(agent_config, entry_dict, _generate_user_profile_document)
            agent_model = process_agent_diagram(entry_dict)
            annotate_agent_with_a2a(agent_model, entry_dict)
            agent_models_by_id[entry_dict["id"]] = agent_model
            agent_configs_by_id[entry_dict["id"]] = agent_config
            agent_config_yamls_by_id[entry_dict["id"]] = entry_dict.get("configYaml")

        if _HAS_SWARM_BINDINGS:
            for bpmn_diagram in input_data.diagrams.get("BPMN", []):
                bpmn_model = process_bpmn_diagram(bpmn_diagram.model_dump())
                attach_governance_to_agents(bpmn_model, agent_models_by_id)
                attach_entry_role_to_agents(bpmn_model, agent_models_by_id)

        generator_instance = generator_info.generator_class(
            deployment_model, output_dir=temp_dir,
            agent_models_by_id=agent_models_by_id,
            agent_configs_by_id=agent_configs_by_id,
            agent_config_yamls_by_id=agent_config_yamls_by_id,
        )
        await asyncio.to_thread(generator_instance.generate)
        return await zip_output(temp_dir, generator_type)


def _process_deployment_payload(json_data: dict):
    """``process_deployment_diagram`` with malformed payload reported as ``ConversionError``."""
    try:
        return process_deployment_diagram(json_data)
    except (KeyError, TypeError, AttributeError) as exc:
        raise ConversionError(f"Malformed Deployment diagram payload: {exc}") from exc


async def _handle_deployment_diagram_generation(
    json_data: dict,
    generator_type: str,
    generator_info,
    temp_dir: str,
) -> GeneratedOutput:
    """Generate Docker Compose from a single UML DeploymentDiagram."""
    deployment_model = _process_deployment_payload(json_data)
    generator_instance = generator_info.generator_class(deployment_model, output_dir=temp_dir)
    await asyncio.to_thread(generator_instance.generate)

    if generator_info.output_type == "zip":
        return await zip_output(temp_dir, generator_type)
    return file_output(temp_dir, generator_type)


async def _handle_class_diagram_generation(
    json_data: dict, generator_type: str, generator_info, config: dict, temp_dir: str
) -> GeneratedOutput:
    """Handle class diagram based generation."""
    buml_model = process_class_diagram(json_data)
    generator_class = generator_info.generator_class
    logger.info("Generator type %s", generator_type)

    builder = _CLASS_DIAGRAM_BUILDERS.get(generator_type)
    if builder:
        return await builder(buml_model, generator_class, config, temp_dir)

    return await _generate_standard(buml_model, generator_class, generator_type, generator_info, temp_dir)


async def _handle_object_diagram_generation(
    json_data: dict, generator_type: str, generator_info, config: dict, temp_dir: str,
) -> GeneratedOutput:
    """Handle generators that operate on object diagrams."""
    reference_payload = _extract_reference_class_diagram(json_data)
    if not reference_payload:
        raise ValidationError("Object diagram generation requires reference class diagram data.")

    domain_model = process_class_diagram(reference_payload)
    object_model = process_object_diagram(json_data, domain_model)

    generator_class = generator_info.generator_class
    generator_instance = generator_class(object_model, output_dir=temp_dir)
    await asyncio.to_thread(generator_instance.generate)

    return file_output(temp_dir, generator_type)


async def _handle_user_diagram_generation(
    json_data: dict, generator_type: str, generator_info, config: dict, temp_dir: str,
) -> GeneratedOutput:
    """Handle user diagram generation using the preset user reference domain."""
    try:
        object_model = process_object_diagram(json_data, user_reference_domain_model)
    except Exception as conversion_error:
        logger.exception("Failed to convert user diagram to BUML")
        raise ValidationError(
            "Failed to convert user diagram to BUML. Please check the diagram data."
        ) from conversion_error

    generator_class = generator_info.generator_class
    generator_instance = generator_class(object_model, output_dir=temp_dir)
    await asyncio.to_thread(generator_instance.generate)

    if _HAS_USER_CRITERIA:
        _normalize_user_model_output(object_model, temp_dir, _user_criteria_comparators(json_data))
    else:
        _normalize_user_model_output(object_model, temp_dir)

    return file_output(temp_dir, generator_type)


def _extract_reference_class_diagram(json_data: dict):
    reference_data = json_data.get("referenceDiagramData")
    if not reference_data:
        reference_data = json_data.get("model", {}).get("referenceDiagramData")

    if not reference_data:
        return None

    if isinstance(reference_data, dict) and isinstance(reference_data.get("model"), dict):
        model_payload = reference_data["model"]
        title = reference_data.get("title") or reference_data["model"].get("title")
    else:
        model_payload = reference_data
        title = reference_data.get("title")

    if not isinstance(model_payload, dict) or "elements" not in model_payload:
        return None

    return {
        "title": title or "ReferenceClassDiagram",
        "model": model_payload,
    }


def _get_diagram_type(json_data: dict) -> Optional[str]:
    """Safely extract the diagram type label from the payload."""
    explicit_type = json_data.get("diagramType")
    if isinstance(explicit_type, str):
        return explicit_type

    model_section = json_data.get("model")
    if isinstance(model_section, dict):
        model_type = model_section.get("type")
        if isinstance(model_type, str):
            return model_type

    return None


async def _generate_django(buml_model, generator_class, config: dict, temp_dir: str) -> GeneratedOutput:
    """Generate Django project."""
    project_name = config.get("project_name", DEFAULT_DJANGO_PROJECT_NAME) if config else DEFAULT_DJANGO_PROJECT_NAME
    app_name = config.get("app_name", DEFAULT_DJANGO_APP_NAME) if config else DEFAULT_DJANGO_APP_NAME
    containerization = config.get("containerization", False) if config else False

    project_name = os.path.basename(project_name)
    if not project_name:
        project_name = DEFAULT_DJANGO_PROJECT_NAME

    project_dir = _safe_path(temp_dir, project_name)

    if os.path.exists(project_dir):
        shutil.rmtree(project_dir)

    os.makedirs(temp_dir, exist_ok=True)

    generator_instance = generator_class(
        model=buml_model,
        project_name=project_name,
        app_name=app_name,
        containerization=containerization,
        output_dir=temp_dir,
    )

    def _run_generate_in_temp_dir():
        original_cwd = os.getcwd()
        try:
            os.chdir(temp_dir)
            generator_instance.generate()
        finally:
            os.chdir(original_cwd)

    await asyncio.to_thread(_run_generate_in_temp_dir)

    if not os.path.exists(project_dir) or not os.listdir(project_dir):
        raise ValueError("Django project generation failed: Output directory is empty")

    return await zip_output(project_dir, "django", {
        "project_name": project_name, "app_name": app_name, "containerization": containerization,
    })


async def _generate_spring(buml_model, generator_class, config: dict, temp_dir: str) -> GeneratedOutput:
    """Generate a Spring Boot project and return it as a ZIP."""
    config = config or {}
    project_name = config.get("project_name") or DEFAULT_SPRING_PROJECT_NAME
    app_name = config.get("app_name") or DEFAULT_SPRING_APP_NAME
    spring_boot_version = config.get("spring_boot_version") or DEFAULT_SPRING_BOOT_VERSION
    java_version = config.get("java_version") or DEFAULT_JAVA_VERSION
    package_name = config.get("package_name") or DEFAULT_SPRING_PACKAGE_NAME

    project_name = os.path.basename(project_name)
    if not project_name:
        project_name = DEFAULT_SPRING_PROJECT_NAME

    project_dir = _safe_path(temp_dir, project_name)
    os.makedirs(project_dir, exist_ok=True)

    try:
        generator_instance = generator_class(
            buml_model,
            output_dir=project_dir,
            app_name=app_name,
            spring_boot_version=spring_boot_version,
            java_version=java_version,
            package_name=package_name,
        )
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc

    await asyncio.to_thread(generator_instance.generate)

    if not os.listdir(project_dir):
        raise ValueError("Spring Boot project generation failed: Output directory is empty")

    return await zip_output(project_dir, "spring", {
        "project_name": project_name, "app_name": app_name,
        "spring_boot_version": spring_boot_version,
        "java_version": java_version, "package_name": package_name,
    })


async def _generate_sql(buml_model, generator_class, config: dict, temp_dir: str) -> GeneratedOutput:
    """Generate SQL files."""
    dialect = DEFAULT_SQL_DIALECT
    if config and "dialect" in config:
        dialect = config["dialect"]

    generator_instance = generator_class(buml_model, output_dir=temp_dir, sql_dialect=dialect)
    await asyncio.to_thread(generator_instance.generate)

    return file_output(temp_dir, "sql")


_SUPABASE_USER_ROOT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,62}$")


async def _generate_supabase(buml_model, generator_class, config: dict, temp_dir: str) -> GeneratedOutput:
    """Generate Supabase Postgres DDL."""
    user_root = DEFAULT_SUPABASE_USER_ROOT
    if config and "user_root" in config:
        raw = config["user_root"]
        if raw == "" or raw is None:
            user_root = None
        else:
            if not isinstance(raw, str) or not _SUPABASE_USER_ROOT_RE.match(raw):
                raise ValidationError(
                    "Invalid user_root: must be a class name matching "
                    "[A-Za-z_][A-Za-z0-9_]{0,62} (or empty to skip auth integration)."
                )
            user_root = raw

    generator_instance = generator_class(buml_model, output_dir=temp_dir, user_root=user_root)
    await asyncio.to_thread(generator_instance.generate)

    return file_output(temp_dir, "supabase")


async def _generate_sqlalchemy(buml_model, generator_class, config: dict, temp_dir: str) -> GeneratedOutput:
    """Generate SQLAlchemy files.

    When ``config["db_access_control"]`` is True and a policy model exists,
    also generates a SQL access-control file alongside sql_alchemy.py and
    returns the pair as a ZIP download.
    """
    dbms = DEFAULT_DBMS
    if config and "dbms" in config:
        dbms = config["dbms"]

    generator_instance = generator_class(buml_model, output_dir=temp_dir)
    await asyncio.to_thread(generator_instance.generate, dbms=dbms)

    return file_output(temp_dir, "sqlalchemy")


async def _generate_jsonschema(buml_model, generator_class, config: dict, temp_dir: str) -> GeneratedOutput:
    """Generate JSON Schema files."""
    mode = DEFAULT_JSONSCHEMA_MODE
    if config and "mode" in config:
        mode = config["mode"]

    generator_instance = generator_class(buml_model, output_dir=temp_dir, mode=mode)
    await asyncio.to_thread(generator_instance.generate)

    if mode == "smart_data":
        return await zip_output(temp_dir, "jsonschema", {"mode": mode}, file_name="smart_data_schemas.zip")
    else:
        return file_output(temp_dir, "jsonschema")


# Class-diagram generators that take options from the request config; every
# other one is built with ``(model, output_dir=...)`` by ``_generate_standard``.
_CLASS_DIAGRAM_BUILDERS = {
    "django": _generate_django,
    "spring": _generate_spring,
    "sql": _generate_sql,
    "supabase": _generate_supabase,
    "sqlalchemy": _generate_sqlalchemy,
    "jsonschema": _generate_jsonschema,
}


async def _generate_nn(json_data: dict, generator_type: str, generator_class, config: dict,
                       temp_dir: str) -> GeneratedOutput:
    """Generate neural network code (PyTorch or TensorFlow)."""
    if generator_class is None:
        raise ConversionError(
            f"Generator '{generator_type}' is not available. "
            f"Please install the required dependencies."
        )
    try:
        nn_model = process_nn_diagram(json_data)
    except (KeyError, TypeError, AttributeError) as exc:
        raise ConversionError(f"Malformed NN diagram payload: {exc}") from exc

    if generator_type == "forecaster":
        return await _generate_forecaster(nn_model, generator_class, config, temp_dir)

    generation_type = config.get("generation_type", "subclassing") if config else "subclassing"
    if generator_type == "tensorflow":
        generator_instance = generator_class(nn_model, output_dir=temp_dir, generation_type=generation_type)
    else:
        channel_last = config.get("channel_last", False) if config else False
        generator_instance = generator_class(
            nn_model, output_dir=temp_dir,
            generation_type=generation_type, channel_last=channel_last,
        )
    await asyncio.to_thread(generator_instance.generate)

    download_filename = get_nn_filename(generator_type, generation_type)

    output_file_path = _safe_path(temp_dir, download_filename)
    if not os.path.isfile(output_file_path):
        raise GenerationError(
            f"{generator_type} generation failed: expected output "
            f"{download_filename!r} was not produced."
        )
    with open(output_file_path, "rb") as f:
        file_content = f.read()
    file_content = with_version_comment(file_content, download_filename)

    return GeneratedOutput(file_content, download_filename, is_zip=False)


async def _generate_forecaster(nn_model, generator_class, config: dict, temp_dir: str) -> GeneratedOutput:
    """Generate a time-series forecaster from an NN model."""
    from besser.generators.nn.forecaster import ForecastConfig

    settings = dict(config or {})
    settings.pop("generation_type", None)
    channel_last = settings.pop("channel_last", False)
    if not isinstance(channel_last, bool):
        raise ValidationError(f"channel_last must be true or false, got {type(channel_last).__name__}")
    try:
        forecast_config = ForecastConfig.from_dict(settings)
        generator_instance = generator_class(
            nn_model, forecast_config, output_dir=temp_dir, channel_last=channel_last,
        )
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc
    await asyncio.to_thread(generator_instance.generate)
    return file_output(temp_dir, "forecaster")


async def _generate_bpmn(json_data: dict, generator_type: str, generator_class, temp_dir: str) -> GeneratedOutput:
    """Generate vendor-neutral BPMN 2.0 XML."""
    try:
        bpmn_model = process_bpmn_diagram(json_data)
    except (KeyError, TypeError, AttributeError) as exc:
        raise ConversionError(f"Malformed BPMN diagram payload: {exc}") from exc

    generator_instance = generator_class(bpmn_model, output_dir=temp_dir)
    await asyncio.to_thread(generator_instance.generate)

    return file_output(temp_dir, generator_type)


async def _generate_qiskit(json_data: dict, generator_class, config: dict, temp_dir: str) -> GeneratedOutput:
    """Generate Qiskit code."""
    model_data = json_data.get('model', {})
    if not isinstance(model_data, dict) or 'cols' not in model_data:
        diagram_type = model_data.get('type', 'unknown') if isinstance(model_data, dict) else 'unknown'
        raise ValidationError(
            f"Invalid diagram type for Qiskit generator. Expected QuantumCircuitDiagram "
            f"but received '{diagram_type}'. Please use the 'generate-output-from-project' "
            f"endpoint or select the Quantum Circuit diagram."
        )

    quantum_model = process_quantum_diagram(json_data)

    backend_type = config.get('backend', DEFAULT_QISKIT_BACKEND) if config else DEFAULT_QISKIT_BACKEND
    shots = config.get('shots', DEFAULT_QISKIT_SHOTS) if config else DEFAULT_QISKIT_SHOTS

    generator_instance = generator_class(
        quantum_model, output_dir=temp_dir, backend_type=backend_type, shots=shots
    )
    await asyncio.to_thread(generator_instance.generate)

    return file_output(temp_dir, "qiskit")


async def _run_web_app_generator(buml_model, gui_model, generator_class, out_dir: str,
                                 agent_models=None, agent_configs=None, agent_config_yamls=None,
                                 app_name=None):
    """Run the web app generator into ``out_dir`` WITHOUT zipping.

    Used for multi-version personalized web app generation where each version
    is generated into its own subdirectory before a single zip is built.
    """
    generator_instance = generator_class(
        buml_model, gui_model, output_dir=out_dir,
        agent_models=agent_models, agent_configs=agent_configs,
    )
    await asyncio.to_thread(generator_instance.generate)


async def _generate_web_app(buml_model, gui_model, generator_class, config: dict, temp_dir: str,
                            agent_models=None, agent_configs=None, policy_model=None,
                            gui_policy_model=None) -> GeneratedOutput:
    """Generate web application files.

    Policy integration:
    - ``policy_model``: backend RBAC policy (from class diagram matrices).
    - ``gui_policy_model``: GUI-level access control (from guiPolicy field).
    - When ``config["db_access_control"]`` is True, also generates SQL
      access-control file and patches the generated main_api.py.
    """
    _db_dialect = str(config.get('db_dialect', 'sqlite')).lower() if isinstance(config, dict) else 'sqlite'

    generator_instance = generator_class(
        buml_model, gui_model, output_dir=temp_dir,
        agent_models=agent_models, agent_configs=agent_configs,
        policy_model=policy_model,
        gui_policy_model=gui_policy_model,
    )
    await asyncio.to_thread(generator_instance.generate)

    # DB-level access control
    if _HAS_SQL_AC_GENERATOR and isinstance(config, dict) and config.get('db_access_control'):
        db_dialect = str(config.get('db_dialect', 'sqlite')).lower()

        if policy_model is not None:
            backend_dir = os.path.join(temp_dir, "backend")
            ac_output_dir = backend_dir if (db_dialect == "sqlite" and os.path.isdir(backend_dir)) else temp_dir

            db_ac_gen = SQLAccessControlGenerator(
                model=buml_model,
                policy=policy_model,
                output_dir=ac_output_dir,
                sql_dialect=db_dialect,
                orm_compatible=True,
            )
            await asyncio.to_thread(db_ac_gen.generate)

        if db_dialect == "sqlite":
            _patch_main_api_for_sqlite_views(temp_dir)
        else:
            _patch_main_api_for_db_enforcement(temp_dir, db_dialect)

    return await zip_output(temp_dir, "web_app")


async def _generate_standard(buml_model, generator_class, generator_type: str, generator_info,
                             temp_dir: str) -> GeneratedOutput:
    """Generate standard files (non-Django, non-SQL)."""
    generator_instance = generator_class(buml_model, output_dir=temp_dir)
    await asyncio.to_thread(generator_instance.generate)

    if generator_info.output_type == "zip":
        return await zip_output(temp_dir, generator_type)
    else:
        return file_output(temp_dir, generator_type)


# ---------------------------------------------------------------------------
# DB access-control patch helpers (SQLite and server-DB modes)
# ---------------------------------------------------------------------------

def _patch_main_api_for_sqlite_views(temp_dir: str):
    """Patch the generated backend/main_api.py to apply SQLite access-control
    views automatically at app startup, right after Base.metadata.create_all()."""
    main_api_path = os.path.join(temp_dir, "backend", "main_api.py")
    if not os.path.exists(main_api_path):
        print(f"[dispatch] WARNING: {main_api_path} not found — SQLite view patch skipped")
        return

    with open(main_api_path, "r", encoding="utf-8") as f:
        source = f.read()

    if "import sqlite3" not in source:
        source = source.replace("import uvicorn", "import uvicorn\nimport sqlite3", 1)

    source = re.sub(
        r"(Base\.metadata\.create_all\(bind=engine\))",
        r"\1\n    _apply_sqlite_access_control_views()",
        source,
        count=1,
    )

    helper = '''

############################################
#   SQLite access-control views (auto-generated)
############################################

def _apply_sqlite_access_control_views():
    """Apply role-based SQLite VIEWs from access_control_sqlite_views.sql."""
    here = os.path.dirname(os.path.abspath(__file__))
    sql_path = os.path.join(here, "access_control_sqlite_views.sql")
    if not os.path.exists(sql_path):
        logger.info("[access_control] access_control_sqlite_views.sql not found — skipping views")
        return

    db_url = os.getenv("DATABASE_URL", "sqlite:///./data/Class_Diagram.db")
    if not db_url.startswith("sqlite:///"):
        logger.info("[access_control] Non-SQLite database — skipping SQLite views")
        return

    db_rel = db_url.replace("sqlite:///", "")
    db_path = db_rel if os.path.isabs(db_rel) else os.path.abspath(db_rel)

    if not os.path.exists(db_path):
        alt_path = os.path.join(here, db_rel)
        if os.path.exists(alt_path):
            db_path = alt_path
        else:
            logger.warning(f"[access_control] DB not found at {db_path} — views will be applied on next startup")
            return

    try:
        with open(sql_path, "r", encoding="utf-8") as f:
            sql = f.read()
        conn = sqlite3.connect(db_path)
        conn.executescript(sql)
        conn.commit()
        conn.close()
        logger.info(f"[access_control] SQLite access-control views applied from {sql_path}")
    except Exception as exc:
        logger.warning(f"[access_control] Could not apply SQLite views: {exc}")
'''

    if "_apply_sqlite_access_control_views" not in source:
        source = source + helper

    with open(main_api_path, "w", encoding="utf-8") as f:
        f.write(source)

    print(f"[dispatch] Patched {main_api_path} — SQLite views will be applied at startup")
    _prebuild_sqlite_db_with_views(temp_dir)


def _prebuild_sqlite_db_with_views(temp_dir: str):
    """Create the SQLite .db file with schema tables AND policy views at generation time."""
    import sqlite3 as _sqlite3

    backend_dir = os.path.join(temp_dir, "backend")
    sql_alchemy_path = os.path.join(backend_dir, "sql_alchemy.py")
    sql_file_path = os.path.join(backend_dir, "access_control_sqlite_views.sql")

    if not os.path.exists(sql_alchemy_path):
        print("[dispatch] prebuild: sql_alchemy.py not found — skipping DB pre-build")
        return
    if not os.path.exists(sql_file_path):
        print("[dispatch] prebuild: access_control_sqlite_views.sql not found — skipping")
        return

    data_dir = os.path.join(backend_dir, "data")
    os.makedirs(data_dir, exist_ok=True)

    db_name = "Class_Diagram.db"
    try:
        with open(sql_alchemy_path, "r", encoding="utf-8") as f:
            for line in f:
                if "sqlite:///" in line and ".db" in line:
                    m = re.search(r'sqlite:///[./]*(?:data/)?([^"\'\s]+\.db)', line)
                    if m:
                        db_name = os.path.basename(m.group(1))
                        break
    except Exception:
        pass

    db_path = os.path.join(data_dir, db_name)

    try:
        spec = importlib.util.spec_from_file_location("_gen_sql_alchemy", sql_alchemy_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        base = getattr(mod, "Base", None)
        if base is None:
            print("[dispatch] prebuild: no Base found in sql_alchemy.py — skipping")
            return

        from sqlalchemy import create_engine as _create_engine
        engine = _create_engine(f"sqlite:///{db_path}", echo=False)
        base.metadata.create_all(bind=engine)
        engine.dispose()

        with open(sql_file_path, "r", encoding="utf-8") as f:
            sql = f.read()
        conn = _sqlite3.connect(db_path)
        conn.executescript(sql)
        conn.commit()
        conn.close()

        print(f"[dispatch] Pre-built SQLite DB with policy views at {db_path}")
    except Exception as exc:
        print(f"[dispatch] prebuild WARNING: could not pre-build DB: {exc}")


def _patch_main_api_for_db_enforcement(temp_dir: str, db_dialect: str):
    """Patch the generated backend/main_api.py for server-DB-level enforcement."""
    main_api_path = os.path.join(temp_dir, "backend", "main_api.py")
    if not os.path.exists(main_api_path):
        print(f"[dispatch] WARNING: {main_api_path} not found — DB enforcement patch skipped")
        return

    with open(main_api_path, "r", encoding="utf-8") as f:
        source = f.read()

    dialect_defaults = {
        "postgresql": "postgresql://user:password@localhost:5432/appdb",
        "mysql":      "mysql+pymysql://user:password@localhost:3306/appdb",
        "mariadb":    "mariadb+pymysql://user:password@localhost:3306/appdb",
        "mssql":      "mssql+pyodbc://user:password@localhost/appdb?driver=ODBC+Driver+17+for+SQL+Server",
        "oracle":     "oracle+cx_oracle://user:password@localhost:1521/appdb",
    }
    default_url = dialect_defaults.get(db_dialect, f"{db_dialect}://user:password@localhost/appdb")
    source = re.sub(
        r'os\.getenv\("DATABASE_URL",\s*"sqlite:///[^"]*"\)',
        f'os.getenv("DATABASE_URL", "{default_url}")',
        source,
    )
    source = re.sub(r'[ \t]*connect_args\s*=\s*\{[^}]*\},?\s*\n', "", source)
    source = re.sub(r'[ \t]*os\.makedirs\("data",\s*exist_ok=True\)\n', "", source)
    # NOTE: require_policy and enforce_writable_fields are intentionally kept.
    # The generated app's require_policy already queries live PostgreSQL grants
    # (via _load_policies_from_pg) so Python-level enforcement remains correct
    # and must not be stripped — removing it would leave endpoints unprotected.

    backend_dir = os.path.join(temp_dir, "backend")
    env_content = f"DATABASE_URL={default_url}\n"
    with open(os.path.join(backend_dir, ".env"), "w", encoding="utf-8") as f:
        f.write(env_content)
    with open(os.path.join(backend_dir, ".env.example"), "w", encoding="utf-8") as f:
        f.write(env_content)

    with open(main_api_path, "w", encoding="utf-8") as f:
        f.write(source)

    print(f"[dispatch] Patched {main_api_path} — {db_dialect} DB enforcement active")
