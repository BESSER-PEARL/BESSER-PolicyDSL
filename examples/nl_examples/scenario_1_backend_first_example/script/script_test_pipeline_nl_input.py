"""Entrypoint for the combined NL-policy web-app pipeline (updated).

Updated for the simplified policy_aware metamodel. The metamodel-related work
lives in the library (llm_policy_adapter / web_app_generator), which no longer
references the removed Permission/Resource classes. This script itself only
needed:
  * a corrected ``besser`` import path (points at the BESSER-PolicyML root), and
  * model-file paths pointing at this example's ``input_models`` folder, with
    the model directory added to sys.path so its ``structural_model`` import
    resolves.

NOTE: To actually run generation you still need (a) an OPENAI_API_KEY and
(b) the NL description text files referenced below. Without an API key the
pipeline raises a clear error; the default mode opens the wizard UI.
"""

import argparse
import importlib.util
import os
import sys
from pathlib import Path
from typing import Any


_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
# .../examples/nl_examples/scenario_1_backend_first_example/script -> BESSER-PolicyML
_BESSER_SRC_ROOT = os.path.abspath(os.path.join(_THIS_DIR, "..", "..", "..", ".."))
if _BESSER_SRC_ROOT not in sys.path:
    sys.path.insert(0, _BESSER_SRC_ROOT)


from besser.generators.web_app.web_app_generator import WebAppGenerator  # noqa: E402


_INPUT_MODELS_DIR = os.path.abspath(os.path.join(_THIS_DIR, "..", "input_models"))
_INPUT_MODEL_FILE = os.path.join(_INPUT_MODELS_DIR, "besser_model(GUI&Domain_models).py")

DOMAIN_MODEL_FILE = _INPUT_MODEL_FILE
DOMAIN_MODEL_VAR = "domain_model"

GUI_MODEL_FILE = _INPUT_MODEL_FILE
GUI_MODEL_VAR = "gui_model"

BACKEND_POLICY_NL_DESCRIPTION_FILE = os.path.join(_THIS_DIR, "backend_policy_nl.txt")
GUI_POLICY_NL_DESCRIPTION_FILE = os.path.abspath(
    os.path.join(_THIS_DIR, "..", "frontend", "gui_policy_nl.txt")
)

OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
LLM_MODEL = "gpt-4.1-mini"
OPENAI_BASE_URL = "https://api.openai.com/v1/chat/completions"

OUTPUT_DIR = os.path.join(_THIS_DIR, "generated_app_llm_input")


def _load_variable_from_python_file(file_path: str, variable_name: str) -> Any:
    """Import a Python file by path and return the requested exported variable.

    The model directory is added to sys.path so sibling imports (e.g.
    ``from structural_model import *``) inside the model file resolve.
    """
    resolved_path = Path(file_path).expanduser().resolve()
    if not resolved_path.is_file():
        raise FileNotFoundError(f"Model file not found: {resolved_path}")

    module_dir = str(resolved_path.parent)
    added_to_sys_path = False
    if module_dir not in sys.path:
        sys.path.insert(0, module_dir)
        added_to_sys_path = True

    try:
        module_name = f"user_model_{resolved_path.stem}_{abs(hash(str(resolved_path)))}"
        spec = importlib.util.spec_from_file_location(module_name, resolved_path)
        if spec is None or spec.loader is None:
            raise ImportError(f"Unable to load Python module from: {resolved_path}")

        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        if added_to_sys_path:
            try:
                sys.path.remove(module_dir)
            except ValueError:
                pass

    if not hasattr(module, variable_name):
        raise AttributeError(
            f"Variable '{variable_name}' was not found in model file: {resolved_path}"
        )
    return getattr(module, variable_name)


def _read_text_file(file_path: str) -> str:
    """Read an NL description from a plain text file."""
    resolved_path = Path(file_path).expanduser().resolve()
    if not resolved_path.is_file():
        raise FileNotFoundError(f"Description file not found: {resolved_path}")
    return resolved_path.read_text(encoding="utf-8").strip()


def _load_models():
    """Load the configured domain and GUI models."""
    domain_model = _load_variable_from_python_file(DOMAIN_MODEL_FILE, DOMAIN_MODEL_VAR)
    gui_model = _load_variable_from_python_file(GUI_MODEL_FILE, GUI_MODEL_VAR)
    return domain_model, gui_model


