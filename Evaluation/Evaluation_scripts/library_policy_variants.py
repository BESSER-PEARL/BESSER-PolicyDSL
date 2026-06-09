from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from besser.BUML.metamodel.policy_aware.policy_aware import (
    EffectType,
    Permission,
    PermissionType,
    Policy,
    PolicyRule,
    Resource,
    ResourceType,
    Role,
)


@dataclass(frozen=True)
class PolicyVariantSpec:
    """Spec describing one policy-variant instance."""

    variant_id: str
    n_roles: int
    include_screen: bool
    include_buttons: bool
    include_fields: bool
    include_backend_attributes: bool
    deny_ratio: float

    @property
    def complexity_label(self) -> str:
        # Coarse-grained: only screens; Medium: +buttons; Fine: +fields
        if self.include_fields:
            return "fine"
        if self.include_buttons:
            return "medium"
        return "coarse"


def generate_variant_specs(
    *,
    n: int,
    seed: int = 1337,
    role_range: Tuple[int, int] = (3, 10),
) -> List[PolicyVariantSpec]:
    """Create N deterministic-but-diverse policy specs."""
    rng = random.Random(seed)
    specs: List[PolicyVariantSpec] = []

    # Ensure we cover coarse/medium/fine evenly.
    buckets = ["coarse", "medium", "fine"]
    for i in range(n):
        label = buckets[i % len(buckets)]
        include_screen = True
        include_buttons = label in {"medium", "fine"}
        include_fields = label == "fine"
        include_backend_attributes = label in {"medium", "fine"}

        n_roles = rng.randint(role_range[0], role_range[1])
        deny_ratio = rng.uniform(0.1, 0.6) if label != "coarse" else rng.uniform(0.1, 0.4)

        specs.append(
            PolicyVariantSpec(
                variant_id=f"v{i+1:03d}",
                n_roles=n_roles,
                include_screen=include_screen,
                include_buttons=include_buttons,
                include_fields=include_fields,
                include_backend_attributes=include_backend_attributes,
                deny_ratio=deny_ratio,
            )
        )

    return specs


# ---------------------------------------------------------------------
#  Base resources (library case study)
# ---------------------------------------------------------------------


@dataclass
class LibraryResources:
    entity_names: List[str]
    entity_slugs: List[str]
    backend_resources: Dict[str, Dict[str, Resource]]  # slug -> {list/create/edit/delete}
    backend_attribute_properties: Dict[str, Sequence[object]]  # slug -> [Property]
    gui_screen_resources: Dict[str, object]  # entity_name -> Class or Screen
    gui_button_resources: Dict[str, Dict[str, object]]  # slug -> {add/edit/delete} Button
    gui_field_resources: Dict[str, Sequence[object]]  # entity_name -> [Property]


