
import os
import sys

# Add BESSER-PolicyDSL to the path so the 'besser' package is importable
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "BESSER-PolicyDSL"))

from besser.generators.web_app.web_app_generator import WebAppGenerator

# Import your models
from besser_model import domain_model, gui_model
from policy_model_new_version import book_policy

# Output directory for generated app (relative to this script)
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "generated_app")

if __name__ == "__main__":
    generator = WebAppGenerator(
        model=domain_model,
        gui_model=gui_model,
        output_dir=OUTPUT_DIR,
        policy_model=book_policy,
    )

    generator.generate()

    print("[OK] Scenario 1 app generated (backend policy-aware) ->", OUTPUT_DIR)
