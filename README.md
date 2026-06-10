# PolicyML: A Model-Driven Framework for Consistent Multi-Layer Fine-Grained Access Control

This repository currently contains the implementation of the **PolicyML** work inside the broader BESSER codebase. PolicyML is the policy-aware extension of B-UML used to model subjects, protected resources, permissions, constraints, and policy rules, then drive policy-aware code generation for generated applications.

The policy-aware stack in this repository includes:

- the PolicyML metamodel under `besser/BUML/metamodel/policy_aware`
- validation and generation support for policy-aware web applications
- an optional natural-language extension that drafts policy models through an LLM-assisted intermediate representation
- an optional AI-agent-aware extension that models delegation between users and AI agents


**Check out the official [documentation](https://besser.readthedocs.io/en/latest/)**

## PolicyML at a Glance

PolicyML adds a policy-aware layer to BESSER applications.

- **Subjects** represent the actors that request access, such as roles, users, and AI agents.
- **Resources** represent protected GUI views, components, actions, or backend data operations.
- **Permissions** define what can be done. Backend permissions include `VIEW`, `EDIT`, `CREATE`, `DELETE`; GUI permissions add `ENABLE`, `DISABLE`, `HIDE`, and `MASK`.
- **Policy rules** connect subjects, resources, effects (`ALLOW` / `DENY`), permissions, and optional constraints.
- **Extensions** support natural-language policy drafting and delegated AI-agent execution without changing the PolicyML core.

A policy can be supplied to the web-app generator in two ways:

- `policy_model=` — a backend policy enforced by the generated FastAPI backend (serialized to `backend/policies.json`).
- `gui_policy_model=` — a GUI policy enforced by the generated React frontend (serialized to `frontend/public/gui_policies.json`).

The generated policy-aware web application pipeline follows these stages:

1. Model the domain, GUI, and PolicyML artifacts.
2. Validate the policy model before generation.
3. Serialize the policy model into runtime JSON artifacts.
4. Generate the application backend and frontend.
5. Optionally compose the NL and AI-agent-aware extensions on top of the same policy core.

## Installation

BESSER requires **Python 3.10 or higher**. We recommend using a virtual environment (e.g., [venv](https://docs.python.org/3/tutorial/venv.html) or [conda](https://docs.conda.io/en/latest/)) to manage dependencies.

The latest stable version of BESSER is available on PyPI and can be installed using:

```bash
pip install besser
```

BESSER can be used with common Python IDEs such as [VS Code](https://code.visualstudio.com/), [PyCharm](https://www.jetbrains.com/pycharm/), or [Sublime Text](https://www.sublimetext.com/).

---

## Running BESSER Locally (PolicyML Setup)

If you want to **develop PolicyML, extend generators, or run policy-aware examples**, you should work with the full source code.

### Step 1: Clone the Repository

```bash
git clone https://github.com/BESSER-PEARL/BESSER-PolicyML.git
cd BESSER-PolicyML
```

---

### Step 2: Create and Activate a Virtual Environment

```bash
python -m venv venv
```

- On Windows:
```bash
venv\Scripts\activate
```

- On macOS/Linux:
```bash
source venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

---

### Step 3: Run a PolicyML Example

To verify your setup, run a sample PolicyML application:

```bash
python examples/agent_aware_library_example.py
```

This example demonstrates:
- Domain model definition
- GUI model generation
- PolicyML policy specification
- Optional AI-agent-aware extensions
- Automatic generation of a policy-aware web application

---


## Examples

There are two collections of PolicyML examples in this repository:

- **`examples/`** — the in-package agent-aware library example
  (`examples/agent_aware_library_example.py`, with a companion
  `agent_aware_library_example.md` and PowerShell helper scripts).
- **`../extended_examples/`** — broader, self-contained walkthroughs of the
  policy-aware web-app pipeline (see its
  [`README`](../extended_examples/README.md)):
  - `two_scenarios_examples/` — policies written **directly in Python**
    (backend-first via `policy_model=`, and frontend-only via `gui_policy_model=`).
  - `nl_examples/` — policies expressed in **natural language** and turned into a
    policy model by an LLM-assisted pipeline (wizard UI or `--from-files`).
  - `ai_agent_example/` — the **AI-agent-aware** delegation extension.

You can also explore the [BESSER-examples](https://github.com/BESSER-PEARL/BESSER-examples) repository for the wider platform ecosystem.

## Documentation

The Read the Docs site includes documentation for the broader BESSER platform and now also covers the PolicyML-specific additions in this repository. The main entry points are:

- [PolicyML metamodel documentation](https://besser.readthedocs.io/en/latest/buml_language/model_types/policyml.html)
- [Policy-aware pipeline and extensions](https://besser.readthedocs.io/en/latest/policyml_pipeline.html)
- [PolicyML examples](https://besser.readthedocs.io/en/latest/policyml_examples.html)
- [AI-agent-aware access control extension](https://besser.readthedocs.io/en/latest/ai_agent_aware_extension.html)


## How to cite BESSER-PolicyML

This repository has the CITATION.cff file, which activates the "Cite this repository" button in the About section (right side of the repository). The citation is in APA and BibTex format.

## Code of Conduct

At BESSER, our commitment is centered on establishing and maintaining development environments that are welcoming, inclusive, safe and free from all forms of harassment. All participants are expected to voluntarily respect and support our [Code of Conduct](CODE_OF_CONDUCT.md).

## Governance

The development of this project follows the governance rules described in the [GOVERNANCE.md](GOVERNANCE.md) document.

## Contact
You can reach us at: [info@besser-pearl.org](mailto:info@besser-pearl.org)

Website: https://besser-pearl.org

## License

This project is licensed under the [MIT](https://mit-license.org/) license.