def load_library_resources_for_scenario_1() -> LibraryResources:
    """Resources for backend-first strategy.

    Uses the same entities as the library case study; policy resources use
    backend ids that match the backend template conventions.
    """
    import os
    from evaluation_results.utils_import import load_module_from_path

    # NOTE: scripts_backedn_then_frontend is an example folder without __init__.py
    # so we load it by file path.
    structural_path = os.path.join(
        os.path.dirname(os.path.dirname(__file__)),
        "besser",
        "generators",
        "web_app",
        "scripts_backedn_then_frontend",
        "structural_model.py",
    )
    structural = load_module_from_path("library_s1_structural_model", structural_path)

    Author = structural.Author
    Book = structural.Book
    Library = structural.Library
    Author_email = structural.Author_email
    Author_name = structural.Author_name
    Book_pages = structural.Book_pages
    Book_release = structural.Book_release
    Book_title = structural.Book_title
    Library_address = structural.Library_address
    Library_name = structural.Library_name

    entity_names = ["Book", "Author", "Library"]
    entity_slugs = ["book", "author", "library"]

    backend_resources: Dict[str, Dict[str, Resource]] = {}
    for name, slug in zip(entity_names, entity_slugs):
        backend_resources[slug] = {
            "list": Resource(id=f"{slug}_list_view", name=f"{name}ListPage", resource_type=ResourceType.VIEW),
            "create": Resource(id=f"{slug}_create_action", name=f"{name}Create", resource_type=ResourceType.ACTION),
            "edit": Resource(id=f"{slug}_edit_action", name=f"{name}Edit", resource_type=ResourceType.ACTION),
            "delete": Resource(id=f"{slug}_delete_action", name=f"{name}Delete", resource_type=ResourceType.ACTION),
        }

    backend_attribute_properties = {
        "book": [Book_title, Book_pages, Book_release],
        "author": [Author_name, Author_email],
        "library": [Library_name, Library_address],
    }

    # For GUI-side propagation checks (navigation/table policies), we keep GUI resources too.
    gui_screen_resources = {"Book": Book, "Author": Author, "Library": Library}

    # Typed GUI button resources for policy-propagation in frontend code.
    from besser.BUML.metamodel.gui import Button, ButtonActionType, ButtonType

    def _btn(entity: str, action: str) -> Button:
        action_lower = action.lower()
        return Button(
            name=f"{entity}{action}Button",
            description=f"{action} {entity}",
            label=action,
            buttonType=ButtonType.CustomizableButton,
            actionType=ButtonActionType.Navigate,
            confirmation_message="",
        )

    gui_button_resources = {
        "book": {"add": _btn("Book", "Add"), "edit": _btn("Book", "Edit"), "delete": _btn("Book", "Delete")},
        "author": {"add": _btn("Author", "Add"), "edit": _btn("Author", "Edit"), "delete": _btn("Author", "Delete")},
        "library": {"add": _btn("Library", "Add"), "edit": _btn("Library", "Edit"), "delete": _btn("Library", "Delete")},
    }

    gui_field_resources = {
        "Book": [Book_title, Book_pages, Book_release],
        "Author": [Author_name, Author_email],
        "Library": [Library_name, Library_address],
    }

    return LibraryResources(
        entity_names=entity_names,
        entity_slugs=entity_slugs,
        backend_resources=backend_resources,
        backend_attribute_properties=backend_attribute_properties,
        gui_screen_resources=gui_screen_resources,
        gui_button_resources=gui_button_resources,
        gui_field_resources=gui_field_resources,
    )


def load_library_resources_for_scenario_2() -> LibraryResources:
    """Resources for frontend-only strategy."""
    from besser.generators.web_app.structural_model import (
        Author,
        Book,
        Library,
        Author_email,
        Author_name,
        Book_pages,
        Book_release,
        Book_title,
        Library_address,
        Library_name,
    )

    entity_names = ["Book", "Author", "Library"]
    entity_slugs = ["book", "author", "library"]

    # Scenario 2 doesn't use backend Resource objects; keep empty structures.
    backend_resources = {slug: {} for slug in entity_slugs}
    backend_attribute_properties = {}

    gui_screen_resources = {"Book": Book, "Author": Author, "Library": Library}

    from besser.BUML.metamodel.gui import Button, ButtonActionType, ButtonType

    def _btn(entity: str, action: str) -> Button:
        action_lower = action.lower()
        return Button(
            name=f"{entity}{action}Button",
            description=f"{action} {entity}",
            label=action,
            buttonType=ButtonType.CustomizableButton,
            actionType=ButtonActionType.Navigate,
            confirmation_message="",
        )

    gui_button_resources = {
        "book": {"add": _btn("Book", "Add"), "edit": _btn("Book", "Edit"), "delete": _btn("Book", "Delete")},
        "author": {"add": _btn("Author", "Add"), "edit": _btn("Author", "Edit"), "delete": _btn("Author", "Delete")},
        "library": {"add": _btn("Library", "Add"), "edit": _btn("Library", "Edit"), "delete": _btn("Library", "Delete")},
    }

    gui_field_resources = {
        "Book": [Book_title, Book_pages, Book_release],
        "Author": [Author_name, Author_email],
        "Library": [Library_name, Library_address],
    }

    return LibraryResources(
        entity_names=entity_names,
        entity_slugs=entity_slugs,
        backend_resources=backend_resources,
        backend_attribute_properties=backend_attribute_properties,
        gui_screen_resources=gui_screen_resources,
        gui_button_resources=gui_button_resources,
        gui_field_resources=gui_field_resources,
    )


