import json

from besser.BUML.metamodel.policy_aware import EffectType, Permission, PermissionType, Policy, PolicyRule, Resource, ResourceType, Role
from besser.BUML.metamodel.policy_aware.agent_aware import AIAgent, AgentPolicyExtension, DelegationConstraint, DelegationRule
from besser.generators.web_app.agent_aware_policy_extension import evaluate_agent_authorization_document, validate_agent_policy_extension


def _resource(name: str) -> Resource:
    return Resource(id=name.lower(), name=name, resource_type=ResourceType.ACTION)


def _user_rule(rule_id: str, subject: Role, resource: Resource, permission: PermissionType, effect: EffectType) -> PolicyRule:
    return PolicyRule(
        id=rule_id,
        name=rule_id,
        effect=effect,
        subject=subject,
        resource=resource,
        permission=Permission(permission_type=permission),
    )


def _build_extension() -> AgentPolicyExtension:
    faculty = Role(id="role_faculty", name="Faculty")
    library_agent = AIAgent(id="agent_library", name="LibraryAgent")
    borrow_action = _resource("borrow_action")

    user_policy = Policy(
        id="user_policy",
        name="FacultyBorrowPolicy",
        priority=1,
        rules=[
            _user_rule("user_allow_borrow", faculty, borrow_action, PermissionType.CREATE, EffectType.ALLOW),
        ],
    )
    agent_policy = Policy(
        id="agent_policy",
        name="AgentExecutionPolicy",
        priority=1,
        rules=[
            PolicyRule(
                id="agent_allow_borrow",
                name="AgentAllowBorrow",
                effect=EffectType.ALLOW,
                subject=library_agent,
                resource=borrow_action,
                permission=Permission(permission_type=PermissionType.CREATE),
            ),
        ],
    )
    delegation_rule = DelegationRule(
        id="delegation_borrow",
        name="FacultyDelegatesBorrow",
        delegator=faculty,
        agent=library_agent,
        resource=borrow_action,
        permission=Permission(permission_type=PermissionType.CREATE),
        constraints=DelegationConstraint(delegation_approved=True, allow_autonomous_mode=True),
    )
    return AgentPolicyExtension(
        id="agent_extension",
        name="LibraryAgentExtension",
        user_policy=user_policy,
        agent_policy=agent_policy,
        delegation_rules=[delegation_rule],
        agents=[library_agent],
    )


def test_validate_agent_policy_extension_accepts_aligned_delegation():
    extension = _build_extension()

    issues = validate_agent_policy_extension(extension)

    assert issues == []


def test_validate_agent_policy_extension_detects_privilege_escalation():
    extension = _build_extension()
    extension.agent_policy.add_rule(
        PolicyRule(
            id="agent_edit_metadata",
            name="AgentEditMetadata",
            effect=EffectType.ALLOW,
            subject=extension.agents[0],
            resource=_resource("edit_book_metadata"),
            permission=Permission(permission_type=PermissionType.EDIT),
        )
    )

    issues = validate_agent_policy_extension(extension)

    assert any(issue["code"] == "AGENT-DEL-001" for issue in issues)


def test_evaluate_agent_authorization_document_requires_all_three_layers():
    extension = _build_extension()
    document = {
        "user_policy": {
            "rules": [
                {
                    "subject": "role_faculty",
                    "resource": "borrow_action",
                    "permission": "CREATE",
                    "effect": "ALLOW",
                }
            ]
        },
        "agent_policy": {
            "rules": [
                {
                    "subject": "agent_library",
                    "resource": "borrow_action",
                    "permission": "CREATE",
                    "effect": "ALLOW",
                }
            ]
        },
        "delegation_rules": [
            {
                "id": "delegation_borrow",
                "delegator": "role_faculty",
                "agent": "agent_library",
                "resource": "borrow_action",
                "permission": "CREATE",
                "constraints": {
                    "delegation_approved": True,
                    "allow_autonomous_mode": True,
                    "requires_human_confirmation": False,
                },
            }
        ],
    }

    allowed = evaluate_agent_authorization_document(
        document,
        user_subject="role_faculty",
        agent_id="agent_library",
        resource="borrow_action",
        permission="CREATE",
        delegation_approved=True,
        autonomous_mode=False,
    )
    denied = evaluate_agent_authorization_document(
        document,
        user_subject="role_faculty",
        agent_id="agent_library",
        resource="borrow_action",
        permission="CREATE",
        delegation_approved=False,
        autonomous_mode=False,
    )

    assert allowed.allowed is True
    assert allowed.reason == "allowed"
    assert denied.allowed is False
    assert denied.reason == "delegation_constraints_failed"