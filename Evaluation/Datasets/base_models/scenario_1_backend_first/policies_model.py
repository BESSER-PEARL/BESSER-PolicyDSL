#from besser.BUML.metamodel.policy_aware.policy_aware import *
from besser.BUML.metamodel.policy_aware.policy_aware import *
from besser.generators.json.policy_json_generator import PolicyJSONGenerator

from besser.BUML.metamodel.policy_aware.policy_aware import *
from structural_model import *


# ============= DEFINE ROLES =============
librarian_role = Role(id="role_librarian", name="Librarian")
student_role = Role(id="role_student", name="Student")
faculty_role = Role(id="role_faculty", name="Faculty")

# ============= DEFINE PERMISSIONS =============
perm_view = Permission(permission_type=PermissionType.VIEW)
perm_edit = Permission(permission_type=PermissionType.EDIT)
perm_disable = Permission(permission_type=PermissionType.DISABLE)
perm_hide = Permission(permission_type=PermissionType.HIDE)
perm_create = Permission(permission_type=PermissionType.CREATE)
perm_delete = Permission(permission_type=PermissionType.DELETE)

# ============= DEFINE RESOURCES =============

# Operation-level resources
book_edit_action = Resource(id="book_edit_action", name=Library.name, resource_type=ResourceType.ACTION)
book_list_view = Resource(id="book_list_view", name=Library.name, resource_type=ResourceType.VIEW)
book_delete_action = Resource(id="book_delete_action", name=Library.name, resource_type=ResourceType.ACTION)
book_create_action = Resource(id="book_create_action", name=Library.name, resource_type=ResourceType.ACTION)

author_edit_action = Resource(id="author_edit_action", name=Author.name, resource_type=ResourceType.ACTION)
author_list_view = Resource(id="author_list_view", name=Author.name, resource_type=ResourceType.VIEW)
author_delete_action = Resource(id="author_delete_action", name=Author.name, resource_type=ResourceType.ACTION)
author_create_action = Resource(id="author_create_action", name=Author.name, resource_type=ResourceType.ACTION)

library_edit_action = Resource(id="library_edit_action", name=Library.name, resource_type=ResourceType.ACTION)
library_list_view = Resource(id="library_list_view", name=Library.name, resource_type=ResourceType.VIEW)
library_delete_action = Resource(id="library_delete_action", name=Library.name, resource_type=ResourceType.ACTION)
library_create_action = Resource(id="library_create_action", name=Library.name, resource_type=ResourceType.ACTION)


fields_librarian = [
    Book_title,
    Book_pages,
    Book_release,

]
fields_faculty = [Book_title, Book_release]
fields_student = [Book_title, Book_pages]



# ============= BOOK POLICIES =============

rule_librarian_can_view_book = PolicyRule(
    id="rule_librarian_can_view_book",
    name="LibrarianCanViewBooks",
    effect=EffectType.ALLOW,
    subject=librarian_role,
    resource=book_list_view,
    permission=perm_view,
)

rule_librarian_can_create_book = PolicyRule(
    id="rule_librarian_can_create_book",
    name="LibrarianCanCreateBook",
    effect=EffectType.ALLOW,
    subject=librarian_role,
    resource=book_create_action,
    permission=perm_create,
)

rule_librarian_can_edit_book = PolicyRule(
    id="rule_librarian_can_edit_book",
    name="LibrarianCanEditBook",
    effect=EffectType.ALLOW,
    subject=librarian_role,
    resource=book_edit_action,
    permission=perm_edit,
)

rule_librarian_can_delete_book = PolicyRule(
    id="rule_librarian_can_delete_book",
    name="LibrarianCanDeleteBook",
    effect=EffectType.ALLOW,
    subject=librarian_role,
    resource=book_delete_action,
    permission=perm_delete,
)

rule_librarian_attributes_view_book = PolicyRule(
    id="rule_librarian_attributes_view_book",
    name="LibrarianSeeAttributes",
    effect=EffectType.ALLOW,
    subject=librarian_role,
    resource=fields_librarian,
    permission=perm_view,
)


rule_faculty_can_view_book = PolicyRule(
    id="rule_faculty_can_view_book",
    name="FacultyCanViewBooks",
    effect=EffectType.ALLOW,
    subject=faculty_role,
    resource=book_list_view,
    permission=perm_view,
)

rule_faculty_attributes_view_book = PolicyRule(
    id="rule_faculty_attributes_view_book",
    name="FacultySeeAttributes",
    effect=EffectType.ALLOW,
    subject=faculty_role,
    resource=fields_faculty,
    permission=perm_view,
)


rule_faculty_can_edit_book = PolicyRule(
    id="rule_faculty_can_edit_book",
    name="FacultyCanEditBook",
    effect=EffectType.ALLOW,
    subject=faculty_role,
    resource=book_edit_action,
    permission=perm_edit,
)

