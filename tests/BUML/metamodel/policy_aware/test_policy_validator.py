from besser.BUML.metamodel.structural import Class, Property
from besser.BUML.metamodel.gui import Button, ButtonActionType, ButtonType, Screen
from besser.BUML.metamodel.policy_aware.policy_aware import (
    EffectType,
    Permission,
    PermissionType,
    Policy,
    PolicyRule,
    Role,
)
from besser.generators.web_app.policy_validator import validate_policy


# ═══════════════ helpers ═══════════════

def _make_role(name: str) -> Role:
    """Create a Role with a stable test id."""
    return Role(id=f"role_{name.lower()}", name=name)


def _make_screen(name: str) -> Screen:
    """Create a minimal Screen resource."""
    return Screen(name=name, description="", x_dpi="", y_dpi="",
                  screen_size="Small", view_elements={})


def _make_class(name: str) -> Class:
    """Create a minimal structural Class resource."""
    return Class(name=name, attributes=[])


def _make_button(name: str) -> Button:
    """Create a minimal Button resource."""
    return Button(name=name, label=name, description="",
                  buttonType=ButtonType.RaisedButton,
                  actionType=ButtonActionType.Navigate)


def _make_rule(
    rid: str,
    name: str,
    effect: EffectType,
    subject: Role,
    resource,
    perm_type: PermissionType,
) -> PolicyRule:
    """Create a PolicyRule with a Permission wrapper."""
    # pylint: disable=too-many-arguments
    return PolicyRule(
        id=rid, name=name, effect=effect,
        subject=subject, resource=resource,
        permission=Permission(permission_type=perm_type),
    )


def _make_policy(name: str, rules: list) -> Policy:
    """Create a Policy with the provided rules list."""
    p = Policy(id=f"pol_{name.lower()}", name=name, priority=1)
    p.rules = rules
    return p


def _issues_by_code(issues: list, code: str) -> list:
    """Filter validator issues by code."""
    return [i for i in issues if i["code"] == code]


# ═══════════════ DUP-001: duplicate rule IDs ═══════════════

def test_duplicate_rule_ids():
    """Duplicate IDs yield a single DUP-001 error."""
    role = _make_role("Admin")
    screen = _make_screen("Dashboard")
    rule1 = _make_rule("r1", "RuleA", EffectType.ALLOW, role, screen, PermissionType.VIEW)
    rule2 = _make_rule("r1", "RuleB", EffectType.ALLOW, role, screen, PermissionType.EDIT)
    policy = _make_policy("DupTest", [rule1, rule2])

    issues = validate_policy(policy)
    dups = _issues_by_code(issues, "DUP-001")
    assert len(dups) == 1
    assert dups[0]["level"] == "ERROR"
    assert "r1" in dups[0]["message"]


def test_no_duplicate_rule_ids():
    """Unique IDs yield no DUP-001 issues."""
    role = _make_role("Admin")
    screen = _make_screen("Dashboard")
    rule1 = _make_rule("r1", "RuleA", EffectType.ALLOW, role, screen, PermissionType.VIEW)
    rule2 = _make_rule("r2", "RuleB", EffectType.ALLOW, role, screen, PermissionType.EDIT)
    policy = _make_policy("NoDupTest", [rule1, rule2])

    issues = validate_policy(policy)
    dups = _issues_by_code(issues, "DUP-001")
    assert len(dups) == 0


# ═══════════════ CONFLICT-001: ALLOW vs DENY on same subject/resource/permission ═══════════════

def test_conflicting_allow_deny_same_permission():
    """ALLOW and DENY on the same permission yields CONFLICT-001."""
    role = _make_role("Editor")
    screen = _make_screen("Articles")
    rule_allow = _make_rule("r1", "AllowView", EffectType.ALLOW, role, screen, PermissionType.VIEW)
    rule_deny = _make_rule("r2", "DenyView", EffectType.DENY, role, screen, PermissionType.VIEW)
    policy = _make_policy("ConflictTest", [rule_allow, rule_deny])

    issues = validate_policy(policy)
    conflicts = _issues_by_code(issues, "CONFLICT-001")
    assert len(conflicts) == 1
    assert conflicts[0]["level"] == "ERROR"
    assert "Editor" in conflicts[0]["message"]
    assert "Articles" in conflicts[0]["message"]


def test_no_conflict_different_permissions():
    """Different permissions should not trigger CONFLICT-001."""
    role = _make_role("Editor")
    screen = _make_screen("Articles")
    rule_view = _make_rule("r1", "AllowView", EffectType.ALLOW, role, screen, PermissionType.VIEW)
    rule_hide = _make_rule("r2", "DenyEdit", EffectType.DENY, role, screen, PermissionType.EDIT)
    policy = _make_policy("NoConflict", [rule_view, rule_hide])

    issues = validate_policy(policy)
    conflicts = _issues_by_code(issues, "CONFLICT-001")
    assert len(conflicts) == 0


