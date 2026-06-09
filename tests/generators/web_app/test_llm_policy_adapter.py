"""Tests for the LLM-assisted policy adapter."""

# pylint: disable=duplicate-code

from __future__ import annotations

import json
import pytest

from besser.BUML.metamodel.gui import GUIModel, Module, Screen, Text
from besser.BUML.metamodel.structural import Class, DomainModel, Property, StringType
from besser.generators.json.gui_policy_json_generator import GUIPolicyJSONGenerator
from besser.generators.json.policy_json_generator import PolicyJSONGenerator
from besser.generators.web_app.llm_policy_adapter import LLMPolicyAdapter, PolicySpecificationError


def _build_domain_model() -> DomainModel:
    title_prop = Property(name="title", type=StringType)
    title_prop.owner = None
    isbn_prop = Property(name="isbn", type=StringType)
    isbn_prop.owner = None
    book = Class(name="Book", attributes={title_prop, isbn_prop})

    email_prop = Property(name="email", type=StringType)
    email_prop.owner = None
    author = Class(name="Author", attributes={email_prop})

    return DomainModel(name="LibraryDomain", types={book, author}, associations=set())


def _build_gui_model() -> GUIModel:
    screen = Screen(
        name="Book",
        description="Book screen",
        view_elements={Text(name="book_text", content="Books")},
        is_main_page=True,
    )
    module = Module(name="LibraryModule", screens={screen})
    return GUIModel(
        name="LibraryGUI",
        package="com.example.library",
        versionCode="1",
        versionName="1.0",
        modules={module},
        description="LLM adapter tests",
    )


def test_backend_policy_from_nl_generates_runtime_compatible_resources(tmpdir):
    """The backend adapter should map NL policies to the expected runtime resource ids."""
    adapter = LLMPolicyAdapter()
    domain_model = _build_domain_model()

    def fake_llm(_prompt: str) -> str:
        return json.dumps(
            {
                "policy_id": "policy_library_backend",
                "policy_name": "LibraryBackendPolicy",
                "priority": 1,
                "roles": ["Librarian", "Student"],
                "rules": [
                    {
                        "id": "rule_1",
                        "name": "Librarian can create books",
                        "role": "Librarian",
                        "effect": "ALLOW",
                        "permission": "CREATE",
                        "resource_kind": "entity_action",
                        "entity": "Book",
                        "action": "create",
                    },
                    {
                        "id": "rule_2",
                        "name": "Student can view title only",
                        "role": "Student",
                        "effect": "ALLOW",
                        "permission": "VIEW",
                        "resource_kind": "field",
                        "entity": "Book",
                        "field": "title",
                    },
                ],
            }
        )

    policy = adapter.backend_policy_from_nl(
        "Librarians can create books. Students can view the book title.",
        domain_model,
        fake_llm,
        policy_name="LibraryBackendPolicy",
    )

    output_dir = str(tmpdir.mkdir("backend_json"))
    PolicyJSONGenerator(policy, output_dir=output_dir).generate()

    with open(f"{output_dir}/policies.json", encoding="utf-8") as fh:
        payload = json.load(fh)

    resources = {item["id"] for item in payload["resources"]}
    assert "book_create_action" in resources
    assert any(rule["resource"] == "book_create_action" for rule in payload["rules"])
    assert any(rule["resource"] == "title" for rule in payload["rules"])


def test_gui_policy_from_nl_generates_gui_policy_json(tmpdir):
    """The GUI adapter should resolve screens, fields, and synthesized buttons."""
    adapter = LLMPolicyAdapter()
    domain_model = _build_domain_model()
    gui_model = _build_gui_model()

    def fake_llm(_prompt: str) -> str:
        return json.dumps(
            {
                "policy_id": "policy_library_gui",
                "policy_name": "LibraryGuiPolicy",
                "priority": 1,
                "roles": ["Librarian", "Student"],
                "rules": [
                    {
                        "id": "gui_rule_1",
                        "name": "Librarian can view book screen",
                        "role": "Librarian",
                        "effect": "ALLOW",
                        "permission": "VIEW",
                        "resource_kind": "screen",
                        "screen": "Book",
                    },
                    {
                        "id": "gui_rule_2",
                        "name": "Student cannot see delete button",
                        "role": "Student",
                        "effect": "DENY",
                        "permission": "HIDE",
                        "resource_kind": "button",
                        "button_name": "bookDeleteButton",
                        "button_label": "Delete",
                    },
                    {
                        "id": "gui_rule_3",
                        "name": "Student cannot view author email",
                        "role": "Student",
                        "effect": "DENY",
                        "permission": "HIDE",
                        "resource_kind": "field",
                        "entity": "Author",
                        "field": "email",
                    },
                ],
            }
        )

    policy = adapter.gui_policy_from_nl(
        "Librarians can view the Book screen. Students cannot see the delete button or the author email.",
        gui_model,
        fake_llm,
        domain_model=domain_model,
        policy_name="LibraryGuiPolicy",
    )

    output_dir = str(tmpdir.mkdir("gui_json"))
    GUIPolicyJSONGenerator(policy, output_dir=output_dir).generate()

    with open(f"{output_dir}/gui_policies.json", encoding="utf-8") as fh:
        payload = json.load(fh)

    rule_map = {item["rule_id"]: item for item in payload["rules"]}
    assert rule_map["gui_rule_1"]["resource_name"] == "Book"
    assert rule_map["gui_rule_1"]["resource_type"] == "screen"
    assert rule_map["gui_rule_2"]["resource_name"] == "bookDeleteButton"
    assert rule_map["gui_rule_2"]["resource_type"] == "button"
    assert rule_map["gui_rule_3"]["resource_name"] == "Author_email"
    assert rule_map["gui_rule_3"]["resource_type"] == "field"


def test_validated_backend_policy_from_nl_raises_on_validation_errors():
    """The validated adapter path should stop before JSON generation on errors."""
    adapter = LLMPolicyAdapter()
    domain_model = _build_domain_model()

    def fake_llm(_prompt: str) -> str:
        return json.dumps(
            {
                "policy_id": "policy_invalid_backend",
                "policy_name": "InvalidBackendPolicy",
                "priority": 1,
                "roles": ["Librarian"],
                "rules": [
                    {
                        "id": "dup_rule",
                        "name": "First rule",
                        "role": "Librarian",
                        "effect": "ALLOW",
                        "permission": "VIEW",
                        "resource_kind": "entity_view",
                        "entity": "Book",
                    },
                    {
                        "id": "dup_rule",
                        "name": "Second rule",
                        "role": "Librarian",
                        "effect": "ALLOW",
                        "permission": "CREATE",
                        "resource_kind": "entity_action",
                        "entity": "Book",
                        "action": "create",
                    },
                ],
            }
        )

    with pytest.raises(PolicySpecificationError):
        adapter.validated_backend_policy_from_nl(
            "Librarians can view and create books.",
            domain_model,
            fake_llm,
            policy_name="InvalidBackendPolicy",
        )
