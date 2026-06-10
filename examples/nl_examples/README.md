# NL Examples — Natural-Language → Policy-Aware Web App

This directory contains end-to-end examples that show how BESSER turns a
**natural-language (NL) description of access-control rules** into a
**policy-aware web application**. Each example starts from plain-English policy
text plus a BESSER domain/GUI model, runs the NL-to-policy pipeline
(`WebAppGenerator`), and produces a runnable React frontend + FastAPI backend
whose behavior is enforced by the generated policies.

The pipeline can be driven two ways:

- **Wizard (default):** launches a small local web UI to upload models, paste/edit
  NL policy descriptions, and trigger generation.
- **`--from-files`:** bypasses the UI and generates directly from the configured
  text files (handy for scripted/repeatable runs).

Both modes call the same OpenAI-backed pipeline:
*NL description → policy model → validation → JSON policy files → generated app.*

## Scenarios

### `scenario_1_backend_first_example/` — Backend + GUI policies
A "full" example that generates **both** a backend access-control policy and a
GUI access-control policy for a *Library* application (roles: `Librarian`,
`Faculty`, `Student`; entities: `Book`, `Author`, `Library`).

- Backend policies cover entity-level actions (view / create / edit / delete) and
  field-level visibility.
- GUI policies cover screen access, button behavior, and field masking/visibility.

### `scenario_2_frontend_only_example/` — GUI policies only
The same Library domain, but the pipeline generates **only** the GUI
(frontend) access-control policy. The backend policy step is disabled
(`include_backend_policy=False`).

## Layout of each scenario

```
scenario_*/
├── input_models/
│   ├── besser_model(GUI&Domain_models).py   # BESSER domain + GUI model (pipeline input)
│   └── nl_description_examples/
│       ├── backend/policies.txt             # NL backend access-control rules
│       └── frontend/policies.txt            # NL GUI access-control rules
├── script/
│   └── script_*.py                          # Pipeline entrypoint (wizard or --from-files)
└── generated_app/
    └── generated_app_nl_input/             # Generated, runnable app
        ├── backend/                         # FastAPI app, pydantic classes, policies.json
        ├── frontend/                        # React/Vite app, public/gui_policies.json
        └── docker-compose.yml
```

> `node_modules/` and `__pycache__/` under `generated_app/` are build artifacts.

## Running an example

The scripts add the BESSER source root to `sys.path` automatically, so run them
directly with Python.

1. **Set your API key** (the pipeline uses an OpenAI-compatible chat endpoint):

   ```powershell
   $env:OPENAI_API_KEY = "sk-..."
   ```

   The default model is `gpt-4.1-mini` (configurable in the script).

2. **Launch the wizard** (default):

   ```powershell
   python scenario_1_backend_first_example/script/script_test_pipeline_nl_input.py
   ```

   Then open the printed URL (default `http://127.0.0.1:8765`) to upload models,
   review/edit the NL policy text, and generate the app.

3. **Or generate directly from the configured text files** (no UI):

   ```powershell
   python scenario_1_backend_first_example/script/script_test_pipeline_nl_input.py --from-files
   ```

   For scenario 2, use `scenario_2_frontend_only_example/script/script_frontend_nl_input.py`.

Optional flags: `--host` and `--port` control the wizard server address.

## Outputs

On success the pipeline writes a generated app into
`generated_app/generated_app_nl_input/` and prints the output directory plus the
generated policy file paths:

- `backend/policies.json` — backend access-control policy (roles, permissions,
  resources, rules). *(scenario 1 only)*
- `frontend/public/gui_policies.json` — GUI access-control policy (screen access,
  buttons, field visibility/masking).

The generated frontend and backend each ship with their own `Dockerfile`, and a
top-level `docker-compose.yml` is provided to run them together.

## Notes

- Examples target the *Library* domain and a fixed role set (`Librarian`,
  `Faculty`, `Student`); edit the wizard text areas to experiment with different rules.
- The committed `generated_app/` directories are sample outputs — re-running the
  pipeline regenerates them.
