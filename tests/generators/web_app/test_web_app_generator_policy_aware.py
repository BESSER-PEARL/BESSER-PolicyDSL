import json
import os

import pytest

from besser.BUML.metamodel.structural import (
    Class,
    DomainModel,
    Property,
    StringType,
    BinaryAssociation,
    Multiplicity,
)
from besser.BUML.metamodel.gui import GUIModel, Module, Screen, Text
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
#agent_extnsion:
from besser.BUML.metamodel.policy_aware.agent_aware import AIAgent, AgentPolicyExtension, DelegationConstraint, DelegationRule
from besser.generators.web_app import WebAppGenerator


def _find_screen(gui_model, name: str):
    for module in getattr(gui_model, "modules", []) or []:
        for screen in getattr(module, "screens", []) or []:
            if getattr(screen, "name", None) == name:
                return screen
    raise AssertionError(f"Screen '{name}' not found in GUIModel")


@pytest.fixture
def domain_model():
    """Create a minimal domain model for testing."""
    name_prop = Property(name="name", type=StringType)
    email_prop = Property(name="email", type=StringType)
    user = Class(name="User", attributes={name_prop, email_prop})

    title_prop = Property(name="title", type=StringType)
    item = Class(name="Item", attributes={title_prop})

    user_end = Property(name="user_end", type=user, multiplicity=Multiplicity(1, 1))
    item_end = Property(name="item_end", type=item, multiplicity=Multiplicity(0, "*"))
    assoc = BinaryAssociation(name="UserItem", ends={user_end, item_end})

    return DomainModel(
        name="TestModel",
        types={user, item},
        associations={assoc},
    )


@pytest.fixture
def gui_model():
    """Create a minimal GUI model for testing."""
    text1 = Text(name="title_text", content="Welcome")
    screen1 = Screen(
        name="Dashboard",
        description="Main dashboard",
        view_elements={text1},
        is_main_page=True,
    )
    module1 = Module(name="AppModule", screens={screen1})
    return GUIModel(
        name="TestApp",
        package="com.test.app",
        versionCode="1",
        versionName="1.0",
        modules={module1},
        description="Test web application",
    )


@pytest.fixture
def policy_model():
    """Minimal backend policy model that should generate backend/policies.json."""
    admin = Role(id="role_admin", name="Admin")

    # Resource is intentionally a policy-aware Resource (not a GUI ViewElement).
    dashboard = Resource(id="dashboard_view", name="Dashboard", resource_type=ResourceType.VIEW)

    view_perm = Permission(permission_type=PermissionType.VIEW)

    rule = PolicyRule(
        id="rule_1",
        name="Admin can view dashboard",
        effect=EffectType.ALLOW,
        subject=admin,
        resource=dashboard,
        permission=view_perm,
    )

    return Policy(
        id="policy_1",
        name="BackendPolicy",
        priority=1,
        rules=[rule],
    )


@pytest.fixture
def gui_policy_model(gui_model):
    """Minimal GUI policy model that should generate frontend/public/gui_policies.json."""
    admin = Role(id="role_admin", name="Admin")
    screen = _find_screen(gui_model, "Dashboard")

    view_perm = Permission(permission_type=PermissionType.VIEW)
    rule = PolicyRule(
        id="gui_rule_1",
        name="Admin can view dashboard screen",
        effect=EffectType.ALLOW,
        subject=admin,
        resource=screen,
        permission=view_perm,
    )

    return Policy(
        id="gui_policy_1",
        name="GUIPolicy",
        priority=1,
        rules=[rule],
    )


def test_policy_model_generates_backend_policies_json(domain_model, gui_model, policy_model, tmpdir):
    output_dir = tmpdir.mkdir("output")

    WebAppGenerator(
        model=domain_model,
        gui_model=gui_model,
        output_dir=str(output_dir),
        policy_model=policy_model,
    ).generate()

    policies_path = os.path.join(str(output_dir), "backend", "policies.json")
    assert os.path.isfile(policies_path), "backend/policies.json should be generated when policy_model is set"

    with open(policies_path, encoding="utf-8") as fh:
        payload = json.load(fh)

    assert "roles" in payload and "rules" in payload and "policies" in payload
    assert any(role.get("id") == "role_admin" for role in payload["roles"])
    assert any(rule.get("id") == "rule_1" for rule in payload["rules"])


def test_gui_policy_model_generates_frontend_gui_policies_json(domain_model, gui_model, gui_policy_model, tmpdir):
    output_dir = tmpdir.mkdir("output")

    WebAppGenerator(
        model=domain_model,
        gui_model=gui_model,
        output_dir=str(output_dir),
        gui_policy_model=gui_policy_model,
    ).generate()

    gui_policies_path = os.path.join(str(output_dir), "frontend", "public", "gui_policies.json")
    assert os.path.isfile(gui_policies_path), "frontend/public/gui_policies.json should be generated when gui_policy_model is set"

    with open(gui_policies_path, encoding="utf-8") as fh:
        payload = json.load(fh)

    assert payload["policy_id"] == "gui_policy_1"
    assert any(rule.get("resource_name") == "Dashboard" for rule in payload.get("rules", []))


