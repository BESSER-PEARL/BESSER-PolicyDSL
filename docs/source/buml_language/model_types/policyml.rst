PolicyDSL model
==============

This section presents the **PolicyDSL metamodel**, which provides a policy-aware layer for BESSER applications. PolicyDSL lets modelers describe who may access which resource, under which permission, and under which constraints, then reuse that information during validation and code generation.

PolicyDSL is designed to complement the existing B-UML metamodels instead of replacing them. In practice, PolicyDSL references application concepts such as GUI elements, actions, and data-oriented resources, and turns them into explicit access-control artifacts that can be validated before generation.

.. image:: ../../img/policydsl_mm.png
  :width: 800
  :alt: PolicyDSL metamodel
  :align: center



Overview
--------

A **Policy** contains an ordered collection of **PolicyRule** elements. Each rule binds together a subject, a protected resource, a permission, an effect, and optional constraints.

**1. Subjects**
PolicyDSL supports multiple subject types:

- ``Role`` represents a reusable access-control role.
- ``User`` represents a specific user identity.

**2. Protected resources**
Instead of defining separate resource types, PolicyDSL directly references existing B-UML elements through ``NamedElement``.
This includes:

GUI elements (via ``ViewElement``)
Data model elements (e.g., ``Class``, ``Attribute``)
Actions and operations

This design ensures that policies are explicitly linked to the application model, not matched by name.

**3. Permissions and effects**
Policy decisions are defined using:

EffectType: ``ALLOW`` and ``DENY``
PermissionType: e.g., ``VIEW``, ``EDIT``, ``ENABLE``, ``DISABLE``, ``EXECUTE``, ``MASK``, ``CREATE``, ``DELETE``

Permissions are interpreted depending on the type of the referenced model element (UI vs data).


**4. Constraints**
Rules can be refined using ``OCLConstraint`` from the B-UML OCL metamodel.
These constraints allow conditional access based on:

Object state (e.g., self.status = ``AVAILABLE``)
Contextual data (e.g., ownership, roles)
Attribute values

Constraints are evaluated during policy enforcement.


Supported Notations
-------------------

You can currently create and manipulate PolicyDSL models using:

* :doc:`Coding in Python Using the B-UML python library <../model_building/buml_core>`

Metamodel Elements
------------------

The current PolicyDSL implementation includes the following core concepts:

- **Identifiable**: Common base class for named policy elements.
- **Subject**, **Role**, **User**: Actors that request or receive permissions.
- **NamedElement**: Referenced protected element from the application model.
- **PermissionType**: Type of action applied to the element.
- **OCLConstraint**: Conditional expression
- **PolicyRule**: Atomic access-control rule that links effect, subject, resource, permission, and constraints.
- **Policy**: Container of ordered rules with metadata such as priority.

Agent-Aware Extension
---------------------

PolicyDSL also supports an optional agent-aware extension through the classes in ``besser.BUML.metamodel.policy_aware.agent_aware``:

- ``AIAgent`` models AI systems acting on behalf of users.
- ``DelegationConstraint`` captures execution-time governance conditions.
- ``DelegationRule`` binds a delegator, an agent, a resource, and a permission.
- ``AgentPolicyExtension`` packages user policy, agent policy, registered agents, and delegation rules into a separate extension artifact.

This extension remains separate from the PolicyDSL core so delegated AI execution can be enabled without changing the base policy metamodel.

Python Code Example
-------------------

The following example demonstrates how to create a small PolicyDSL model programmatically:

.. code-block:: python

    from besser.BUML.metamodel.policy_aware import (
        EffectType,
        PermissionType,
        Policy,
        PolicyRule,
        Role,
    )

    from besser.BUML.metamodel.structural import NamedElement
    faculty = Role(id="role_faculty", name="Faculty")

    # Example resource (e.g., a UI field or data attribute)
    author_email = NamedElement(id="author_email", name="Author.email")

    rule = PolicyRule( id="rule_faculty_view_email",
        name="FacultyViewEmail",
        effect=EffectType.ALLOW,
        subject=faculty,
        resource=author_email,
        permission=PermissionType.VIEW, )

    policy = Policy( id="policy_example",
    name="ExamplePolicy",
    priority=1,
    rules=[rule],
    )

