from __future__ import annotations

from pathlib import Path
import sys
from typing import Any, Dict


REPO_ROOT = Path(__file__).resolve().parents[1]
WORKSPACE_ROOT = REPO_ROOT.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


from besser.BUML.metamodel.gui import GUIModel, Module, Screen, Text
from besser.BUML.metamodel.gui.binding import DataBinding
from besser.BUML.metamodel.gui.dashboard import AgentComponent, FieldColumn, LookupColumn, Table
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
from besser.BUML.metamodel.policy_aware.agent_aware import (
    AIAgent,
    AgentPolicyExtension,
    DelegationConstraint,
    DelegationRule,
)
from besser.BUML.metamodel.structural import (
    BinaryAssociation,
    Class,
    DateType,
    DomainModel,
    IntegerType,
    Multiplicity,
    Property,
    StringType,
)
from besser.BUML.metamodel.state_machine.agent import Agent, AgentReply, Intent, WebSocketPlatform
from besser.BUML.metamodel.state_machine.state_machine import Body
from besser.generators.web_app.web_app_generator import WebAppGenerator


def build_domain_artifacts() -> Dict[str, Any]:
    library = Class(name="Library")
    book = Class(name="Book")
    author = Class(name="Author")

    library_name = Property(name="name", type=StringType)
    library_address = Property(name="address", type=StringType)
    library.attributes = {library_name, library_address}

    book_title = Property(name="title", type=StringType)
    book_pages = Property(name="pages", type=IntegerType)
    book_release = Property(name="release", type=DateType)
    book.attributes = {book_title, book_pages, book_release}

    author_name = Property(name="name", type=StringType)
    author_email = Property(name="email", type=StringType)
    author.attributes = {author_name, author_email}

    located_in = Property(name="locatedIn", type=library, multiplicity=Multiplicity(1, 1))
    has = Property(name="has", type=book, multiplicity=Multiplicity(0, "*"))
    lib_book_assoc = BinaryAssociation(name="lib_book_assoc", ends={located_in, has})

    written_by = Property(name="writtenBy", type=author, multiplicity=Multiplicity(1, "*"))
    publishes = Property(name="publishes", type=book, multiplicity=Multiplicity(0, "*"))
    book_author_assoc = BinaryAssociation(name="book_author_assoc", ends={written_by, publishes})

    return {
        "library": library,
        "book": book,
        "author": author,
        "library_name": library_name,
        "library_address": library_address,
        "book_title": book_title,
        "book_pages": book_pages,
        "book_release": book_release,
        "author_name": author_name,
        "author_email": author_email,
        "located_in": located_in,
        "has": has,
        "written_by": written_by,
        "publishes": publishes,
        "associations": {lib_book_assoc, book_author_assoc},
    }


def build_domain_model(artifacts: Dict[str, Any] | None = None) -> DomainModel:
    artifacts = artifacts or build_domain_artifacts()

    return DomainModel(
        name="LibraryAgentAwareModel",
        types={artifacts["library"], artifacts["book"], artifacts["author"]},
        associations=artifacts["associations"],
    )


def build_gui_model(artifacts: Dict[str, Any] | None = None) -> GUIModel:
    artifacts = artifacts or build_domain_artifacts()
    agent_component = AgentComponent(
        name="library_agent_panel",
        agent_name="LibraryAgent",
        agent_title="Library Agent",
    )
    library_table = Table(
        name="library_table",
        title="Library List",
        show_header=True,
        show_pagination=True,
        rows_per_page=5,
        action_buttons=True,
        columns=[
            FieldColumn(label="Name", field=artifacts["library_name"]),
            FieldColumn(label="Address", field=artifacts["library_address"]),
            LookupColumn(label="Books", path=artifacts["has"], field=artifacts["book_title"]),
        ],
    )
    library_table.data_binding = DataBinding(domain_concept=artifacts["library"])
    book_table = Table(
        name="book_table",
        title="Book List",
        show_header=True,
        show_pagination=True,
        rows_per_page=5,
        action_buttons=True,
        columns=[
            FieldColumn(label="Title", field=artifacts["book_title"]),
            FieldColumn(label="Pages", field=artifacts["book_pages"]),
            FieldColumn(label="Release", field=artifacts["book_release"]),
            LookupColumn(label="Library", path=artifacts["located_in"], field=artifacts["library_name"]),
            LookupColumn(label="Authors", path=artifacts["written_by"], field=artifacts["author_name"]),
        ],
    )
    book_table.data_binding = DataBinding(domain_concept=artifacts["book"])
    author_table = Table(
        name="author_table",
        title="Author List",
        show_header=True,
        show_pagination=True,
        rows_per_page=5,
        action_buttons=True,
        columns=[
            FieldColumn(label="Name", field=artifacts["author_name"]),
            FieldColumn(label="Email", field=artifacts["author_email"]),
            LookupColumn(label="Books", path=artifacts["publishes"], field=artifacts["book_title"]),
        ],
    )
    author_table.data_binding = DataBinding(domain_concept=artifacts["author"])
    library_screen = Screen(
        name="Library",
        description="Library management screen",
        view_elements={Text(name="library_text", content="Libraries"), agent_component, library_table},
        is_main_page=True,
    )
    book_screen = Screen(
        name="Book",
        description="Book management screen",
        view_elements={Text(name="book_text", content="Books"), book_table},
        is_main_page=False,
    )
    author_screen = Screen(
        name="Author",
        description="Author management screen",
        view_elements={Text(name="author_text", content="Authors"), author_table},
        is_main_page=False,
    )
    module = Module(name="LibraryModule", screens={library_screen, book_screen, author_screen})
    return GUIModel(
        name="LibraryAgentAwareGUI",
        package="org.example.libraryagent",
        versionCode="1",
        versionName="1.0.0",
        modules={module},
        description="Library example with delegated AI-agent-aware access control",
    )