def test_no_policy_models_does_not_generate_policy_json_files(domain_model, gui_model, tmpdir):
    output_dir = tmpdir.mkdir("output")

    WebAppGenerator(
        model=domain_model,
        gui_model=gui_model,
        output_dir=str(output_dir),
    ).generate()

    assert not os.path.exists(os.path.join(str(output_dir), "backend", "policies.json"))
    assert not os.path.exists(os.path.join(str(output_dir), "frontend", "public", "gui_policies.json"))

#agent_extnsion:
def test_agent_policy_extension_generates_separate_artifact(domain_model, gui_model, policy_model, tmpdir):
    output_dir = tmpdir.mkdir("output")
    faculty = Role(id="role_faculty", name="Faculty")
    library_agent = AIAgent(id="agent_library", name="LibraryAgent")
    borrow_action = Resource(id="borrow_action", name="borrow_action", resource_type=ResourceType.ACTION)

    agent_policy = Policy(
        id="agent_policy_1",
        name="AgentPolicy",
        priority=1,
        rules=[
            PolicyRule(
                id="agent_rule_1",
                name="LibraryAgent can borrow",
                effect=EffectType.ALLOW,
                subject=library_agent,
                resource=borrow_action,
                permission=Permission(permission_type=PermissionType.CREATE),
            )
        ],
    )
    extension = AgentPolicyExtension(
        id="agent_extension_1",
        name="LibraryAgentExtension",
        user_policy=Policy(
            id="user_policy_1",
            name="FacultyBorrowPolicy",
            priority=1,
            rules=[
                PolicyRule(
                    id="user_rule_1",
                    name="Faculty can borrow",
                    effect=EffectType.ALLOW,
                    subject=faculty,
                    resource=borrow_action,
                    permission=Permission(permission_type=PermissionType.CREATE),
                )
            ],
        ),
        agent_policy=agent_policy,
        delegation_rules=[
            DelegationRule(
                id="delegation_rule_1",
                name="Faculty delegates borrow",
                delegator=faculty,
                agent=library_agent,
                resource=borrow_action,
                permission=Permission(permission_type=PermissionType.CREATE),
                constraints=DelegationConstraint(delegation_approved=True),
            )
        ],
        agents=[library_agent],
    )

    WebAppGenerator(
        model=domain_model,
        gui_model=gui_model,
        output_dir=str(output_dir),
        policy_model=policy_model,
        agent_policy_extension=extension,
    ).generate()

    backend_extension_path = os.path.join(str(output_dir), "backend", "agent_policy_extension.json")
    frontend_extension_path = os.path.join(str(output_dir), "frontend", "public", "agent_policy_extension.json")
    assert os.path.isfile(backend_extension_path)
    assert os.path.isfile(frontend_extension_path)

    with open(backend_extension_path, encoding="utf-8") as fh:
        payload = json.load(fh)

    assert payload["extension_id"] == "agent_extension_1"
    assert any(agent.get("id") == "agent_library" for agent in payload["agents"])
    assert any(rule.get("agent") == "agent_library" for rule in payload["delegation_rules"])


def test_backend_only_generation_synthesizes_gui_policy_json(domain_model, tmpdir):
    output_dir = tmpdir.mkdir("output")
    item_screen = Screen(
        name="Item",
        description="Item screen",
        view_elements={Text(name="item_text", content="Items")},
        is_main_page=True,
    )
    gui_model = GUIModel(
        name="TestApp",
        package="com.test.app",
        versionCode="1",
        versionName="1.0",
        modules={Module(name="AppModule", screens={item_screen})},
        description="Backend-only fallback test",
    )

    def fake_backend_llm(_prompt: str) -> str:
        return json.dumps(
            {
                "policy_id": "policy_item_backend",
                "policy_name": "ItemBackendPolicy",
                "priority": 1,
                "roles": ["Admin"],
                "rules": [
                    {
                        "id": "rule_1",
                        "name": "Admin can view items",
                        "role": "Admin",
                        "effect": "ALLOW",
                        "permission": "VIEW",
                        "resource_kind": "entity_view",
                        "entity": "Item",
                    },
                    {
                        "id": "rule_2",
                        "name": "Admin can create items",
                        "role": "Admin",
                        "effect": "ALLOW",
                        "permission": "CREATE",
                        "resource_kind": "entity_action",
                        "entity": "Item",
                        "action": "create",
                    },
                ],
            }
        )

    result = WebAppGenerator.generate_from_policy_descriptions(
        model=domain_model,
        gui_model=gui_model,
        output_dir=str(output_dir),
        backend_policy_description="Admins can view and create items.",
        gui_policy_description="",
        backend_completion_fn=fake_backend_llm,
        completion_fn=fake_backend_llm,
    )

    gui_policies_path = os.path.join(str(output_dir), "frontend", "public", "gui_policies.json")
    assert result["backend_policy_generated"] is True
    assert result["gui_policy_generated"] is True
    assert os.path.isfile(gui_policies_path), "backend-only generation should synthesize gui_policies.json"

    with open(gui_policies_path, encoding="utf-8") as fh:
        payload = json.load(fh)

    assert any(rule.get("resource_name") == "Item" for rule in payload.get("rules", []))
