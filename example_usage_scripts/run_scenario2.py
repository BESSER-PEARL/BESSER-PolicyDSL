


import os
import sys

# Add BESSER-PolicyDSL to the path so the 'besser' package is importable
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "BESSER-PolicyDSL"))

from besser.generators.web_app.web_app_generator import WebAppGenerator

# Import your models
from besser_model_for_frontend import domain_model, gui_model
from policy_model_gui_new_version import library_policy

# Output directory for generated app (relative to this script)
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "generated_app_s_2")

if __name__ == "__main__":
    generator = WebAppGenerator(
        model=domain_model,
        gui_model=gui_model,
        output_dir=OUTPUT_DIR,
        gui_policy_model=library_policy,
    )

    generator.generate()

    print("[OK] Scenario 2 app generated (GUI policy-aware) ->", OUTPUT_DIR)
