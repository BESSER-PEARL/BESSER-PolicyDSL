

import os
import sys




from besser.BUML.metamodel.policy_aware.policy_aware import (
    Policy, PolicyRule, Role, PermissionType, EffectType,
)
from besser.BUML.metamodel.gui import Button, ButtonActionType, ButtonType
from structural_model import *


# The frontend generator applies GUI policy rules by matching rule.resource
# (e.g. a Button named "bookEditButton"). These Button instances act as
# lightweight resources for policy rules; they don't need to be part of the GUI model.
bookEditButton = Button(
    name="bookEditButton",
    description="Edit action for Book rows",
    label="Edit",
    buttonType=ButtonType.CustomizableButton,
    actionType=ButtonActionType.Navigate,
)
bookAddingButton = Button(
    name="bookAddingButton",
    description="Add action for Book rows",
    label="Add",
    buttonType=ButtonType.CustomizableButton,
    actionType=ButtonActionType.Navigate,
)
bookdeleteButton = Button(
    name="bookdeleteButton",
    description="Delete action for Book rows",
    label="Delete",
    buttonType=ButtonType.CustomizableButton,
    actionType=ButtonActionType.Navigate,
)

############################
# Subjects
############################

librarian_role = Role(id="role_librarian", name="Librarian")
faculty_role = Role(id="role_faculty", name="Faculty")
student_role = Role(id="role_student", name="Student")

############################
# Permissions (now plain PermissionType enums)
############################

perm_view = PermissionType.VIEW
perm_enable = PermissionType.ENABLE
perm_disable = PermissionType.DISABLE
perm_hide = PermissionType.HIDE
perm_mask = PermissionType.MASK

############################
# Screen Policies
############################

# --- Book Screen ---
rule_librarian_view_book_screen = PolicyRule(
    id="rule_librarian_view_book_screen",
    name="LibrarianCanAccessBookScreen",
    effect=EffectType.ALLOW,
    subject=librarian_role,
    resource=Book,
    permission=perm_view
)

rule_faculty_view_book_screen = PolicyRule(
    id="rule_faculty_view_book_screen",
    name="FacultyCanAccessBookScreen",
    effect=EffectType.ALLOW,
    subject=faculty_role,
    resource=Book,
    permission=perm_view
)

rule_student_hide_book_screen = PolicyRule(
    id="rule_student_hide_book_screen",
    name="StudentCannotAccessBookScreen",
    effect=EffectType.DENY,
    subject=student_role,
    resource=Book,
    permission=perm_hide
)

# --- Author Screen ---
rule_librarian_view_author_screen = PolicyRule(
    id="rule_librarian_view_author_screen",
    name="LibrarianCanAccessAuthorScreen",
    effect=EffectType.ALLOW,
    subject=librarian_role,
    resource=Author,
    permission=perm_view
)

rule_faculty_view_author_screen = PolicyRule(
    id="rule_faculty_view_author_screen",
    name="FacultyCanAccessAuthorScreen",
    effect=EffectType.ALLOW,
    subject=faculty_role,
    resource=Author,
    permission=perm_view
)

rule_student_view_author_screen = PolicyRule(
    id="rule_student_view_author_screen",
    name="StudentCanAccessAuthorScreen",
    effect=EffectType.ALLOW,
    subject=student_role,
    resource=Author,
    permission=perm_view
)

# --- Library Screen ---
rule_librarian_view_library_screen = PolicyRule(
    id="rule_librarian_view_library_screen",
    name="LibrarianCanAccessLibraryScreen",
    effect=EffectType.ALLOW,
    subject=librarian_role,
    resource=Library,
    permission=perm_view
)

rule_faculty_view_library_screen = PolicyRule(
    id="rule_faculty_view_library_screen",
    name="FacultyCanAccessLibraryScreen",
    effect=EffectType.ALLOW,
    subject=faculty_role,
    resource=Library,
    permission=perm_view
)

rule_student_hide_library_screen = PolicyRule(
    id="rule_student_hide_library_screen",
    name="StudentCannotAccessLibraryScreen",
    effect=EffectType.DENY,
    subject=student_role,
    resource=Library,
    permission=perm_hide
)

############################
# Button Policies
############################

# --- BookEditButton ---
rule_librarian_edit_navigation = PolicyRule(
    id="rule_librarian_edit_navigation",
    name="LibrarianCanEditBook",
    effect=EffectType.ALLOW,
    subject=librarian_role,
    resource=bookEditButton,
    permission=perm_enable
)

rule_faculty_edit_navigation = PolicyRule(
    id="rule_faculty_edit_navigation",
    name="FacultyCannotEditBook",
    effect=EffectType.DENY,
    subject=faculty_role,
    resource=bookEditButton,
    permission=perm_disable
)