rule_faculty_can_create_book = PolicyRule(
    id="rule_faculty_can_create_book",
    name="FacultyCanCreateBook",
    effect=EffectType.ALLOW,
    subject=faculty_role,
    resource=book_create_action,
    permission=perm_create,
)

rule_faculty_cannot_delete_book = PolicyRule(
    id="rule_faculty_cannot_delete_book",
    name="FacultyCannotDeleteBook",
    effect=EffectType.DENY,
    subject=faculty_role,
    resource=book_delete_action,
    permission=perm_disable,
)


rule_student_attributes_view_book = PolicyRule(
    id="rule_student_attributes_view_book",
    name="StudentSeeAttributes",
    effect=EffectType.ALLOW,
    subject=student_role,
    resource=fields_student,
    permission=perm_view,
)

rule_student_can_create_book = PolicyRule(
    id="rule_student_can_create_book",
    name="StudentCanCreateBook",
    effect=EffectType.ALLOW,
    subject=student_role,
    resource=book_create_action,
    permission=perm_create,
)

rule_student_can_view_book = PolicyRule(
    id="rule_student_can_view_book",
    name="StudentCanViewBooks",
    effect=EffectType.ALLOW,
    subject=student_role,
    resource=book_list_view,
    permission=perm_view,
)

rule_student_cannot_edit_book = PolicyRule(
    id="rule_student_cannot_edit_book",
    name="StudentCannotEditBook",
    effect=EffectType.DENY,
    subject=student_role,
    resource=book_edit_action,
    permission=perm_edit,
)

rule_student_cannot_delete_book = PolicyRule(
    id="rule_student_cannot_delete_book",
    name="StudentCannotDeleteBook",
    effect=EffectType.DENY,
    subject=student_role,
    resource=book_delete_action,
    permission=perm_delete,
)

# ============= AUTHOR POLICIES =============

rule_librarian_can_view_author = PolicyRule(
    id="rule_librarian_can_view_author",
    name="LibrarianCanViewAuthors",
    effect=EffectType.ALLOW,
    subject=librarian_role,
    resource=author_list_view,
    permission=perm_view,
)

rule_librarian_can_create_author = PolicyRule(
    id="rule_librarian_can_create_author",
    name="LibrarianCanCreateAuthor",
    effect=EffectType.ALLOW,
    subject=librarian_role,
    resource=author_create_action,
    permission=perm_create,
)

rule_librarian_can_edit_author = PolicyRule(
    id="rule_librarian_can_edit_author",
    name="LibrarianCanEditAuthor",
    effect=EffectType.ALLOW,
    subject=librarian_role,
    resource=author_edit_action,
    permission=perm_edit,
)

rule_librarian_can_delete_author = PolicyRule(
    id="rule_librarian_can_delete_author",
    name="LibrarianCanDeleteAuthor",
    effect=EffectType.ALLOW,
    subject=librarian_role,
    resource=author_delete_action,
    permission=perm_delete,
)

rule_faculty_can_view_author = PolicyRule(
    id="rule_faculty_can_view_author",
    name="FacultyCanViewAuthors",
    effect=EffectType.ALLOW,
    subject=faculty_role,
    resource=author_list_view,
    permission=perm_view,
)

rule_faculty_can_create_author = PolicyRule(
    id="rule_faculty_can_create_author",
    name="FacultyCanCreateAuthor",
    effect=EffectType.ALLOW,
    subject=faculty_role,
    resource=author_create_action,
    permission=perm_create,
)

rule_faculty_can_edit_author = PolicyRule(
    id="rule_faculty_can_edit_author",
    name="FacultyCanEditAuthor",
    effect=EffectType.ALLOW,
    subject=faculty_role,
    resource=author_edit_action,
    permission=perm_edit,
)

rule_faculty_cannot_delete_author = PolicyRule(
    id="rule_faculty_cannot_delete_author",
    name="FacultyCannotDeleteAuthor",
    effect=EffectType.DENY,
    subject=faculty_role,
    resource=author_delete_action,
    permission=perm_delete,
)

rule_student_can_view_author = PolicyRule(
    id="rule_student_can_view_author",
    name="StudentCanViewAuthors",
    effect=EffectType.ALLOW,
    subject=student_role,
    resource=author_list_view,
    permission=perm_view,
)

rule_student_can_create_author = PolicyRule(
    id="rule_student_can_create_author",
    name="StudentCanCreateAuthors",
    effect=EffectType.ALLOW,
    subject=student_role,
    resource=author_create_action,
    permission=perm_create,
)

rule_student_cannot_edit_author = PolicyRule(
    id="rule_student_cannot_edit_author",
    name="StudentCannotEditAuthor",
    effect=EffectType.DENY,
    subject=student_role,
    resource=author_edit_action,
    permission=perm_edit,
)

