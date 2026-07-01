##################################
#        POLICY MODEL (BACKEND)  -  scenario 1
#        Updated for the simplified policy_aware metamodel.
#
#  IMPORTANT - runtime contract with the generated app:
#   The generated React frontend (PolicyContext / ProtectedRoute) and the
#   backend match policy rules by *literal resource id strings* and a
#   permission string, e.g.:
#       canPerformAction("book_list_view",    "VIEW",   role)  # screen access
#       canPerformAction("book_create_action","CREATE", role)  # Add button
#       canPerformAction("book_edit_action",  "EDIT",   role)  # Edit button
#       canPerformAction("book_delete_action","DELETE", role)  # Delete button
#       getViewableAttributes(role)  -> reads rules whose resource is a LIST
#                                       of attribute names (field visibility)
#
#   So backend resources MUST keep these conventional ids. The metamodel no
#   longer defines a `Resource` class, so we use a tiny `BackendResource` shim
#   that simply carries the id/name. `PolicyJSONGenerator` serializes a rule's
#   resource via its `.name`, so we set `name == id`. Field rules pass a list
#   of structural `Property` objects (serialized to their attribute names).
#
#   `PolicyRule.permission` is now a `PermissionType` enum directly (no
#   `Permission(permission_type=...)` wrapper).
##################################

import os
import sys

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
# This file lives in <final>/BESSER-PolicyML/scripts, so the package root
# (the dir containing `besser/`) is the parent directory.
_BESSER_SRC_ROOT = os.path.abspath(os.path.join(_THIS_DIR, ".."))
for _p in (_BESSER_SRC_ROOT, _THIS_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)


from besser.BUML.metamodel.policy_aware.policy_aware import (
    Policy, PolicyRule, Role, PermissionType, EffectType,
)
from besser.generators.json.policy_json_generator import PolicyJSONGenerator
from structural_model import *


class BackendResource:
    """Lightweight stand-in for a backend operation resource.

    The metamodel no longer defines a `Resource` class, but the generated app
    matches policy rules by stable resource id strings such as
    ``book_list_view`` / ``book_edit_action``. This carries that id as both
    ``id`` and ``name`` so it serializes correctly into ``policies.json``.
    """

    def __init__(self, id: str, name: str | None = None):
        self.id = id
        self.name = name or id

    def __repr__(self):
        return f"BackendResource(id='{self.id}')"


# ============= DEFINE ROLES =============
librarian_role = Role(id="role_librarian", name="Librarian")
student_role = Role(id="role_student", name="Student")
faculty_role = Role(id="role_faculty", name="Faculty")

# ============= PERMISSIONS (plain PermissionType enums) =============
perm_view = PermissionType.VIEW
perm_edit = PermissionType.EDIT
perm_create = PermissionType.CREATE
perm_delete = PermissionType.DELETE

# ============= RESOURCES (conventional operation ids via shim) =============
book_list_view = BackendResource(id="book_list_view")
book_create_action = BackendResource(id="book_create_action")
book_edit_action = BackendResource(id="book_edit_action")
book_delete_action = BackendResource(id="book_delete_action")

author_list_view = BackendResource(id="author_list_view")
author_create_action = BackendResource(id="author_create_action")
author_edit_action = BackendResource(id="author_edit_action")
author_delete_action = BackendResource(id="author_delete_action")

library_list_view = BackendResource(id="library_list_view")
library_create_action = BackendResource(id="library_create_action")
library_edit_action = BackendResource(id="library_edit_action")
library_delete_action = BackendResource(id="library_delete_action")

# Field-level resources are lists of structural Properties (serialized to the
# attribute names the frontend's getViewableAttributes() expects).
fields_librarian = [Book_title, Book_pages, Book_release]
fields_faculty = [Book_title, Book_release]
fields_student = [Book_title, Book_pages]


# ============= BOOK POLICIES =============

rule_librarian_can_view_book = PolicyRule(
    id="rule_librarian_can_view_book", name="LibrarianCanViewBooks",
    effect=EffectType.ALLOW, subject=librarian_role,
    resource=book_list_view, permission=perm_view,
)
rule_librarian_can_create_book = PolicyRule(
    id="rule_librarian_can_create_book", name="LibrarianCanCreateBook",
    effect=EffectType.ALLOW, subject=librarian_role,
    resource=book_create_action, permission=perm_create,
)
rule_librarian_can_edit_book = PolicyRule(
    id="rule_librarian_can_edit_book", name="LibrarianCanEditBook",
    effect=EffectType.ALLOW, subject=librarian_role,
    resource=book_edit_action, permission=perm_edit,
)
rule_librarian_can_delete_book = PolicyRule(
    id="rule_librarian_can_delete_book", name="LibrarianCanDeleteBook",
    effect=EffectType.ALLOW, subject=librarian_role,
    resource=book_delete_action, permission=perm_delete,
)
rule_librarian_attributes_view_book = PolicyRule(
    id="rule_librarian_attributes_view_book", name="LibrarianSeeAttributes",
    effect=EffectType.ALLOW, subject=librarian_role,
    resource=fields_librarian, permission=perm_view,
)

