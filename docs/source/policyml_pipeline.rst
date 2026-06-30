PolicyDSL Pipeline
=================

This page describes the policy-aware generation pipeline implemented in this repository and the two optional extensions currently built on top of it.

.. image:: img/policyml_approach.png
  :width: 800
  :alt: PolicyDSL approach
  :align: center


Core Pipeline
-------------

The base PolicyDSL workflow keeps policy modeling, validation, serialization, and code generation as distinct stages:

1. **Model the application (user-defined)**
   Create the Structural model, GUI model, and PolicyDSL artifacts.
2. **Build PolicyDSL rules (user-defined)**
   Define subjects, resources, permissions, effects, and optional constraints.
3. **Validate the policy model**
   Check for conflicting rules, missing visibility conditions, and other inconsistencies before generation.
4. **Generate runtime policy artifacts**
   Serialize the validated model into JSON documents consumed by the generated application.
5. **Generate the application**
   Produce back-end and front-end code that enforce the generated policy artifacts.

This separation keeps the policy metamodel stable and makes failures visible early, before the application is generated.

Pipeline Stages in More Detail
------------------------------

**Model definition**
The developer defines the domain model, the GUI model, and one or more PolicyDSL policies. Resources typically align with generated views, actions, or data operations (in the current version, policies can be specified either programmatically or via a natural-language interface).

**Validation**
The validator checks the PolicyDSL model for problems such as contradictory permissions, duplicate rule identifiers, missing supporting rules, or policy situations that would lead to inconsistent generated behavior.

**Serialization**
After validation, JSON generators transform the metamodel objects into runtime policy artifacts. These JSON files are what the generated application consumes during enforcement.

**Application generation**
The data-driven application generator incorporates the generated artifacts into the back-end and front-end so access-control decisions are enforced consistently at runtime.

Natural-Language Extension
--------------------------

The natural-language extension keeps LLM usage outside the runtime enforcement path. Its role is to help draft PolicyDSL models, not to replace them.

The implemented flow is:

1. A user writes a natural-language policy description.
2. An LLM produces an intermediate structured policy draft.
3. The adapter converts that draft into BESSER ``Policy`` and ``PolicyRule`` objects.
4. The resulting model is validated with the normal PolicyDSL validator.
5. If validation succeeds, the standard JSON generation and application generation pipeline continues.

This makes the LLM an authoring aid while keeping the generated runtime artifacts grounded in the metamodel and validator.

AI-Agent-Aware Extension
------------------------

The AI-agent-aware extension adds delegated execution on top of the same PolicyDSL core.

Its main steps are:

1. Model the initiating user policy.
2. Model a separate policy for AI agents.
3. Define delegation rules that bind a user, an agent, a resource, and a permission.
4. Attach delegation constraints such as approval requirements or autonomous-mode restrictions.
5. Validate that delegated permissions do not exceed what the initiating user is allowed to do.
6. Generate a separate ``agent_policy_extension.json`` artifact and expose delegated evaluation in the generated back-end.

The extension is intentionally modular. It does not alter the PolicyDSL core classes or the basic human-only policy path.

How the Extensions Fit Together
-------------------------------

The two extensions serve different goals and can be composed:

- The **natural-language extension** helps author PolicyDSL models.
- The **AI-agent-aware extension** changes how a generated application evaluates delegated requests.

Both extensions still rely on the same PolicyDSL foundation: explicit policy objects, validator-driven checks, and generated runtime JSON artifacts.