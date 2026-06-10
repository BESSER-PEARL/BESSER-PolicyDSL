PolicyML Web App Examples (Two Scenarios)
=========================================

These examples show how the **PolicyML pipeline** turns a *code-defined* access-control
policy into a **policy-aware web application**. Both live under
``extended_examples/two_scenarios_examples/`` and target the same *Library* domain
(roles: ``Librarian``, ``Faculty``, ``Student``; entities: ``Book``, ``Author``,
``Library``), but they exercise two different entry points of
:class:`WebAppGenerator`:

- **Scenario 1 — Backend-first:** a full-stack app where a single :class:`Policy`
  drives **backend** access control (entity actions and field visibility), passed
  via ``policy_model=``.
- **Scenario 2 — Frontend-only:** a **GUI** policy that drives screen access, button
  behavior, and field masking/hiding, passed via ``gui_policy_model=``.

Unlike the NL examples, the policies here are written directly in Python using the
PolicyML metamodel (:class:`Role`, :class:`Permission`, :class:`Resource`,
:class:`PolicyRule`, :class:`Policy`) — no LLM step is involved.

Common building blocks
-----------------------

Every policy is assembled from the same PolicyML primitives:

.. code-block:: python

   from besser.BUML.metamodel.policy_aware.policy_aware import (
       Policy, PolicyRule, Role, Permission, PermissionType, EffectType,
       Resource, ResourceType,
   )

   # Subjects (roles)
   librarian_role = Role(id="role_librarian", name="Librarian")
   faculty_role   = Role(id="role_faculty",   name="Faculty")
   student_role   = Role(id="role_student",   name="Student")

   # Permissions
   perm_view   = Permission(permission_type=PermissionType.VIEW)
   perm_edit   = Permission(permission_type=PermissionType.EDIT)
   perm_delete = Permission(permission_type=PermissionType.DELETE)

Each :class:`PolicyRule` ties a **subject** (role) to a **resource** with a
**permission** and an **effect** (``ALLOW`` or ``DENY``). Rules are then collected
into a :class:`Policy`.

Scenario 1 — Backend-first
--------------------------

Location: ``extended_examples/two_scenarios_examples/scenario_1_backend_first/``

.. code-block:: text

   scenario_1_backend_first/
   ├── besser_model.py              # domain_model + gui_model
   ├── policies_model.py            # book_policy (the backend Policy)
   ├── script_backed_frontend.py    # Entry point: runs WebAppGenerator
   └── generated_app/               # Generated FastAPI backend + React frontend

The policy in ``policies_model.py`` defines **operation-level** resources
(view / create / edit / delete actions per entity) and **field-level** resources
(which ``Book`` fields each role may see):

.. code-block:: python

   book_edit_action = Resource(id="book_edit_action", name=Book.name,
                               resource_type=ResourceType.ACTION)

   rule_librarian_can_edit_book = PolicyRule(
       id="rule_librarian_can_edit_book",
       name="LibrarianCanEditBook",
       effect=EffectType.ALLOW,
       subject=librarian_role,
       resource=book_edit_action,
       permission=perm_edit,
   )

   rule_faculty_cannot_delete_book = PolicyRule(
       id="rule_faculty_cannot_delete_book",
       name="FacultyCannotDeleteBook",
       effect=EffectType.DENY,
       subject=faculty_role,
       resource=book_delete_action,
       permission=perm_disable,
   )

   book_policy = Policy(id="policy_book_management",
                        name="BookManagementPolicy", priority=1)
   book_policy.rules = [rule_librarian_can_edit_book,
                        rule_faculty_cannot_delete_book, ...]

The script wires the domain model, GUI model, and policy into the generator:

.. code-block:: python

   from besser_model import domain_model, gui_model
   from policies_model import book_policy
   from besser.generators.web_app.web_app_generator import WebAppGenerator

   generator = WebAppGenerator(
       model=domain_model,
       gui_model=gui_model,
       output_dir="generated_app",
       policy_model=book_policy,
   )
   generator.generate()

Run it from the scenario directory:

.. code-block:: bash

   cd extended_examples/two_scenarios_examples/scenario_1_backend_first
   python script_backed_frontend.py