rule_student_hide_edit_navigation = PolicyRule(
    id="rule_student_hide_edit_navigation",
    name="StudentCannotSeeEditBook",
    effect=EffectType.DENY,
    subject=student_role,
    resource=bookEditButton,
    permission=perm_hide
)

# --- BookAddButton ---
rule_librarian_add_book = PolicyRule(
    id="rule_librarian_add_book",
    name="LibrarianCanAddBook",
    effect=EffectType.ALLOW,
    subject=librarian_role,
    resource=bookAddingButton,
    permission=perm_enable
)

rule_faculty_add_book = PolicyRule(
    id="rule_faculty_add_book",
    name="FacultyCannotAddBook",
    effect=EffectType.DENY,
    subject=faculty_role,
    resource=bookAddingButton,
    permission=perm_disable
)

rule_student_add_book = PolicyRule(
    id="rule_student_add_book",
    name="StudentCannotAddBook",
    effect=EffectType.DENY,
    subject=student_role,
    resource=bookAddingButton,
    permission=perm_hide
)

# --- BookDeleteButton ---
rule_librarian_delete_book = PolicyRule(
    id="rule_librarian_delete_book",
    name="LibrarianCanDeleteBook",
    effect=EffectType.ALLOW,
    subject=librarian_role,
    resource=bookdeleteButton,
    permission=perm_enable
)

rule_faculty_delete_book = PolicyRule(
    id="rule_faculty_delete_book",
    name="FacultyCannotDeleteBook",
    effect=EffectType.DENY,
    subject=faculty_role,
    resource=bookdeleteButton,
    permission=perm_disable
)

rule_student_delete_book = PolicyRule(
    id="rule_student_delete_book",
    name="StudentCannotDeleteBook",
    effect=EffectType.DENY,
    subject=student_role,
    resource=bookdeleteButton,
    permission=perm_hide
)

############################
# Field Level Policies
############################

# --- Author_email ---
rule_librarian_email_view = PolicyRule(
    id="rule_librarian_email_view",
    name="LibrarianSeeEmail",
    effect=EffectType.ALLOW,
    subject=librarian_role,
    resource=Author_email,
    permission=perm_view
)

rule_faculty_email_mask = PolicyRule(
    id="rule_faculty_email_mask",
    name="FacultyMaskedEmail",
    effect=EffectType.ALLOW,
    subject=faculty_role,
    resource=Author_email,
    permission=perm_mask
)

rule_student_email_hide = PolicyRule(
    id="rule_student_email_hide",
    name="StudentNoEmail",
    effect=EffectType.DENY,
    subject=student_role,
    resource=Author_email,
    permission=perm_hide
)

# --- Author_name ---
rule_librarian_author_name_view = PolicyRule(
    id="rule_librarian_author_name_view",
    name="LibrarianSeeAuthorName",
    effect=EffectType.ALLOW,
    subject=librarian_role,
    resource=Author_name,
    permission=perm_view
)

rule_faculty_author_name_view = PolicyRule(
    id="rule_faculty_author_name_view",
    name="FacultySeeAuthorName",
    effect=EffectType.ALLOW,
    subject=faculty_role,
    resource=Author_name,
    permission=perm_view
)

rule_student_author_name_view = PolicyRule(
    id="rule_student_author_name_view",
    name="StudentSeeAuthorName",
    effect=EffectType.ALLOW,
    subject=student_role,
    resource=Author_name,
    permission=perm_view
)

# --- Book_title ---
rule_librarian_book_title_view = PolicyRule(
    id="rule_librarian_book_title_view",
    name="LibrarianSeeBookTitle",
    effect=EffectType.ALLOW,
    subject=librarian_role,
    resource=Book_title,
    permission=perm_view
)

rule_faculty_book_title_view = PolicyRule(
    id="rule_faculty_book_title_view",
    name="FacultySeeBookTitle",
    effect=EffectType.ALLOW,
    subject=faculty_role,
    resource=Book_title,
    permission=perm_view
)

rule_student_book_title_view = PolicyRule(
    id="rule_student_book_title_view",
    name="StudentSeeBookTitle",
    effect=EffectType.ALLOW,
    subject=student_role,
    resource=Book_title,
    permission=perm_view
)

# --- Book_pages ---
rule_librarian_book_pages_view = PolicyRule(
    id="rule_librarian_book_pages_view",
    name="LibrarianSeeBookPages",
    effect=EffectType.ALLOW,
    subject=librarian_role,
    resource=Book_pages,
    permission=perm_view
)

rule_faculty_book_pages_view = PolicyRule(
    id="rule_faculty_book_pages_view",
    name="FacultySeeBookPages",
    effect=EffectType.ALLOW,
    subject=faculty_role,
    resource=Book_pages,
    permission=perm_view
)