def build_conversational_agent() -> Agent:
    agent = Agent(name="LibraryAgent")
    agent.platforms.append(WebSocketPlatform())

    def create_book_body(session: Session) -> None:
        import re
        import requests

        raw_message = getattr(getattr(session, "event", None), "message", "") or ""
        message = raw_message.strip()
        user_role = "STUDENT"

        role_match = re.match(r"^\[role=(?P<role>[^\]]+)\]\s*(?P<message>.*)$", message, flags=re.IGNORECASE)
        if role_match:
            user_role = role_match.group("role").strip().upper()
            message = role_match.group("message").strip()

        title_match = re.search(r"(?:name|title)\s*(?:is|=|:)?\s*[\"'](?P<title>[^\"']+)[\"']", message, flags=re.IGNORECASE)
        pages_match = re.search(r"\bpage(?:s)?\b\s*(?:is|=|:)?\s*[\"']?(?P<pages>\d+)[\"']?", message, flags=re.IGNORECASE)
        release_match = re.search(r"\brelease\b\s*(?:is|=|:)?\s*[\"']?(?P<release>\d{4}(?:-\d{2}-\d{2})?)[\"']?", message, flags=re.IGNORECASE)

        if not title_match or not pages_match or not release_match:
            session.reply(
                'Use: Create a book with name "Low-Code Book", page "345", release: "2026".'
            )
            return

        release_value = release_match.group("release")
        normalized_release = release_value if "-" in release_value else f"{release_value}-01-01"

        base_url = "http://127.0.0.1:8000"
        headers = {"X-Role": user_role}

        try:
            policy_response = requests.post(
                f"{base_url}/agent-policies/evaluate/",
                json={
                    "user_role": user_role,
                    "agent_id": "agent_library",
                    "resource": "book_create_action",
                    "permission": "CREATE",
                    "delegation_approved": True,
                    "autonomous_mode": False,
                },
                timeout=10,
            )
            policy_response.raise_for_status()
            policy_decision = policy_response.json()
            if not policy_decision.get("allowed"):
                reason = policy_decision.get("reason", "policy_denied")
                session.reply(f"I cannot create that book because the delegated policy decision was denied: {reason}.")
                return

            libraries_response = requests.get(f"{base_url}/library/", headers=headers, timeout=10)
            libraries_response.raise_for_status()
            libraries = libraries_response.json()

            authors_response = requests.get(f"{base_url}/author/", headers=headers, timeout=10)
            authors_response.raise_for_status()
            authors = authors_response.json()

            if not libraries or not authors:
                session.reply(
                    "I need at least one library and one author before I can create a book. Run seed_sample_data.ps1 first."
                )
                return

            create_response = requests.post(
                f"{base_url}/book/",
                headers=headers,
                json={
                    "title": title_match.group("title"),
                    "pages": int(pages_match.group("pages")),
                    "release": normalized_release,
                    "locatedIn": libraries[0]["id"],
                    "writtenBy": [authors[0]["id"]],
                },
                timeout=10,
            )
            create_response.raise_for_status()
            created_book = create_response.json()
            book_payload = created_book.get("book", created_book)
            session.reply(
                f'Created book "{book_payload["title"]}" with id {book_payload["id"]} in library {libraries[0]["name"]} using author {authors[0]["name"]}. '
                f'The request ran as {user_role} after agent-policy approval.'
            )
        except requests.HTTPError as exc:
            detail = exc.response.text if exc.response is not None else str(exc)
            session.reply(f"Book creation failed: {detail}")
        except Exception as exc:
            session.reply(f"Book creation failed: {exc}")

    greet_intent = Intent(name="greeting", training_sentences=["hello", "hi", "hey", "good morning"])
    borrow_intent = Intent(
        name="borrow_request",
        training_sentences=[
            "borrow this book for me",
            "can you borrow a book",
            "please borrow a resource",
        ],
    )
    email_intent = Intent(
        name="author_email_request",
        training_sentences=[
            "show me the author email",
            "what is the author email",
            "give me the email of the author",
        ],
    )
    create_book_intent = Intent(
        name="create_book_request",
        training_sentences=[
            'create a book with name "low-code book", page "345", release: "2026"',
            'create a book with title "domain driven design", page "560", release: "2025"',
            'create book name "clean architecture" page "432" release "2024"',
        ],
    )

    agent.intents.extend([greet_intent, borrow_intent, email_intent, create_book_intent])

    idle = agent.new_state(name="Idle", initial=True)
    greeting = agent.new_state(name="Greeting")
    borrow_info = agent.new_state(name="BorrowInfo")
    restricted_info = agent.new_state(name="RestrictedInfo")
    create_book = agent.new_state(name="CreateBook")

    idle_body = Body(name="idle_body")
    idle_body.add_action(
        AgentReply(
            "LibraryAgent is ready. You can say hello, ask me to borrow a book, ask for an author's email, or ask me to create a book."
        )
    )
    idle.set_body(idle_body)

    greeting_body = Body(name="greeting_body")
    greeting_body.add_action(
        AgentReply(
            "Hello, I am LibraryAgent. In this demo, borrowing can be delegated for Faculty users, but restricted data is still blocked by policy."
        )
    )
    greeting.set_body(greeting_body)

    borrow_body = Body(name="borrow_body")
    borrow_body.add_action(
        AgentReply(
            "I can request a delegated borrow action. Use the backend endpoint /agent-policies/evaluate/ with Faculty, agent_library, borrow_action, and CREATE to verify the policy decision."
        )
    )
    borrow_info.set_body(borrow_body)

    restricted_body = Body(name="restricted_body")
    restricted_body.add_action(
        AgentReply(
            "Author email is protected for Student users. The agent does not bypass that policy, so the request remains denied."
        )
    )
    restricted_info.set_body(restricted_body)

    create_book_body_def = Body(name="create_book_body", callable=create_book_body)
    create_book.set_body(create_book_body_def)

    idle.when_intent_matched(greet_intent).go_to(greeting)
    idle.when_intent_matched(borrow_intent).go_to(borrow_info)
    idle.when_intent_matched(email_intent).go_to(restricted_info)
    idle.when_intent_matched(create_book_intent).go_to(create_book)
    greeting.go_to(idle)
    borrow_info.go_to(idle)
    restricted_info.go_to(idle)
    create_book.go_to(idle)

    return agent