# ---------------------------------------------------------------------
#  Policy builders
# ---------------------------------------------------------------------


def _make_roles(n_roles: int) -> List[Role]:
    base = ["Librarian", "Faculty", "Student", "Admin", "Guest", "Manager", "Auditor", "Editor", "Viewer", "Analyst"]
    names = base[: max(3, min(n_roles, len(base)))]
    roles = [Role(id=f"role_{name.lower()}", name=name) for name in names]
    return roles


def _choose_effect(allow_bias: float, rng: random.Random) -> EffectType:
    return EffectType.ALLOW if rng.random() < allow_bias else EffectType.DENY


def _choose_subset_in_original_order(items: Sequence[object], rng: random.Random) -> List[object]:
    """Choose a non-empty subset of items, keeping original order.

    We bias towards smaller subsets to get more variety (e.g., sometimes only
    `title` instead of all fields).
    """
    if not items:
        return []
    if len(items) == 1:
        return [items[0]]

    # Weighted choice of subset size (favor small but allow full set).
    sizes = list(range(1, len(items) + 1))
    weights = [0.45, 0.35] + [0.2 / max(1, len(items) - 2)] * max(0, len(items) - 2)
    # Normalize in case of rounding quirks
    total = sum(weights)
    weights = [w / total for w in weights]
    k = rng.choices(sizes, weights=weights, k=1)[0]

    chosen = set(rng.sample(list(range(len(items))), k=k))
    return [items[i] for i in range(len(items)) if i in chosen]


def build_backend_policy_variant(
    spec: PolicyVariantSpec,
    resources: LibraryResources,
    *,
    seed: int,
) -> Policy:
    """Build a backend policy model (Strategy 1 input)."""
    rng = random.Random(seed)
    roles = _make_roles(spec.n_roles)

    perm_view = Permission(permission_type=PermissionType.VIEW)
    perm_create = Permission(permission_type=PermissionType.CREATE)
    perm_edit = Permission(permission_type=PermissionType.EDIT)
    perm_delete = Permission(permission_type=PermissionType.DELETE)

    rules: List[PolicyRule] = []

    # Ensure every role has at least view rules for screens.
    for role in roles:
        for slug, res in resources.backend_resources.items():
            # View rule for navigation/table use in frontend.
            allow_bias = 1.0 - spec.deny_ratio
            eff = _choose_effect(allow_bias=allow_bias, rng=rng)
            rules.append(
                PolicyRule(
                    id=f"{spec.variant_id}_{role.id}_{slug}_view",
                    name=f"{role.name}View{slug.capitalize()}",
                    effect=eff,
                    subject=role,
                    resource=res["list"],
                    permission=perm_view,
                )
            )

            # CRUD for backend enforcement
            for op_key, perm in [("create", perm_create), ("edit", perm_edit), ("delete", perm_delete)]:
                eff2 = _choose_effect(allow_bias=allow_bias, rng=rng)
                rules.append(
                    PolicyRule(
                        id=f"{spec.variant_id}_{role.id}_{slug}_{op_key}",
                        name=f"{role.name}{op_key.capitalize()}{slug.capitalize()}",
                        effect=eff2,
                        subject=role,
                        resource=res[op_key],
                        permission=perm,
                    )
                )

    # Attribute-level view (optional): keep it simple and only ALLOW lists
    if spec.include_backend_attributes:
        # Choose a per-variant subset per entity so variants differ.
        attrs_subset_by_slug: Dict[str, List[object]] = {}
        for slug, props in resources.backend_attribute_properties.items():
            # Use a stable variant-specific RNG stream per entity
            entity_rng = random.Random((seed * 1_000_003) ^ hash((spec.variant_id, slug)))
            attrs_subset_by_slug[slug] = _choose_subset_in_original_order(list(props), entity_rng)

        for role in roles:
            for slug, props in resources.backend_attribute_properties.items():
                rules.append(
                    PolicyRule(
                        id=f"{spec.variant_id}_{role.id}_{slug}_attrs",
                        name=f"{role.name}View{slug.capitalize()}Attributes",
                        effect=EffectType.ALLOW,
                        subject=role,
                        resource=list(attrs_subset_by_slug.get(slug) or list(props)),
                        permission=perm_view,
                    )
                )

    policy = Policy(
        id=f"policy_backend_{spec.variant_id}",
        name=f"LibraryBackendPolicy_{spec.variant_id}",
        priority=1,
    )
    policy.rules = rules
    return policy