rule_student_book_pages_hide = PolicyRule(
    id="rule_student_book_pages_hide",
    name="StudentNoBookPages",
    effect=EffectType.DENY,
    subject=student_role,
    resource=Book_pages,
    permission=perm_hide
)

# --- Book_release ---
rule_librarian_book_release_view = PolicyRule(
    id="rule_librarian_book_release_view",
    name="LibrarianSeeBookRelease",
    effect=EffectType.ALLOW,
    subject=librarian_role,
    resource=Book_release,
    permission=perm_view
)

rule_faculty_book_release_mask = PolicyRule(
    id="rule_faculty_book_release_mask",
    name="FacultyMaskedBookRelease",
    effect=EffectType.ALLOW,
    subject=faculty_role,
    resource=Book_release,
    permission=perm_mask
)

rule_student_book_release_hide = PolicyRule(
    id="rule_student_book_release_hide",
    name="StudentNoBookRelease",
    effect=EffectType.DENY,
    subject=student_role,
    resource=Book_release,
    permission=perm_hide
)

# --- Library_name ---
rule_librarian_library_name_view = PolicyRule(
    id="rule_librarian_library_name_view",
    name="LibrarianSeeLibraryName",
    effect=EffectType.ALLOW,
    subject=librarian_role,
    resource=Library_name,
    permission=perm_view
)

rule_faculty_library_name_view = PolicyRule(
    id="rule_faculty_library_name_view",
    name="FacultySeeLibraryName",
    effect=EffectType.ALLOW,
    subject=faculty_role,
    resource=Library_name,
    permission=perm_view
)

rule_student_library_name_view = PolicyRule(
    id="rule_student_library_name_view",
    name="StudentSeeLibraryName",
    effect=EffectType.ALLOW,
    subject=student_role,
    resource=Library_name,
    permission=perm_view
)

# --- Library_address ---
rule_librarian_library_address_view = PolicyRule(
    id="rule_librarian_library_address_view",
    name="LibrarianSeeLibraryAddress",
    effect=EffectType.ALLOW,
    subject=librarian_role,
    resource=Library_address,
    permission=perm_view
)

rule_faculty_library_address_mask = PolicyRule(
    id="rule_faculty_library_address_mask",
    name="FacultyMaskedLibraryAddress",
    effect=EffectType.ALLOW,
    subject=faculty_role,
    resource=Library_address,
    permission=perm_mask
)

rule_student_library_address_hide = PolicyRule(
    id="rule_student_library_address_hide",
    name="StudentNoLibraryAddress",
    effect=EffectType.DENY,
    subject=student_role,
    resource=Library_address,
    permission=perm_hide
)

############################
# Policy Definition
############################

library_policy = Policy(
    id="policy_library_access",
    name="LibraryAccessPolicy",
    priority=1
)

library_policy.rules = {

    # Screen policies
    rule_librarian_view_book_screen,
    rule_faculty_view_book_screen,
    rule_student_hide_book_screen,

    rule_librarian_view_author_screen,
    rule_faculty_view_author_screen,
    rule_student_view_author_screen,

    rule_librarian_view_library_screen,
    rule_faculty_view_library_screen,
    rule_student_hide_library_screen,

    # Button policies
    rule_librarian_edit_navigation,
    rule_faculty_edit_navigation,
    rule_student_hide_edit_navigation,

    rule_librarian_add_book,
    rule_faculty_add_book,
    rule_student_add_book,

    rule_librarian_delete_book,
    rule_faculty_delete_book,
    rule_student_delete_book,

    # Field policies - Author
    rule_librarian_email_view,
    rule_faculty_email_mask,
    rule_student_email_hide,

    rule_librarian_author_name_view,
    rule_faculty_author_name_view,
    rule_student_author_name_view,

    # Field policies - Book
    rule_librarian_book_title_view,
    rule_faculty_book_title_view,
    rule_student_book_title_view,

    rule_librarian_book_pages_view,
    rule_faculty_book_pages_view,
    rule_student_book_pages_hide,

    rule_librarian_book_release_view,
    rule_faculty_book_release_mask,
    rule_student_book_release_hide,

    # Field policies - Library
    rule_librarian_library_name_view,
    rule_faculty_library_name_view,
    rule_student_library_name_view,

    rule_librarian_library_address_view,
    rule_faculty_library_address_mask,
    rule_student_library_address_hide,

}

if __name__ == "__main__":
    print("Policy model loaded:", library_policy.name)
    for rule in library_policy.rules:
        print(f" - Rule: {rule.name}, Effect: {rule.effect}, Subject: {rule.subject.name}, "
              f"Resource: {rule.resource.name}, Permission: {rule.permission}")