def test_no_conflict_different_subjects():
    """Conflicts are scoped per subject."""
    admin = _make_role("Admin")
    guest = _make_role("Guest")
    screen = _make_screen("Settings")
    rule_allow = _make_rule("r1", "AdminView", EffectType.ALLOW, admin, screen, PermissionType.VIEW)
    rule_deny = _make_rule("r2", "GuestDeny", EffectType.DENY, guest, screen, PermissionType.VIEW)
    policy = _make_policy("DiffSubjects", [rule_allow, rule_deny])

    issues = validate_policy(policy)
    conflicts = _issues_by_code(issues, "CONFLICT-001")
    assert len(conflicts) == 0


# ═══════════════ CONFLICT-002: contradictory permission pairs ═══════════════

def test_contradictory_view_and_hide():
    """VIEW+HIDE for the same subject/resource yields CONFLICT-002."""
    role = _make_role("User")
    screen = _make_screen("Profile")
    rule_view = _make_rule("r1", "ViewProfile", EffectType.ALLOW, role, screen, PermissionType.VIEW)
    rule_hide = _make_rule("r2", "HideProfile", EffectType.ALLOW, role, screen, PermissionType.HIDE)
    policy = _make_policy("ViewHideTest", [rule_view, rule_hide])

    issues = validate_policy(policy)
    contras = _issues_by_code(issues, "CONFLICT-002")
    assert len(contras) >= 1
    assert contras[0]["level"] == "WARNING"
    assert "VIEW" in contras[0]["message"]
    assert "HIDE" in contras[0]["message"]


def test_contradictory_enable_and_disable():
    """ENABLE+DISABLE for the same subject/resource yields CONFLICT-002."""
    role = _make_role("User")
    screen = _make_screen("Dashboard")
    rule_enable = _make_rule("r1", "Enable", EffectType.ALLOW, role, screen, PermissionType.ENABLE)
    rule_disable = _make_rule("r2", "Disable", EffectType.ALLOW, role, screen, PermissionType.DISABLE)
    policy = _make_policy("EnableDisableTest", [rule_enable, rule_disable])

    issues = validate_policy(policy)
    contras = _issues_by_code(issues, "CONFLICT-002")
    assert len(contras) >= 1
    assert "ENABLE" in contras[0]["message"]
    assert "DISABLE" in contras[0]["message"]


def test_contradictory_enable_and_hide():
    """ENABLE+HIDE for the same subject/resource yields CONFLICT-002."""
    role = _make_role("User")
    screen = _make_screen("Nav")
    rule_enable = _make_rule("r1", "EnableNav", EffectType.ALLOW, role, screen, PermissionType.ENABLE)
    rule_hide = _make_rule("r2", "HideNav", EffectType.ALLOW, role, screen, PermissionType.HIDE)
    policy = _make_policy("EnableHideTest", [rule_enable, rule_hide])

    issues = validate_policy(policy)
    contras = _issues_by_code(issues, "CONFLICT-002")
    assert len(contras) >= 1


# ═══════════════ LOGIC-001: write permission on hidden screen ═══════════════

def test_edit_on_hidden_screen():
    """Write permission on a hidden screen yields LOGIC-001."""
    role = _make_role("Student")
    screen = _make_class("Book")
    rule_hide = _make_rule("r1", "HideBook", EffectType.DENY, role, screen, PermissionType.HIDE)
    rule_edit = _make_rule("r2", "EditBook", EffectType.ALLOW, role, screen, PermissionType.EDIT)
    policy = _make_policy("WriteHiddenTest", [rule_hide, rule_edit])

    issues = validate_policy(policy)
    logic1 = _issues_by_code(issues, "LOGIC-001")
    assert len(logic1) == 1
    assert logic1[0]["level"] == "ERROR"
    assert "HIDDEN" in logic1[0]["message"]
    assert "Student" in logic1[0]["message"]


def test_create_on_hidden_screen():
    """CREATE on a hidden screen yields LOGIC-001."""
    role = _make_role("Guest")
    screen = _make_class("Order")
    rule_hide = _make_rule("r1", "HideOrder", EffectType.DENY, role, screen, PermissionType.HIDE)
    rule_create = _make_rule("r2", "CreateOrder", EffectType.ALLOW, role, screen, PermissionType.CREATE)
    policy = _make_policy("CreateHiddenTest", [rule_hide, rule_create])

    issues = validate_policy(policy)
    logic1 = _issues_by_code(issues, "LOGIC-001")
    assert len(logic1) == 1
    assert logic1[0]["level"] == "ERROR"