def build_backend_policy() -> Policy:
    faculty = Role(id="role_faculty", name="Faculty")
    student = Role(id="role_student", name="Student")

    library_view = Resource(id="library_list_view", name="Library", resource_type=ResourceType.VIEW)
    book_view = Resource(id="book_list_view", name="Book", resource_type=ResourceType.VIEW)
    author_view = Resource(id="author_list_view", name="Author", resource_type=ResourceType.VIEW)

    library_create = Resource(id="library_create_action", name="library_create_action", resource_type=ResourceType.ACTION)
    book_create = Resource(id="book_create_action", name="book_create_action", resource_type=ResourceType.ACTION)
    author_create = Resource(id="author_create_action", name="author_create_action", resource_type=ResourceType.ACTION)
    library_edit = Resource(id="library_edit_action", name="library_edit_action", resource_type=ResourceType.ACTION)
    book_edit = Resource(id="book_edit_action", name="book_edit_action", resource_type=ResourceType.ACTION)
    author_edit = Resource(id="author_edit_action", name="author_edit_action", resource_type=ResourceType.ACTION)

    borrow_action = Resource(id="borrow_action", name="borrow_action", resource_type=ResourceType.ACTION)
    author_email_field = Resource(id="author_email_field", name="author_email_field", resource_type=ResourceType.DATA)

    return Policy(
        id="library_backend_policy",
        name="LibraryBackendPolicy",
        priority=1,
        rules=[
            PolicyRule(
                id="faculty_view_library",
                name="Faculty may view libraries",
                effect=EffectType.ALLOW,
                subject=faculty,
                resource=library_view,
                permission=Permission(permission_type=PermissionType.VIEW),
            ),
            PolicyRule(
                id="faculty_view_book",
                name="Faculty may view books",
                effect=EffectType.ALLOW,
                subject=faculty,
                resource=book_view,
                permission=Permission(permission_type=PermissionType.VIEW),
            ),
            PolicyRule(
                id="faculty_view_author",
                name="Faculty may view authors",
                effect=EffectType.ALLOW,
                subject=faculty,
                resource=author_view,
                permission=Permission(permission_type=PermissionType.VIEW),
            ),
            PolicyRule(
                id="faculty_create_library",
                name="Faculty may create libraries",
                effect=EffectType.ALLOW,
                subject=faculty,
                resource=library_create,
                permission=Permission(permission_type=PermissionType.CREATE),
            ),
            PolicyRule(
                id="faculty_create_book",
                name="Faculty may create books",
                effect=EffectType.ALLOW,
                subject=faculty,
                resource=book_create,
                permission=Permission(permission_type=PermissionType.CREATE),
            ),
            PolicyRule(
                id="faculty_create_author",
                name="Faculty may create authors",
                effect=EffectType.ALLOW,
                subject=faculty,
                resource=author_create,
                permission=Permission(permission_type=PermissionType.CREATE),
            ),
            PolicyRule(
                id="faculty_edit_library",
                name="Faculty may edit libraries",
                effect=EffectType.ALLOW,
                subject=faculty,
                resource=library_edit,
                permission=Permission(permission_type=PermissionType.EDIT),
            ),
            PolicyRule(
                id="faculty_edit_book",
                name="Faculty may edit books",
                effect=EffectType.ALLOW,
                subject=faculty,
                resource=book_edit,
                permission=Permission(permission_type=PermissionType.EDIT),
            ),
            PolicyRule(
                id="faculty_edit_author",
                name="Faculty may edit authors",
                effect=EffectType.ALLOW,
                subject=faculty,
                resource=author_edit,
                permission=Permission(permission_type=PermissionType.EDIT),
            ),
            PolicyRule(
                id="student_view_library",
                name="Students may view libraries",
                effect=EffectType.ALLOW,
                subject=student,
                resource=library_view,
                permission=Permission(permission_type=PermissionType.VIEW),
            ),
            PolicyRule(
                id="student_view_book",
                name="Students may view books",
                effect=EffectType.ALLOW,
                subject=student,
                resource=book_view,
                permission=Permission(permission_type=PermissionType.VIEW),
            ),
            PolicyRule(
                id="student_view_author",
                name="Students may view authors",
                effect=EffectType.ALLOW,
                subject=student,
                resource=author_view,
                permission=Permission(permission_type=PermissionType.VIEW),
            ),
            PolicyRule(
                id="faculty_borrow_allow",
                name="Faculty may borrow",
                effect=EffectType.ALLOW,
                subject=faculty,
                resource=borrow_action,
                permission=Permission(permission_type=PermissionType.CREATE),
            ),
            PolicyRule(
                id="student_email_deny",
                name="Students cannot view author email",
                effect=EffectType.DENY,
                subject=student,
                resource=author_email_field,
                permission=Permission(permission_type=PermissionType.VIEW),
            ),
        ],
    )


