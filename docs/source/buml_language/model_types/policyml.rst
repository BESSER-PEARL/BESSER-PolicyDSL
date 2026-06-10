PolicyML model
==============

This section presents the **PolicyML metamodel**, which provides a policy-aware layer for BESSER applications. PolicyML lets modelers describe who may access which resource, under which permission, and under which constraints, then reuse that information during validation and code generation.

PolicyML is designed to complement the existing B-UML metamodels instead of replacing them. In practice, PolicyML references application concepts such as GUI elements, actions, and data-oriented resources, and turns them into explicit access-control artifacts that can be validated before generation.

.. image:: ../../img/policyml_mm.png
  :width: 800
  :alt: PolicyML metamodel
  :align: center



Overview
--------

A **Policy** contains an ordered collection of **PolicyRule** elements. Each rule binds together a subject, a protected resource, a permission, an effect, and optional constraints.

**1. Subjects**
PolicyML supports multiple subject types:

- ``Role`` represents a reusable access-control role.
- ``User`` represents a specific user identity.
- ``AIAgent`` extends the subject concept for delegated AI execution scenarios.

**2. Protected resources**
The metamodel distinguishes several resource kinds through ``ResourceType``:

- ``VIEW`` for containers and screens
- ``COMPONENT`` for UI elements
- ``ACTION`` for executable operations
- ``DATA`` for data bindings and field-level protection

Concrete classes such as ``ViewContainer``, ``UIComponent``, ``Action``, and ``DataBinding`` make these categories explicit in the model.

**3. Permissions and effects**
Policy decisions are expressed through:

- ``EffectType`` with ``ALLOW`` and ``DENY``
- ``PermissionType`` with values such as ``VIEW``, ``HIDE``, ``ENABLE``, ``DISABLE``, ``EDIT``, ``EXECUTE``, and ``MASK``

This separation allows the same resource to be governed with distinct effects and permissions depending on the subject and context.

**4. Constraints**
PolicyML supports constraint-based refinement through ``Constraint`` and ``ConstraintType``. Constraints can capture:

- ``CONTEXT`` conditions
- ``STATE`` conditions
- ``DATA`` conditions

These constraints are attached to policy rules and are interpreted by the validation and generation pipeline.

Supported Notations
-------------------

You can currently create and manipulate PolicyML models using:

* :doc:`Coding in Python Using the B-UML python library <../model_building/buml_core>`

Metamodel Elements
------------------

The current PolicyML implementation includes the following core concepts:

- **Identifiable**: Common base class for named policy elements.
- **Subject**, **Role**, **User**: Actors that request or receive permissions.
- **Resource**, **ViewContainer**, **UIComponent**, **Action**, **DataBinding**: Protected targets of access-control decisions.
- **Permission**: Wrapper for the selected ``PermissionType``.
- **Constraint**: Condition attached to a rule.
- **PolicyRule**: Atomic access-control rule that links effect, subject, resource, permission, and constraints.
- **Policy**: Container of ordered rules with metadata such as priority.

Agent-Aware Extension
---------------------

PolicyML also supports an optional agent-aware extension through the classes in ``besser.BUML.metamodel.policy_aware.agent_aware``:

- ``AIAgent`` models AI systems acting on behalf of users.
- ``DelegationConstraint`` captures execution-time governance conditions.
- ``DelegationRule`` binds a delegator, an agent, a resource, and a permission.
- ``AgentPolicyExtension`` packages user policy, agent policy, registered agents, and delegation rules into a separate extension artifact.

This extension remains separate from the PolicyML core so delegated AI execution can be enabled without changing the base policy metamodel.

Python Code Example
-------------------

The following example demonstrates how to create a small PolicyML model programmatically:

.. code-block:: python

    from besser.BUML.metamodel.policy_aware import (
        EffectType,
        Permission,
        PermissionType,
        Policy,
        PolicyRule,
        Resource,
        ResourceType,
        Role,
    )

    faculty = Role(id="role_faculty", name="Faculty")
    borrow_action = Resource(
        id="borrow_action",
        name="Borrow Book",
        resource_type=ResourceType.ACTION,
    )

    borrow_rule = PolicyRule(
        id="allow_faculty_borrow",
        name="AllowFacultyBorrow",
        effect=EffectType.ALLOW,
        subject=faculty,
        resource=borrow_action,
        permission=Permission(permission_type=PermissionType.CREATE),
    )

    policy = Policy(
        id="library_policy",
        name="LibraryBorrowPolicy",
        priority=1,
        rules=[borrow_rule],
    )