rule_faculty_can_view_book = PolicyRule(
    id="rule_faculty_can_view_book", name="FacultyCanViewBooks",
    effect=EffectType.ALLOW, subject=faculty_role,
    resource=book_list_view, permission=perm_view,
)
rule_faculty_attributes_view_book = PolicyRule(
    id="rule_faculty_attributes_view_book", name="FacultySeeAttributes",
    effect=EffectType.ALLOW, subject=faculty_role,
    resource=fields_faculty, permission=perm_view,
)
rule_faculty_can_edit_book = PolicyRule(
    id="rule_faculty_can_edit_book", name="FacultyCanEditBook",
    effect=EffectType.ALLOW, subject=faculty_role,
    resource=book_edit_action, permission=perm_edit,
)
rule_faculty_can_create_book = PolicyRule(
    id="rule_faculty_can_create_book", name="FacultyCanCreateBook",
    effect=EffectType.ALLOW, subject=faculty_role,
    resource=book_create_action, permission=perm_create,
)
rule_faculty_cannot_delete_book = PolicyRule(
    id="rule_faculty_cannot_delete_book", name="FacultyCannotDeleteBook",
    effect=EffectType.DENY, subject=faculty_role,
    resource=book_delete_action, permission=perm_delete,
)

rule_student_attributes_view_book = PolicyRule(
    id="rule_student_attributes_view_book", name="StudentSeeAttributes",
    effect=EffectType.ALLOW, subject=student_role,
    resource=fields_student, permission=perm_view,
)
rule_student_can_create_book = PolicyRule(
    id="rule_student_can_create_book", name="StudentCanCreateBook",
    effect=EffectType.ALLOW, subject=student_role,
    resource=book_create_action, permission=perm_create,
)
rule_student_can_view_book = PolicyRule(
    id="rule_student_can_view_book", name="StudentCanViewBooks",
    effect=EffectType.ALLOW, subject=student_role,
    resource=book_list_view, permission=perm_view,
)
rule_student_cannot_edit_book = PolicyRule(
    id="rule_student_cannot_edit_book", name="StudentCannotEditBook",
    effect=EffectType.DENY, subject=student_role,
    resource=book_edit_action, permission=perm_edit,
)
rule_student_cannot_delete_book = PolicyRule(
    id="rule_student_cannot_delete_book", name="StudentCannotDeleteBook",
    effect=EffectType.DENY, subject=student_role,
    resource=book_delete_action, permission=perm_delete,
)

# ============= AUTHOR POLICIES =============

rule_librarian_can_view_author = PolicyRule(
    id="rule_librarian_can_view_author", name="LibrarianCanViewAuthors",
    effect=EffectType.ALLOW, subject=librarian_role,
    resource=author_list_view, permission=perm_view,
)
rule_librarian_can_create_author = PolicyRule(
    id="rule_librarian_can_create_author", name="LibrarianCanCreateAuthor",
    effect=EffectType.ALLOW, subject=librarian_role,
    resource=author_create_action, permission=perm_create,
)
rule_librarian_can_edit_author = PolicyRule(
    id="rule_librarian_can_edit_author", name="LibrarianCanEditAuthor",
    effect=EffectType.ALLOW, subject=librarian_role,
    resource=author_edit_action, permission=perm_edit,
)
rule_librarian_can_delete_author = PolicyRule(
    id="rule_librarian_can_delete_author", name="LibrarianCanDeleteAuthor",
    effect=EffectType.ALLOW, subject=librarian_role,
    resource=author_delete_action, permission=perm_delete,
)

rule_faculty_can_view_author = PolicyRule(
    id="rule_faculty_can_view_author", name="FacultyCanViewAuthors",
    effect=EffectType.ALLOW, subject=faculty_role,
    resource=author_list_view, permission=perm_view,
)
rule_faculty_can_create_author = PolicyRule(
    id="rule_faculty_can_create_author", name="FacultyCanCreateAuthor",
    effect=EffectType.ALLOW, subject=faculty_role,
    resource=author_create_action, permission=perm_create,
)
rule_faculty_can_edit_author = PolicyRule(
    id="rule_faculty_can_edit_author", name="FacultyCanEditAuthor",
    effect=EffectType.ALLOW, subject=faculty_role,
    resource=author_edit_action, permission=perm_edit,
)
rule_faculty_cannot_delete_author = PolicyRule(
    id="rule_faculty_cannot_delete_author", name="FacultyCannotDeleteAuthor",
    effect=EffectType.DENY, subject=faculty_role,
    resource=author_delete_action, permission=perm_delete,
)