rule_student_cannot_delete_author = PolicyRule(
    id="rule_student_cannot_delete_author",
    name="StudentCannotDeleteAuthor",
    effect=EffectType.DENY,
    subject=student_role,
    resource=author_delete_action,
    permission=perm_delete,
)

# ============= LIBRARY POLICIES =============

rule_librarian_can_view_library = PolicyRule(
    id="rule_librarian_can_view_library",
    name="LibrarianCanViewLibraries",
    effect=EffectType.ALLOW,
    subject=librarian_role,
    resource=library_list_view,
    permission=perm_view,
)

rule_librarian_can_create_library = PolicyRule(
    id="rule_librarian_can_create_library",
    name="LibrarianCanCreateLibrary",
    effect=EffectType.ALLOW,
    subject=librarian_role,
    resource=library_create_action,
    permission=perm_create,
)

rule_librarian_can_edit_library = PolicyRule(
    id="rule_librarian_can_edit_library",
    name="LibrarianCanEditLibrary",
    effect=EffectType.ALLOW,
    subject=librarian_role,
    resource=library_edit_action,
    permission=perm_edit,
)

rule_librarian_can_delete_library = PolicyRule(
    id="rule_librarian_can_delete_library",
    name="LibrarianCanDeleteLibrary",
    effect=EffectType.ALLOW,
    subject=librarian_role,
    resource=library_delete_action,
    permission=perm_delete,
)

rule_faculty_can_view_library = PolicyRule(
    id="rule_faculty_can_view_library",
    name="FacultyCanViewLibraries",
    effect=EffectType.ALLOW,
    subject=faculty_role,
    resource=library_list_view,
    permission=perm_view,
)

rule_faculty_can_create_library = PolicyRule(
    id="rule_faculty_can_create_library",
    name="FacultyCanCreateLibrary",
    effect=EffectType.ALLOW,
    subject=faculty_role,
    resource=library_create_action,
    permission=perm_create,
)

rule_faculty_can_edit_library = PolicyRule(
    id="rule_faculty_can_edit_library",
    name="FacultyCanEditLibrary",
    effect=EffectType.ALLOW,
    subject=faculty_role,
    resource=library_edit_action,
    permission=perm_edit,
)

rule_faculty_cannot_delete_library = PolicyRule(
    id="rule_faculty_cannot_delete_library",
    name="FacultyCannotDeleteLibrary",
    effect=EffectType.DENY,
    subject=faculty_role,
    resource=library_delete_action,
    permission=perm_delete,
)

rule_student_cannot_view_library = PolicyRule(
    id="rule_student_cannot_view_library",
    name="StudentCannotViewLibraries",
    effect=EffectType.DENY,
    subject=student_role,
    resource=library_list_view,
    permission=perm_view,
)


# ============= ASSEMBLE POLICY =============
book_policy = Policy(
    id="policy_book_management",
    name="BookManagementPolicy",
    priority=1
)

book_policy.rules = [
    # book rules
    rule_librarian_can_view_book,
    rule_librarian_can_create_book,
    rule_librarian_can_edit_book,
    rule_librarian_can_delete_book,
    rule_librarian_attributes_view_book,

    rule_faculty_can_view_book,
    rule_faculty_can_create_book,
    rule_faculty_can_edit_book,
    rule_faculty_cannot_delete_book,
    rule_faculty_attributes_view_book,

    rule_student_can_view_book,
    rule_student_can_create_book,
    rule_student_cannot_edit_book,
    rule_student_cannot_delete_book,
    rule_student_attributes_view_book,


    # Author rules
    rule_librarian_can_view_author,
    rule_librarian_can_create_author,
    rule_librarian_can_edit_author,
    rule_librarian_can_delete_author,

    rule_faculty_can_view_author,
    rule_faculty_can_create_author,
    rule_faculty_can_edit_author,
    rule_faculty_cannot_delete_author,

    rule_student_can_view_author,
    rule_student_can_create_author,
    rule_student_cannot_edit_author,
    rule_student_cannot_delete_author,


    # Library rules
    rule_librarian_can_view_library,
    rule_librarian_can_create_library,
    rule_librarian_can_edit_library,
    rule_librarian_can_delete_library,

    rule_faculty_can_view_library,
    rule_faculty_can_create_library,
    rule_faculty_can_edit_library,
    rule_faculty_cannot_delete_library,
    rule_student_cannot_view_library

]

print("Book policies loaded")
for rule in book_policy.rules:
    print(f"  - {rule.name}: {rule.effect.value}")

policy_json_generator = PolicyJSONGenerator(model=[book_policy], output_dir=".")
policy_json_generator.generate()