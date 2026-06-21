"""
Scenario 1: Back-end policy enforcement

Generates a web application where access control is enforced
at the back-end layer, with decisions propagated to the UI.
"""

from ast import Import

from besser.generators.web_app.web_app_generator import WebAppGenerator

#Import your models here

OUTPUT_DIR = "generated_app_scenario1" # optional


def main():
    """Run Scenario 1 generation."""
    generator = WebAppGenerator(
        model=domain_model, # replace with your domain model
        gui_model=gui_model, # replace with your GUI model
        output_dir=OUTPUT_DIR, # optional
        policy_model=book_policy, # replace with your back-end policy
    )

    generator.generate()

    print(f"✅ Scenario 1 generated successfully at: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()