rule_student_can_view_author = PolicyRule(
    id="rule_student_can_view_author", name="StudentCanViewAuthors",
    effect=EffectType.ALLOW, subject=student_role,
    resource=author_list_view, permission=perm_view,
)
rule_student_can_create_author = PolicyRule(
    id="rule_student_can_create_author", name="StudentCanCreateAuthors",
    effect=EffectType.ALLOW, subject=student_role,
    resource=author_create_action, permission=perm_create,
)
rule_student_cannot_edit_author = PolicyRule(
    id="rule_student_cannot_edit_author", name="StudentCannotEditAuthor",
    effect=EffectType.DENY, subject=student_role,
    resource=author_edit_action, permission=perm_edit,
)
rule_student_cannot_delete_author = PolicyRule(
    id="rule_student_cannot_delete_author", name="StudentCannotDeleteAuthor",
    effect=EffectType.DENY, subject=student_role,
    resource=author_delete_action, permission=perm_delete,
)

# ============= LIBRARY POLICIES =============

rule_librarian_can_view_library = PolicyRule(
    id="rule_librarian_can_view_library", name="LibrarianCanViewLibraries",
    effect=EffectType.ALLOW, subject=librarian_role,
    resource=library_list_view, permission=perm_view,
)
rule_librarian_can_create_library = PolicyRule(
    id="rule_librarian_can_create_library", name="LibrarianCanCreateLibrary",
    effect=EffectType.ALLOW, subject=librarian_role,
    resource=library_create_action, permission=perm_create,
)
rule_librarian_can_edit_library = PolicyRule(
    id="rule_librarian_can_edit_library", name="LibrarianCanEditLibrary",
    effect=EffectType.ALLOW, subject=librarian_role,
    resource=library_edit_action, permission=perm_edit,
)
rule_librarian_can_delete_library = PolicyRule(
    id="rule_librarian_can_delete_library", name="LibrarianCanDeleteLibrary",
    effect=EffectType.ALLOW, subject=librarian_role,
    resource=library_delete_action, permission=perm_delete,
)

rule_faculty_can_view_library = PolicyRule(
    id="rule_faculty_can_view_library", name="FacultyCanViewLibraries",
    effect=EffectType.ALLOW, subject=faculty_role,
    resource=library_list_view, permission=perm_view,
)
rule_faculty_can_create_library = PolicyRule(
    id="rule_faculty_can_create_library", name="FacultyCanCreateLibrary",
    effect=EffectType.ALLOW, subject=faculty_role,
    resource=library_create_action, permission=perm_create,
)
rule_faculty_can_edit_library = PolicyRule(
    id="rule_faculty_can_edit_library", name="FacultyCanEditLibrary",
    effect=EffectType.ALLOW, subject=faculty_role,
    resource=library_edit_action, permission=perm_edit,
)
rule_faculty_cannot_delete_library = PolicyRule(
    id="rule_faculty_cannot_delete_library", name="FacultyCannotDeleteLibrary",
    effect=EffectType.DENY, subject=faculty_role,
    resource=library_delete_action, permission=perm_delete,
)

rule_student_cannot_view_library = PolicyRule(
    id="rule_student_cannot_view_library", name="StudentCannotViewLibraries",
    effect=EffectType.DENY, subject=student_role,
    resource=library_list_view, permission=perm_view,
)


# ============= ASSEMBLE POLICY =============
book_policy = Policy(
    id="policy_book_management",
    name="BookManagementPolicy",
    priority=1,
)

book_policy.rules = [
    # Book
    rule_librarian_can_view_book, rule_librarian_can_create_book,
    rule_librarian_can_edit_book, rule_librarian_can_delete_book,
    rule_librarian_attributes_view_book,
    rule_faculty_can_view_book, rule_faculty_can_create_book,
    rule_faculty_can_edit_book, rule_faculty_cannot_delete_book,
    rule_faculty_attributes_view_book,
    rule_student_can_view_book, rule_student_can_create_book,
    rule_student_cannot_edit_book, rule_student_cannot_delete_book,
    rule_student_attributes_view_book,
    # Author
    rule_librarian_can_view_author, rule_librarian_can_create_author,
    rule_librarian_can_edit_author, rule_librarian_can_delete_author,
    rule_faculty_can_view_author, rule_faculty_can_create_author,
    rule_faculty_can_edit_author, rule_faculty_cannot_delete_author,
    rule_student_can_view_author, rule_student_can_create_author,
    rule_student_cannot_edit_author, rule_student_cannot_delete_author,
    # Library
    rule_librarian_can_view_library, rule_librarian_can_create_library,
    rule_librarian_can_edit_library, rule_librarian_can_delete_library,
    rule_faculty_can_view_library, rule_faculty_can_create_library,
    rule_faculty_can_edit_library, rule_faculty_cannot_delete_library,
    rule_student_cannot_view_library,
]

if __name__ == "__main__":
    print("Book policies loaded")
    for rule in book_policy.rules:
        print(f"  - {rule.name}: {rule.effect.value}")

    policy_json_generator = PolicyJSONGenerator(model=[book_policy], output_dir=".")
    policy_json_generator.generate()