def test_delete_on_hidden_screen():
    """DELETE on a hidden screen yields LOGIC-001."""
    role = _make_role("Guest")
    screen = _make_class("Item")
    rule_hide = _make_rule("r1", "HideItem", EffectType.DENY, role, screen, PermissionType.HIDE)
    rule_delete = _make_rule("r2", "DeleteItem", EffectType.ALLOW, role, screen, PermissionType.DELETE)
    policy = _make_policy("DeleteHiddenTest", [rule_hide, rule_delete])

    issues = validate_policy(policy)
    logic1 = _issues_by_code(issues, "LOGIC-001")
    assert len(logic1) == 1
    assert logic1[0]["level"] == "ERROR"


# ═══════════════ LOGIC-002: write without any screen VIEW rule ═══════════════

def test_write_without_view_rule():
    """EDIT/ALLOW on a resource but no screen VIEW rule at all for that entity."""
    role = _make_role("Writer")
    book_class = _make_class("Book")
    book_title = Property(name="title", type="str")
    book_title.owner = book_class
    rule_edit = _make_rule("r1", "EditTitle", EffectType.ALLOW, role, book_title, PermissionType.EDIT)
    policy = _make_policy("WriteNoView", [rule_edit])

    issues = validate_policy(policy)
    logic2 = _issues_by_code(issues, "LOGIC-002")
    assert len(logic2) == 1
    assert logic2[0]["level"] == "WARNING"
    assert "Writer" in logic2[0]["message"]


def test_write_with_view_rule_no_warning():
    """EDIT/ALLOW on a field with a screen VIEW/ALLOW for the entity → no warning."""
    role = _make_role("Editor")
    book_class = _make_class("Book")
    book_title = Property(name="title", type="str")
    book_title.owner = book_class
    rule_view = _make_rule("r1", "ViewBook", EffectType.ALLOW, role, book_class, PermissionType.VIEW)
    rule_edit = _make_rule("r2", "EditTitle", EffectType.ALLOW, role, book_title, PermissionType.EDIT)
    policy = _make_policy("WriteWithView", [rule_view, rule_edit])

    issues = validate_policy(policy)
    logic1 = _issues_by_code(issues, "LOGIC-001")
    logic2 = _issues_by_code(issues, "LOGIC-002")
    assert len(logic1) == 0
    assert len(logic2) == 0


# ═══════════════ LOGIC-003: button enabled on hidden screen ═══════════════

def test_button_on_hidden_screen():
    """Enabled button on a hidden screen yields LOGIC-003."""
    role = _make_role("Guest")
    order_class = _make_class("Order")
    order_button = _make_button("orderEditButton")
    rule_hide = _make_rule("r1", "HideOrder", EffectType.DENY, role, order_class, PermissionType.HIDE)
    rule_btn = _make_rule("r2", "EnableBtn", EffectType.ALLOW, role, order_button, PermissionType.ENABLE)
    policy = _make_policy("BtnHiddenTest", [rule_hide, rule_btn])

    issues = validate_policy(policy)
    logic3 = _issues_by_code(issues, "LOGIC-003")
    assert len(logic3) == 1
    assert logic3[0]["level"] == "WARNING"
    assert "orderEditButton" in logic3[0]["message"]


def test_button_on_visible_screen_no_warning():
    """Enabled button on a visible screen yields no LOGIC-003."""
    role = _make_role("Admin")
    order_class = _make_class("Order")
    order_button = _make_button("orderEditButton")
    rule_view = _make_rule("r1", "ViewOrder", EffectType.ALLOW, role, order_class, PermissionType.VIEW)
    rule_btn = _make_rule("r2", "EnableBtn", EffectType.ALLOW, role, order_button, PermissionType.ENABLE)
    policy = _make_policy("BtnVisibleTest", [rule_view, rule_btn])

    issues = validate_policy(policy)
    logic3 = _issues_by_code(issues, "LOGIC-003")
    assert len(logic3) == 0


# ═══════════════ LOGIC-004: field visible on hidden screen ═══════════════

def test_field_on_hidden_screen():
    """Visible field on a hidden screen yields LOGIC-004."""
    role = _make_role("Student")
    book_class = _make_class("Book")
    book_title = Property(name="title", type="str")
    book_title.owner = book_class
    rule_hide = _make_rule("r1", "HideBook", EffectType.DENY, role, book_class, PermissionType.HIDE)
    rule_field = _make_rule("r2", "ViewTitle", EffectType.ALLOW, role, book_title, PermissionType.VIEW)
    policy = _make_policy("FieldHiddenTest", [rule_hide, rule_field])

    issues = validate_policy(policy)
    logic4 = _issues_by_code(issues, "LOGIC-004")
    assert len(logic4) == 1
    assert logic4[0]["level"] == "WARNING"
    assert "Student" in logic4[0]["message"]


