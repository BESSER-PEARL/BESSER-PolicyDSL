# Agent-Aware Library Example

This example generates a policy-aware web app with an AI-agent-aware access-control extension.

Files:

- `examples/agent_aware_library_example.py`: builds the domain model, GUI model, backend policy, and agent extension, then generates the app.
- `examples/check_agent_aware_results.ps1`: calls the generated backend endpoints to validate delegated authorization.

The generated app now also contains:

- `HOW_TO_RUN.txt`: short run instructions.
- `seed_sample_data.ps1`: inserts a couple of libraries and one author so the UI is not empty.
- `examples/seed_agent_aware_library_data.ps1`: inserts one library, one author, and one book so the frontend tables show data.

Default output folder:

- `../generated_agent_aware_library_app` relative to the `BESSER/` repository root.