"""
Generator configuration and metadata for the BESSER backend.
"""

from typing import Dict, Any, NamedTuple, Optional
from besser.generators.django import DjangoGenerator
from besser.generators.python_classes import PythonGenerator
from besser.generators.java_classes import JavaGenerator
from besser.generators.pydantic_classes import PydanticGenerator
from besser.generators.sql_alchemy import SQLAlchemyGenerator
from besser.generators.sql import SQLGenerator
from besser.generators.backend import BackendGenerator
from besser.generators.json import JSONSchemaGenerator, JSONObjectGenerator
from besser.generators.agents.baf_generator import BAFGenerator
from besser.generators.web_app import WebAppGenerator
from besser.generators.rest_api import RESTAPIGenerator
from besser.generators.react import ReactGenerator

# Optional generators guarded so the backend still serves core generators when absent.
try:
    from besser.generators.supabase import SupabaseGenerator
except ImportError:
    SupabaseGenerator = None
try:
    from besser.generators.qiskit import QiskitGenerator
except ImportError:
    QiskitGenerator = None
try:
    from besser.generators.rdf import RDFGenerator
except ImportError:
    RDFGenerator = None
try:
    from besser.generators.flutter import FlutterGenerator
except ImportError:
    FlutterGenerator = None
try:
    from besser.generators.terraform import TerraformGenerator
except ImportError:
    TerraformGenerator = None
try:
    from besser.generators.nn.pytorch.pytorch_code_generator import PytorchGenerator
except ImportError:
    PytorchGenerator = None
try:
    from besser.generators.nn.tf.tf_code_generator import TFGenerator
except ImportError:
    TFGenerator = None


class GeneratorInfo(NamedTuple):
    """Information about a generator."""
    generator_class: Any
    output_type: str  # "file" or "zip"
    file_extension: str
    category: str
    requires_class_diagram: bool = True
    # Non-class diagram type this generator consumes (e.g. ``NNDiagram``,
    # ``QuantumCircuitDiagram``, ``AgentDiagram``). ``None`` means the
    # generator works off the project's active class diagram.
    required_diagram_type: Optional[str] = None
    # Name of the downloaded file (``Content-Disposition``). ``None`` falls
    # back to ``<generator_type>_output<file_extension>``.
    download_filename: Optional[str] = None
    # Single-file generators only: ship the file under the name the generator
    # chose instead of ``download_filename``.
    keep_generated_filename: bool = False
    # What the generator needs besides one diagram, so ``/generate-output``
    # refuses it.
    needs_beyond_one_diagram: Optional[str] = None


# Generator configuration mapping
SUPPORTED_GENERATORS: Dict[str, GeneratorInfo] = {
    # Object-oriented generators (class diagram based)
    "python": GeneratorInfo(
        generator_class=PythonGenerator,
        output_type="file",
        file_extension=".py",
        category="object_oriented",
        requires_class_diagram=True,
        download_filename="classes.py",
    ),
    "java": GeneratorInfo(
        generator_class=JavaGenerator,
        output_type="zip",
        file_extension=".zip",
        category="object_oriented",
        requires_class_diagram=True,
    ),
    "pydantic": GeneratorInfo(
        generator_class=PydanticGenerator,
        output_type="file",
        file_extension=".py",
        category="object_oriented",
        requires_class_diagram=True,
        download_filename="pydantic_classes.py",
    ),

    # Web framework generators (class diagram based)
    "django": GeneratorInfo(
        generator_class=DjangoGenerator,
        output_type="zip",
        file_extension=".zip",
        category="web_framework",
        requires_class_diagram=True,
    ),
    "backend": GeneratorInfo(
        generator_class=BackendGenerator,
        output_type="zip",
        file_extension=".zip",
        category="web_framework",
        requires_class_diagram=True,
    ),
    "web_app": GeneratorInfo(
        generator_class=WebAppGenerator,
        output_type="zip",
        file_extension=".zip",
        category="web_framework",
        requires_class_diagram=True,
    ),

    # Database generators (class diagram based)
    "sqlalchemy": GeneratorInfo(
        generator_class=SQLAlchemyGenerator,
        output_type="file",
        file_extension=".py",
        category="database",
        requires_class_diagram=True,
        download_filename="sql_alchemy.py",
    ),
    "sql": GeneratorInfo(
        generator_class=SQLGenerator,
        output_type="file",
        file_extension=".sql",
        category="database",
        requires_class_diagram=True,
        download_filename="tables.sql",
    ),

    # Data format generators (class diagram based)
    "jsonschema": GeneratorInfo(
        generator_class=JSONSchemaGenerator,
        output_type="file",
        file_extension=".json",
        category="data_format",
        requires_class_diagram=True,
        download_filename="json_schema.json",
    ),
    "jsonobject": GeneratorInfo(
        generator_class=JSONObjectGenerator,
        output_type="file",
        file_extension=".json",
        category="object_model",
        requires_class_diagram=False,
        download_filename="object_model.json",
    ),

    # AI/Agent generators (agent diagram based)
    "agent": GeneratorInfo(
        generator_class=BAFGenerator,
        output_type="zip",
        file_extension=".zip",
        category="ai_agent",
        requires_class_diagram=False,
    ),

    # REST API generator (class diagram based)
    "rest_api": GeneratorInfo(
        generator_class=RESTAPIGenerator,
        output_type="zip",
        file_extension=".zip",
        category="web_framework",
        requires_class_diagram=True,
        download_filename="rest_api.zip",
    ),

    # React generator (requires class diagram + GUI model)
    "react": GeneratorInfo(
        generator_class=ReactGenerator,
        output_type="zip",
        file_extension=".zip",
        category="frontend",
        requires_class_diagram=True,
        download_filename="react_app.zip",
    ),
}