def run_pipeline_wizard(host: str = "127.0.0.1", port: int = 8765) -> None:
    """Delegate the wizard UI to WebAppGenerator."""
    domain_model, gui_model = _load_models()
    backend_default = (
        _read_text_file(BACKEND_POLICY_NL_DESCRIPTION_FILE)
        if Path(BACKEND_POLICY_NL_DESCRIPTION_FILE).is_file()
        else ""
    )
    gui_default = (
        _read_text_file(GUI_POLICY_NL_DESCRIPTION_FILE)
        if Path(GUI_POLICY_NL_DESCRIPTION_FILE).is_file()
        else ""
    )
    WebAppGenerator.run_policy_input_wizard(
        model=domain_model,
        gui_model=gui_model,
        output_dir=OUTPUT_DIR,
        default_domain_model_file=DOMAIN_MODEL_FILE,
        default_gui_model_file=GUI_MODEL_FILE,
        domain_model_var=DOMAIN_MODEL_VAR,
        gui_model_var=GUI_MODEL_VAR,
        default_backend_description=backend_default,
        default_gui_description=gui_default,
        default_api_key=OPENAI_API_KEY,
        llm_model=LLM_MODEL,
        base_url=OPENAI_BASE_URL,
        include_backend_policy=True,
        include_model_file_inputs=True,
        host=host,
        port=port,
    )


def run_configured_pipeline() -> None:
    """Run the pipeline with backend-only, GUI-only, or combined policy input."""
    if not OPENAI_API_KEY:
        raise RuntimeError(
            "OPENAI_API_KEY is empty. Set it in this file or export it as an environment variable."
        )

    print("Loading models...")
    domain_model, gui_model = _load_models()

    backend_policy_description = ""
    backend_policy_path = Path(BACKEND_POLICY_NL_DESCRIPTION_FILE)
    if backend_policy_path.exists() and not backend_policy_path.is_file():
        raise RuntimeError(f"Backend policy description path is not a file: {backend_policy_path}")
    if backend_policy_path.is_file() and backend_policy_path.read_text(encoding="utf-8").strip():
        backend_policy_description = _read_text_file(BACKEND_POLICY_NL_DESCRIPTION_FILE)

    gui_policy_path = Path(GUI_POLICY_NL_DESCRIPTION_FILE)
    if gui_policy_path.exists() and not gui_policy_path.is_file():
        raise RuntimeError(f"GUI policy description path is not a file: {gui_policy_path}")

    gui_policy_description = ""
    if gui_policy_path.is_file() and gui_policy_path.read_text(encoding="utf-8").strip():
        gui_policy_description = _read_text_file(GUI_POLICY_NL_DESCRIPTION_FILE)
    if not backend_policy_description and not gui_policy_description:
        raise RuntimeError(
            "No policy descriptions were provided. Add a backend policy file, a GUI policy file, or both."
        )

    result = WebAppGenerator.generate_from_policy_descriptions(
        model=domain_model,
        gui_model=gui_model,
        output_dir=OUTPUT_DIR,
        backend_policy_description=backend_policy_description,
        gui_policy_description=gui_policy_description,
        api_key=OPENAI_API_KEY,
        llm_model=LLM_MODEL,
        base_url=OPENAI_BASE_URL,
    )

    print("Pipeline finished successfully.")
    print(f"Generated app directory: {result['output_dir']}")
    if result["backend_policy_generated"]:
        print(f"Backend policies file: {result['backend_policy_path']}")
    if result["gui_policy_generated"]:
        print(f"GUI policies file: {result['gui_policy_path']}")


def main() -> None:
    """Launch the generator-owned wizard by default, or run directly from files."""
    parser = argparse.ArgumentParser(description="BESSER NL-to-policy pipeline")
    parser.add_argument(
        "--from-files",
        action="store_true",
        help="Generate directly from the configured text files instead of opening the wizard.",
    )
    parser.add_argument("--host", default="127.0.0.1", help="Host for the wizard server.")
    parser.add_argument("--port", type=int, default=8765, help="Port for the wizard server.")
    args = parser.parse_args()

    if args.from_files:
        run_configured_pipeline()
        return

    run_pipeline_wizard(host=args.host, port=args.port)


if __name__ == "__main__":
    main()