def build_agent_extension(user_policy: Policy) -> AgentPolicyExtension:
    faculty = Role(id="role_faculty", name="Faculty")
    library_agent = AIAgent(id="agent_library", name="LibraryAgent", autonomous_mode=False)

    borrow_action = Resource(id="borrow_action", name="borrow_action", resource_type=ResourceType.ACTION)
    book_create_action = Resource(id="book_create_action", name="book_create_action", resource_type=ResourceType.ACTION)
    edit_book_metadata = Resource(id="edit_book_metadata", name="edit_book_metadata", resource_type=ResourceType.ACTION)

    agent_policy = Policy(
        id="library_agent_policy",
        name="LibraryAgentPolicy",
        priority=1,
        rules=[
            PolicyRule(
                id="agent_borrow_allow",
                name="LibraryAgent may execute borrow",
                effect=EffectType.ALLOW,
                subject=library_agent,
                resource=borrow_action,
                permission=Permission(permission_type=PermissionType.CREATE),
            ),
            PolicyRule(
                id="agent_create_book_allow",
                name="LibraryAgent may create books when delegated",
                effect=EffectType.ALLOW,
                subject=library_agent,
                resource=book_create_action,
                permission=Permission(permission_type=PermissionType.CREATE),
            ),
            PolicyRule(
                id="agent_metadata_deny",
                name="LibraryAgent cannot edit metadata autonomously",
                effect=EffectType.DENY,
                subject=library_agent,
                resource=edit_book_metadata,
                permission=Permission(permission_type=PermissionType.EDIT),
            ),
        ],
    )

    delegation_rule = DelegationRule(
        id="faculty_borrow_delegation",
        name="Faculty delegates borrowing to LibraryAgent",
        delegator=faculty,
        agent=library_agent,
        resource=borrow_action,
        permission=Permission(permission_type=PermissionType.CREATE),
        constraints=DelegationConstraint(
            delegation_approved=True,
            allow_autonomous_mode=True,
            requires_human_confirmation=False,
            note="Borrowing is allowed when the faculty member explicitly approves delegation.",
        ),
    )

    create_book_delegation = DelegationRule(
        id="faculty_book_create_delegation",
        name="Faculty delegates book creation to LibraryAgent",
        delegator=faculty,
        agent=library_agent,
        resource=book_create_action,
        permission=Permission(permission_type=PermissionType.CREATE),
        constraints=DelegationConstraint(
            delegation_approved=True,
            allow_autonomous_mode=False,
            requires_human_confirmation=True,
            note="Book creation is allowed when a faculty member directly instructs the agent.",
        ),
    )

    return AgentPolicyExtension(
        id="library_agent_extension",
        name="LibraryAgentAwareAccessControl",
        user_policy=user_policy,
        agent_policy=agent_policy,
        delegation_rules=[delegation_rule, create_book_delegation],
        agents=[library_agent],
    )