def build_gui_policy_variant(
    spec: PolicyVariantSpec,
    resources: LibraryResources,
    *,
    seed: int,
) -> Policy:
    """Build a GUI policy model (Strategy 2 input)."""
    rng = random.Random(seed)
    roles = _make_roles(spec.n_roles)

    perm_view = Permission(permission_type=PermissionType.VIEW)
    perm_hide = Permission(permission_type=PermissionType.HIDE)
    perm_enable = Permission(permission_type=PermissionType.ENABLE)
    perm_disable = Permission(permission_type=PermissionType.DISABLE)
    perm_mask = Permission(permission_type=PermissionType.MASK)

    rules: List[PolicyRule] = []
    allow_bias = 1.0 - spec.deny_ratio

    # Screen-level policies
    if spec.include_screen:
        for role in roles:
            for entity_name, screen_res in resources.gui_screen_resources.items():
                eff = _choose_effect(allow_bias=allow_bias, rng=rng)
                perm = perm_view if eff == EffectType.ALLOW else perm_hide
                rules.append(
                    PolicyRule(
                        id=f"{spec.variant_id}_{role.id}_{entity_name}_screen",
                        name=f"{role.name}{'View' if perm == perm_view else 'Hide'}{entity_name}Screen",
                        effect=eff,
                        subject=role,
                        resource=screen_res,
                        permission=perm,
                    )
                )

    # Button-level policies
    if spec.include_buttons:
        for role in roles:
            for slug, btns in resources.gui_button_resources.items():
                for action, btn in btns.items():
                    eff = _choose_effect(allow_bias=allow_bias, rng=rng)
                    if eff == EffectType.ALLOW:
                        perm = perm_enable
                    else:
                        # Mix between DISABLE and HIDE
                        perm = perm_disable if rng.random() < 0.6 else perm_hide
                    rules.append(
                        PolicyRule(
                            id=f"{spec.variant_id}_{role.id}_{slug}_{action}_btn",
                            name=f"{role.name}{action.capitalize()}{slug.capitalize()}Button",
                            effect=eff,
                            subject=role,
                            resource=btn,
                            permission=perm,
                        )
                    )

    # Field-level policies
    if spec.include_fields:
        # Choose per-variant subset per entity to create distinct variants.
        field_subset_by_entity: Dict[str, List[object]] = {}
        for entity_name, props in resources.gui_field_resources.items():
            entity_rng = random.Random((seed * 1_000_003) ^ hash((spec.variant_id, entity_name)))
            field_subset_by_entity[entity_name] = _choose_subset_in_original_order(list(props), entity_rng)

        for role in roles:
            for entity_name, props in resources.gui_field_resources.items():
                chosen_props = field_subset_by_entity.get(entity_name) or list(props)
                for idx, prop in enumerate(chosen_props):
                    # Use deterministic mix: some view, some mask/hide
                    r = rng.random()
                    if r < allow_bias * 0.6:
                        eff = EffectType.ALLOW
                        perm = perm_view
                    elif r < allow_bias:
                        eff = EffectType.ALLOW
                        perm = perm_mask
                    else:
                        eff = EffectType.DENY
                        perm = perm_hide

                    rules.append(
                        PolicyRule(
                            id=f"{spec.variant_id}_{role.id}_{entity_name}_{getattr(prop, 'name', 'field')}",
                            name=f"{role.name}{perm.permission_type.value.capitalize()}{entity_name}{getattr(prop, 'name', 'Field').capitalize()}",
                            effect=eff,
                            subject=role,
                            resource=prop,
                            permission=perm,
                        )
                    )

    policy = Policy(
        id=f"policy_gui_{spec.variant_id}",
        name=f"LibraryGUIPolicy_{spec.variant_id}",
        priority=1,
    )
    policy.rules = rules
    return policy
