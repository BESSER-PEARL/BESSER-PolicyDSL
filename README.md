# PolicyDSL: A Model-Driven Framework for Consistent Multi-Layer Fine-Grained Access Control

This repository currently contains the implementation of the **PolicyDSL** work inside the broader BESSER codebase. PolicyDSL is the policy-aware extension of B-UML used to model subjects, protected resources, permissions, constraints, and policy rules, then drive policy-aware code generation for generated applications.

The policy-aware stack in this repository includes:

- the PolicyDSL
 metamodel under `besser/BUML/metamodel/policy_aware`
- validation and generation support for policy-aware data-driven applications
- a natural-language extension that drafts policy models through an LLM-assisted intermediate representation
- an optional AI-agent-aware extension that models delegation between users and AI agents



## PolicyDSL at a Glance

PolicyDSL adds a policy-aware layer to BESSER applications.

- **Subjects** represent the actors that request access, such as roles, users, and AI agents.
- **Resources** represent protected GUI views, components, actions, or backend data operations.
- **Permissions** define what can be done. Backend permissions include `VIEW`, `EDIT`, `CREATE`, `DELETE`; GUI permissions add `ENABLE`, `DISABLE`, `HIDE`, and `MASK`.
- **Policy rules** connect subjects, resources, effects (`ALLOW` / `DENY`), permissions, and optional constraints.
- **Extensions** support natural-language policy drafting and delegated AI-agent execution without changing the PolicyDSL core.

A policy can be supplied to the data-driven-app generator in two ways:

- `policy_model=` — a backend policy enforced by the generated FastAPI backend (serialized to `backend/policies.json`).
- `gui_policy_model=` — a GUI policy enforced by the generated React frontend (serialized to `frontend/public/gui_policies.json`).

The generated policy-aware data-driven application pipeline follows these stages:

1. Model the domain, GUI, and PolicyDSL artifacts.
2. Validate the policy model before generation.
3. Serialize the policy model into runtime JSON artifacts.
4. Generate the application backend and frontend.
5. Optionally compose the NL and AI-agent-aware extensions on top of the same policy core.

## Specifying Policies

Policies can be authored in two ways. Both paths produce the same BESSER `Policy` / `PolicyRule` objects, which are validated and then serialized into the runtime JSON artifacts.

### 1. Programmatically (Python)

Since B-UML is the modeling backbone of BESSER, policies can be defined directly in Python by instantiating the metaclasses of the metamodel (`Role`, `PolicyRule`, `PermissionType`, `EffectType`, `Policy`) and referencing the target `NamedElement`s of the Structural and GUI models. This gives full, explicit control over every rule.



### 2. Natural language (LLM-assisted)

Alternatively, describe the intended access rules in plain natural language and let an LLM perform the transformation into the same metaclass instances.


## Installation
Follow these steps to set up PolicyDSL locally.


### Step 1: Clone the Repository

```bash
git clone https://github.com/BESSER-PEARL/BESSER-PolicyDSL.git
cd BESSER-PolicyDSL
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

### Step 3: Run a PolicyDSL Example

To verify your setup, run a sample PolicyDSL application:

```bash
python examples/agent_aware_library_example.py
```

This example demonstrates:
- Domain model definition
- GUI model generation
- PolicyDSL policy specification
- Optional AI-agent-aware extensions
- Automatic generation of a policy-aware data-driven application

---


## Examples

You can also run the provided scripts for the two enforcement scenarios:

```bash
python example_usage_scripts/run_scenario1.py   # Back-end enforcement
python example_usage_scripts/run_scenario2.py   # Front-end enforcement
```




These scripts provide minimal, reproducible examples of generating policy-aware applications using PolicyDSL.

## Documentation

The Read the Docs site includes documentation for the broader BESSER platform and now also covers the PolicyDSL-specific additions in this repository. The main entry points are:

- [PolicyDSL metamodel documentation](https://github.com/BESSER-PEARL/BESSER-PolicyDSL/blob/main/docs/source/buml_language/model_types/policyml.rst)
- [Policy-aware pipeline and extensions](https://github.com/BESSER-PEARL/BESSER-PolicyDSL/blob/main/docs/source/policyml_pipeline.rst)
- [PolicyDSL examples](https://github.com/BESSER-PEARL/BESSER-PolicyDSL/blob/main/docs/source/examples/policyml_examples.rst)
- [AI-agent-aware access control extension](https://github.com/BESSER-PEARL/BESSER-PolicyDSL/blob/main/examples/ai_agent_example/README.md)



## Contact
You can reach us at: [info@besser-pearl.org](mailto:info@besser-pearl.org)

Website: https://besser-pearl.org

## License

This project is licensed under the [MIT](https://mit-license.org/) license.
