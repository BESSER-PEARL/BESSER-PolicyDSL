"""
Scenario 2: Front-end (UI-level) policy enforcement

Generates a web application where access control is enforced
directly in the UI (e.g., hide, disable, mask elements).
"""

import os
from besser.generators.web_app.web_app_generator import WebAppGenerator


# Import your models here


def get_output_dir():
    """Create output directory relative to this script."""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_dir, "generated_app_scenario2")


def main():
    """Run Scenario 2 generation."""
    output_dir = get_output_dir()

    generator = WebAppGenerator(
        model=domain_model, # replace with your domain model
        gui_model=gui_model, # replace with your GUI model
        output_dir=output_dir, # optional
        gui_policy_model=library_policy, # replace with your UI policy
    )

    generator.generate()

    print(f"✅ Scenario 2 generated successfully at: {output_dir}")


if __name__ == "__main__":
    main()