The generated app appears in ``generated_app/``. The backend policy is serialized
to ``generated_app/backend/policies.json`` (roles, permissions, resources, and
rules), and the FastAPI backend enforces it at the API layer.

Scenario 2 — Frontend-only
--------------------------

Location: ``extended_examples/two_scenarios_examples/scenario_2_frontend_only/``

.. code-block:: text

   scenario_2_frontend_only/
   ├── besser_model_for_frontend.py   # domain_model + gui_model
   ├── policy_model_gui.py            # library_policy (the GUI Policy)
   ├── script_frontend.py             # Entry point: runs WebAppGenerator
   └── generated_app/                 # Generated app (GUI policy enforced)

The GUI policy in ``policy_model_gui.py`` covers three kinds of UI resources:

- **Screens** — whether a role can open the ``Book`` / ``Author`` / ``Library`` screen.
- **Buttons** — whether the edit / add / delete buttons are enabled, disabled, or hidden.
- **Fields** — whether a field is visible, ``MASK``-ed, or ``HIDE``-n per role.

It uses the richer GUI permission set (``ENABLE``, ``DISABLE``, ``HIDE``, ``MASK``,
``VIEW``):

.. code-block:: python

   from besser.BUML.metamodel.gui import Button, ButtonActionType, ButtonType

   perm_mask = Permission(permission_type=PermissionType.MASK)
   perm_hide = Permission(permission_type=PermissionType.HIDE)

   # Faculty sees the author email, but masked; students don't see it at all
   rule_faculty_email_mask = PolicyRule(
       id="rule_faculty_email_mask", name="FacultyMaskedEmail",
       effect=EffectType.ALLOW, subject=faculty_role,
       resource=Author_email, permission=perm_mask,
   )
   rule_student_email_hide = PolicyRule(
       id="rule_student_email_hide", name="StudentNoEmail",
       effect=EffectType.DENY, subject=student_role,
       resource=Author_email, permission=perm_hide,
   )

   library_policy = Policy(id="policy_library_access",
                           name="LibraryAccessPolicy", priority=1)
   library_policy.rules = {rule_faculty_email_mask, rule_student_email_hide, ...}

The script passes the policy through ``gui_policy_model=``:

.. code-block:: python

   from besser_model_for_frontend import domain_model, gui_model
   from policy_model_gui import library_policy
   from besser.generators.web_app.web_app_generator import WebAppGenerator

   generator = WebAppGenerator(
       model=domain_model,
       gui_model=gui_model,
       output_dir="generated_app",
       gui_policy_model=library_policy,
   )
   generator.generate()

Run it from the scenario directory:

.. code-block:: bash

   cd extended_examples/two_scenarios_examples/scenario_2_frontend_only
   python script_frontend.py

Here the policy is serialized to
``generated_app/frontend/public/gui_policies.json`` and is enforced in the React
frontend (screen routing, button state, and field masking/hiding).

Comparing the two scenarios
---------------------------

.. list-table::
   :header-rows: 1
   :widths: 25 35 35

   * - Aspect
     - Scenario 1 (Backend-first)
     - Scenario 2 (Frontend-only)
   * - Policy file
     - ``policies_model.py`` (``book_policy``)
     - ``policy_model_gui.py`` (``library_policy``)
   * - Generator argument
     - ``policy_model=``
     - ``gui_policy_model=``
   * - Resources
     - Entity actions + fields
     - Screens, buttons, fields
   * - Typical permissions
     - ``VIEW``, ``CREATE``, ``EDIT``, ``DELETE``
     - ``VIEW``, ``ENABLE``, ``DISABLE``, ``HIDE``, ``MASK``
   * - Generated policy artifact
     - ``backend/policies.json``
     - ``frontend/public/gui_policies.json``
   * - Enforcement point
     - FastAPI backend
     - React frontend

.. note::
   Both scenarios add the local BESSER source root to ``sys.path`` at the top of
   their scripts, so they can be run directly with ``python`` without installing
   the package. The committed ``generated_app/`` directories are sample outputs —
   re-running the scripts regenerates them.

Related documentation
----------------------

For the metamodel details, see :doc:`buml_language/model_types/policyml`.

For the generation flow and optional extensions, see :doc:`policyml_pipeline`.
