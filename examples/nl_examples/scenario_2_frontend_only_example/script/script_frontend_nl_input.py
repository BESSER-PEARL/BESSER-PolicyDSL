"""Entrypoint for the GUI-policy web-app pipeline (updated).

Updated for the simplified policy_aware metamodel. The metamodel-related work
lives in the library (llm_policy_adapter / web_app_generator). This script
itself only needed:
  * a corrected ``besser`` import path. The original computed
    ``_REPO_ROOT / "BESSER"`` which does not exist in this layout; the package
    root is the BESSER-PolicyML directory itself.
  * model-file paths pointing at this example's ``input_models`` folder.

NOTE: To actually run generation you still need (a) an OPENAI_API_KEY and
(b) the GUI NL description text file referenced below. Without an API key the
pipeline raises a clear error; the default mode opens the wizard UI.
"""

import argparse
import importlib.util
import os
import sys
from pathlib import Path
from typing import Any


_THIS_DIR = Path(__file__).resolve().parent
_EXAMPLE_DIR = _THIS_DIR.parent
# .../examples/nl_examples/scenario_2_frontend_only_example/script -> BESSER-PolicyML
_BESSER_SRC_ROOT = str(_THIS_DIR.parents[3])
if _BESSER_SRC_ROOT not in sys.path:
    sys.path.insert(0, _BESSER_SRC_ROOT)


from besser.generators.web_app.web_app_generator import WebAppGenerator  # noqa: E402


def _resolve_first_existing_file(*candidate_paths: Path) -> str:
    """Return the first existing file from the provided candidates."""
    for candidate_path in candidate_paths:
        resolved_candidate = candidate_path.expanduser().resolve()
        if resolved_candidate.is_file():
            return str(resolved_candidate)
    return ""


DOMAIN_MODEL_FILE = _resolve_first_existing_file(
    _EXAMPLE_DIR / "input_models" / "besser_model(GUI&Domain_models).py",
    _THIS_DIR / "besser_model_for_frontend.py",
    _EXAMPLE_DIR / "besser_model_for_frontend.py",
)
DOMAIN_MODEL_VAR = "domain_model"

GUI_MODEL_FILE = DOMAIN_MODEL_FILE
GUI_MODEL_VAR = "gui_model"

GUI_POLICY_NL_DESCRIPTION_FILE = str(_THIS_DIR / "gui_policy_nl.txt")

OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
LLM_MODEL = "gpt-4.1-mini"
OPENAI_BASE_URL = "https://api.openai.com/v1/chat/completions"

OUTPUT_DIR = str(_THIS_DIR / "generated_app_nl_input")


def _load_variable_from_python_file(file_path: str, variable_name: str) -> Any:
    """Import a Python file by path and return the requested exported variable."""
    resolved_path = Path(file_path).expanduser().resolve()
    if not resolved_path.is_file():
        raise FileNotFoundError(f"Model file not found: {resolved_path}")

    module_name = f"user_model_{resolved_path.stem}_{abs(hash(str(resolved_path)))}"
    module_dir = str(resolved_path.parent)
    added_to_sys_path = False
    if module_dir not in sys.path:
        sys.path.insert(0, module_dir)
        added_to_sys_path = True

    try:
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
    if not DOMAIN_MODEL_FILE or not GUI_MODEL_FILE:
        raise RuntimeError(
            "No default model files were found for this example. Open the wizard and upload the domain and GUI model files there."
        )
    domain_model = _load_variable_from_python_file(DOMAIN_MODEL_FILE, DOMAIN_MODEL_VAR)
    gui_model = _load_variable_from_python_file(GUI_MODEL_FILE, GUI_MODEL_VAR)
    return domain_model, gui_model


def run_pipeline_wizard(host: str = "127.0.0.1", port: int = 8765) -> None:
    """Delegate the wizard UI to WebAppGenerator."""
    domain_model, gui_model = _load_models()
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
        default_gui_description=gui_default,
        default_api_key=OPENAI_API_KEY,
        llm_model=LLM_MODEL,
        base_url=OPENAI_BASE_URL,
        include_backend_policy=False,
        include_model_file_inputs=True,
        host=host,
        port=port,
    )


def run_configured_pipeline() -> None:
    """Run the pipeline as GUI NL -> GUI policy model -> validation -> JSON generation."""
    if not OPENAI_API_KEY:
        raise RuntimeError(
            "OPENAI_API_KEY is empty. Set it in this file or export it as an environment variable."
        )

    print("Loading models...")
    domain_model, gui_model = _load_models()

    gui_policy_path = Path(GUI_POLICY_NL_DESCRIPTION_FILE)
    if not gui_policy_path.is_file():
        raise RuntimeError(f"GUI policy description file was not found: {gui_policy_path}")

    gui_policy_description = _read_text_file(GUI_POLICY_NL_DESCRIPTION_FILE)
    if not gui_policy_description:
        raise RuntimeError("GUI policy description file is empty.")

    result = WebAppGenerator.generate_from_policy_descriptions(
        model=domain_model,
        gui_model=gui_model,
        output_dir=OUTPUT_DIR,
        gui_policy_description=gui_policy_description,
        api_key=OPENAI_API_KEY,
        llm_model=LLM_MODEL,
        base_url=OPENAI_BASE_URL,
    )

    print("Pipeline finished successfully.")
    print(f"Generated app directory: {result['output_dir']}")
    if result["gui_policy_generated"]:
        print(f"GUI policies file: {result['gui_policy_path']}")


def main() -> None:
    """Launch the generator-owned wizard by default, or run directly from files."""
    parser = argparse.ArgumentParser(description="BESSER GUI NL-to-policy pipeline")
    parser.add_argument(
        "--from-files",
        action="store_true",
        help="Generate directly from the configured text file instead of opening the wizard.",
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