# Conditionally register optional generators
if SupabaseGenerator is not None:
    SUPPORTED_GENERATORS["supabase"] = GeneratorInfo(
        generator_class=SupabaseGenerator,
        output_type="file",
        file_extension=".sql",
        category="database",
        requires_class_diagram=True,
        keep_generated_filename=True,
    )

if QiskitGenerator is not None:
    SUPPORTED_GENERATORS["qiskit"] = GeneratorInfo(
        generator_class=QiskitGenerator,
        output_type="file",
        file_extension=".py",
        category="quantum",
        requires_class_diagram=False,
        required_diagram_type="QuantumCircuitDiagram",
        download_filename="qiskit_circuit.py",
    )

if RDFGenerator is not None:
    SUPPORTED_GENERATORS["rdf"] = GeneratorInfo(
        generator_class=RDFGenerator,
        output_type="file",
        file_extension=".ttl",
        category="data_format",
        requires_class_diagram=True,
        download_filename="vocabulary.ttl",
    )

if FlutterGenerator is not None:
    SUPPORTED_GENERATORS["flutter"] = GeneratorInfo(
        generator_class=FlutterGenerator,
        output_type="zip",
        file_extension=".zip",
        category="frontend",
        requires_class_diagram=True,
        download_filename="flutter_app.zip",
    )

if TerraformGenerator is not None:
    SUPPORTED_GENERATORS["terraform"] = GeneratorInfo(
        generator_class=TerraformGenerator,
        output_type="zip",
        file_extension=".zip",
        category="deployment",
        requires_class_diagram=False,
        download_filename="terraform.zip",
    )

if PytorchGenerator is not None:
    SUPPORTED_GENERATORS["pytorch"] = GeneratorInfo(
        generator_class=PytorchGenerator,
        output_type="file",
        file_extension=".py",
        category="neural_network",
        requires_class_diagram=False,
        required_diagram_type="NNDiagram",
    )

if TFGenerator is not None:
    SUPPORTED_GENERATORS["tensorflow"] = GeneratorInfo(
        generator_class=TFGenerator,
        output_type="file",
        file_extension=".py",
        category="neural_network",
        requires_class_diagram=False,
        required_diagram_type="NNDiagram",
    )


# Filename prefix for NN generator output.
_NN_FILENAME_PREFIX: Dict[str, str] = {
    "pytorch": "pytorch",
    "tensorflow": "tf",
}


def get_nn_filename(generator_type: str, generation_type: str) -> str:
    """Return the on-disk filename produced by an NN generator for the given
    ``generation_type`` variant (``"subclassing"`` or ``"sequential"``)."""
    prefix = _NN_FILENAME_PREFIX[generator_type]
    return f"{prefix}_nn_{generation_type}.py"


def get_generator_info(generator_type: str) -> GeneratorInfo | None:
    """Get generator information by type."""
    return SUPPORTED_GENERATORS.get(generator_type)


def get_filename_for_generator(generator_type: str, base_name: str = "output") -> str:
    """Return the download filename for a generator.

    Uses ``GeneratorInfo.download_filename`` when set, otherwise
    ``<generator_type>_output<file_extension>``; an unknown generator gets
    ``<base_name>.txt``.
    """
    info = get_generator_info(generator_type)
    if not info:
        return f"{base_name}.txt"
    return info.download_filename or f"{generator_type}_output{info.file_extension}"


def is_generator_supported(generator_type: str) -> bool:
    """Check if a generator type is supported."""
    return generator_type in SUPPORTED_GENERATORS