def test_field_on_visible_screen_no_warning():
    """Visible field on a visible screen yields no LOGIC-004."""
    role = _make_role("Admin")
    book_class = _make_class("Book")
    book_title = Property(name="title", type="str")
    book_title.owner = book_class
    rule_view = _make_rule("r1", "ViewBook", EffectType.ALLOW, role, book_class, PermissionType.VIEW)
    rule_field = _make_rule("r2", "ViewTitle", EffectType.ALLOW, role, book_title, PermissionType.VIEW)
    policy = _make_policy("FieldVisibleTest", [rule_view, rule_field])

    issues = validate_policy(policy)
    logic4 = _issues_by_code(issues, "LOGIC-004")
    assert len(logic4) == 0


# ═══════════════ SHADOW-001: DENY shadows ALLOW ═══════════════

def test_deny_shadows_allow():
    """DENY over ALLOW yields SHADOW-001 warning."""
    role = _make_role("Viewer")
    screen = _make_screen("Reports")
    rule_allow = _make_rule("r1", "AllowView", EffectType.ALLOW, role, screen, PermissionType.VIEW)
    rule_deny = _make_rule("r2", "DenyView", EffectType.DENY, role, screen, PermissionType.VIEW)
    policy = _make_policy("ShadowTest", [rule_allow, rule_deny])

    issues = validate_policy(policy)
    shadows = _issues_by_code(issues, "SHADOW-001")
    assert len(shadows) == 1
    assert shadows[0]["level"] == "WARNING"
    assert "AllowView" in shadows[0]["message"]
    assert "DenyView" in shadows[0]["message"]


def test_no_shadow_when_only_allow():
    """Only ALLOW yields no SHADOW-001 issues."""
    role = _make_role("Viewer")
    screen = _make_screen("Reports")
    rule_allow = _make_rule("r1", "AllowView", EffectType.ALLOW, role, screen, PermissionType.VIEW)
    policy = _make_policy("NoShadowTest", [rule_allow])

    issues = validate_policy(policy)
    shadows = _issues_by_code(issues, "SHADOW-001")
    assert len(shadows) == 0


# ═══════════════ EMPTY-001: empty policy ═══════════════

def test_empty_policy():
    """A policy with no rules yields EMPTY-001 warning."""
    policy = _make_policy("EmptyPolicy", [])

    issues = validate_policy(policy)
    empty = _issues_by_code(issues, "EMPTY-001")
    assert len(empty) == 1
    assert empty[0]["level"] == "WARNING"
    assert "no rules" in empty[0]["message"].lower()


# ═══════════════ Clean policy — no issues at all ═══════════════

def test_clean_policy_no_issues():
    """A well-formed policy with no conflicts should produce zero issues."""
    admin = _make_role("Admin")
    guest = _make_role("Guest")
    book_class = _make_class("Book")
    book_title = Property(name="title", type="str")
    book_title.owner = book_class

    rules = [
        _make_rule("r1", "AdminViewBook", EffectType.ALLOW, admin, book_class, PermissionType.VIEW),
        _make_rule("r2", "AdminEditBook", EffectType.ALLOW, admin, book_class, PermissionType.EDIT),
        _make_rule("r3", "AdminViewTitle", EffectType.ALLOW, admin, book_title, PermissionType.VIEW),
        _make_rule("r4", "GuestViewBook", EffectType.ALLOW, guest, book_class, PermissionType.VIEW),
        _make_rule("r5", "GuestViewTitle", EffectType.ALLOW, guest, book_title, PermissionType.VIEW),
    ]
    policy = _make_policy("CleanPolicy", rules)

    issues = validate_policy(policy)
    assert len(issues) == 0


# ═══════════════ Multiple violations at once ═══════════════

def test_multiple_violations():
    """Policy with several issues triggers all the corresponding codes."""
    role = _make_role("Bad")
    screen = _make_class("Order")
    field = Property(name="amount", type="float")
    field.owner = screen

    rules = [
        # Duplicate IDs
        _make_rule("dup", "RuleA", EffectType.ALLOW, role, screen, PermissionType.VIEW),
        _make_rule("dup", "RuleB", EffectType.DENY, role, screen, PermissionType.VIEW),
        # Field on a screen that has contradictory VIEW+HIDE (screen is hidden via DENY/HIDE)
        _make_rule("r3", "HideOrder", EffectType.DENY, role, screen, PermissionType.HIDE),
        _make_rule("r4", "ViewField", EffectType.ALLOW, role, field, PermissionType.VIEW),
    ]
    policy = _make_policy("MultiError", rules)

    issues = validate_policy(policy)
    codes = {i["code"] for i in issues}
    assert "DUP-001" in codes
    assert "CONFLICT-001" in codes
    assert "LOGIC-004" in codes