def _write_generated_helpers(target_dir: Path) -> None:
    how_to_run = target_dir / "HOW_TO_RUN.txt"
    how_to_run.write_text(
        "Backend:\n"
        "  cd backend\n"
        "  ..\\..\\venv\\Scripts\\python -m uvicorn main_api:app --host 127.0.0.1 --port 8000\n\n"
        "Frontend:\n"
        "  cd frontend\n"
        "  npm install\n"
        "  npm run dev\n\n"
        "UI roles:\n"
        "  - Student: read-only navigation; no create or edit buttons\n"
        "  - Faculty: create and edit actions are visible\n\n"
        "Seed data:\n"
        "  powershell -ExecutionPolicy Bypass -File .\\seed_sample_data.ps1\n\n"
        "Delegated authorization check:\n"
        "  powershell -ExecutionPolicy Bypass -File ..\\BESSER\\examples\\check_agent_aware_results.ps1\n",
        encoding="utf-8",
    )

    seed_script = target_dir / "seed_sample_data.ps1"
    seed_script.write_text(
        "param([string]$BaseUrl = 'http://127.0.0.1:8000')\n"
        "$Headers = @{ 'X-Role' = 'FACULTY' }\n"
        "Invoke-RestMethod -Method Post -Uri \"$BaseUrl/library/\" -Headers $Headers -ContentType 'application/json' -Body '{\"name\":\"Central Library\",\"address\":\"1 Main Street\"}' | Out-Null\n"
        "Invoke-RestMethod -Method Post -Uri \"$BaseUrl/library/\" -Headers $Headers -ContentType 'application/json' -Body '{\"name\":\"Science Library\",\"address\":\"42 Knowledge Ave\"}' | Out-Null\n"
        "Invoke-RestMethod -Method Post -Uri \"$BaseUrl/author/\" -Headers $Headers -ContentType 'application/json' -Body '{\"name\":\"Ada Lovelace\",\"email\":\"ada@example.org\"}' | Out-Null\n"
        "Write-Host 'Sample libraries and one author inserted.'\n",
        encoding="utf-8",
    )


def generate_example(output_dir: Path | None = None) -> Path:
    target_dir = output_dir or WORKSPACE_ROOT / "generated_agent_aware_library_app"
    artifacts = build_domain_artifacts()
    backend_policy = build_backend_policy()
    agent_extension = build_agent_extension(backend_policy)

    WebAppGenerator(
        model=build_domain_model(artifacts),
        gui_model=build_gui_model(artifacts),
        output_dir=str(target_dir),
        agent_model=build_conversational_agent(),
        agent_config={"intentRecognitionTechnology": "classical"},
        policy_model=backend_policy,
        agent_policy_extension=agent_extension,
    ).generate()

    _write_generated_helpers(target_dir)
    return target_dir


if __name__ == "__main__":
    output_path = generate_example()
    print(f"Generated app at: {output_path}")