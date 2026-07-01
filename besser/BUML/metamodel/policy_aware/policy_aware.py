from __future__ import annotations

from enum import Enum
from typing import List, Optional

from besser.BUML.metamodel.structural import NamedElement
from besser.BUML.metamodel.gui import ViewElement
from besser.BUML.metamodel.ocl import OCLConstraint


class EffectType(Enum):
    """Determines the effect of a policy rule.

    Members:
        ALLOW: The rule grants the permission.
        DENY: The rule denies the permission.
    """

    ALLOW = "ALLOW"
    DENY = "DENY"





class PermissionType(Enum):
    """Defines the type of permission to grant or deny.

    Notes:
        These values are used by :class:`Permission` and interpreted by the
        policy evaluation/generation pipeline.
    """

    VIEW = "VIEW"
    HIDE = "HIDE"
    ENABLE = "ENABLE"
    DISABLE = "DISABLE"
    EDIT = "EDIT"
    EXECUTE = "EXECUTE"
    MASK = "MASK"
    CREATE = "CREATE"
    DELETE = "DELETE"





# Identifiable
class Identifiable():
    """Base class for identifiable elements in the policy model.

    Args:
        id (str): Unique identifier of the element.
        name (Optional[str]): Human-readable name for display purposes.
    """

    def __init__(self, id: str, name: Optional[str] = None):
        self.id: str = id
        self.name: Optional[str] = name

    @property
    def id(self) -> str:
        """Get the unique identifier for the element."""
        return self.__id

    @id.setter
    def id(self, id: str):
        """Set the unique identifier for the element. This should be immutable after creation to ensure consistent references.
        """
        self.__id = id

    @property
    def name(self) -> Optional[str]:
        """ The human-readable name for the element, used for display purposes. This is optional and can be set to None if not needed."""
        return self.__name

    @name.setter
    def name(self, name: Optional[str]):
        """Set the human-readable name for the element."""

        self.__name = name


    def __repr__(self):
        return f'Identifiable({self.id}, name="{self.name}")'


class Subject(Identifiable):
    """A subject is an entity that can be granted or denied permissions.

    Args:
        id (str): Unique identifier of the subject.
        name (str): Human-readable name of the subject.
    """

    def __init__(self, id: str, name: str):
        super().__init__(id, name)


    def __repr__(self):
        return f"Subject(id='{self.id}', name='{self.name}')"


class Role(Subject):
    """A role groups subjects and can be referenced by policies.

    Args:
        id (str): Unique identifier of the role.
        name (str): Human-readable role name.
    """

    def __init__(self, id: str, name: str):
        super().__init__(id, name)
        self.role_name: str = name


    def __repr__(self):
        return f"Role(id='{self.id}', role_name='{self.role_name}')"


class User(Subject):
    """Represents a user that can be evaluated in policies.

    Args:
        id (str): Unique identifier of the user.
        username (str): User name used for identification in evaluations.
    """

    def __init__(self, id: str, username: str):
        super().__init__(id, username)
        self.username: str = username

    @property
    def username(self) -> str:
        """The username of the user."""
        return self.__username

    @username.setter
    def username(self, username: str):
        self.__username = username

    def __repr__(self):
        return f"User(id='{self.id}', username='{self.username}')"






class PolicyRule(Identifiable):
    """A rule within a policy that ties subject, resource, permission and constraints.

    Args:
        id (str): Unique identifier of the rule.
        name (str): Human-readable name of the rule.
        effect (EffectType): Whether the permission is allowed or denied.
        subject (Subject): Subject (user/role) the rule applies to.
        resource (NamedElement): Named element the rule applies to.
        permission (PermissionType): Permission to evaluate for the resource.
        constraints (Optional[List[OCLConstraint]]): Optional constraint list (defaults to empty).
    """

    def __init__(
        self,
        id: str,
        name: str,
        effect: EffectType,
        subject: Subject,
        resource: NamedElement,
        permission: PermissionType,
        constraints: Optional[List[OCLConstraint]] = None,
    ):
        super().__init__(id, name)
        self.effect: EffectType = effect
        self.subject: Subject = subject
        self.resource: NamedElement = resource
        self.permission: PermissionType = permission
        self.constraints: List[OCLConstraint] = constraints if constraints is not None else []

    @property
    def effect(self) -> str:
        """The effect of the policy rule."""
        return self.__effect

    @effect.setter
    def effect(self, effect: EffectType):
        self.__effect = effect

    @property
    def subject(self) -> Subject:
        """The subject of the policy rule."""
        return self.__subject

    @subject.setter
    def subject(self, subject: Subject):
        self.__subject = subject

    @property
    def resource(self) -> NamedElement:
        """The resource of the policy rule."""
        return self.__resource

    @resource.setter
    def resource(self, resource: NamedElement):
        self.__resource = resource

    @property
    def permission(self) -> PermissionType:
        """The permission of the policy rule."""
        return self.__permission

    @permission.setter
    def permission(self, permission: PermissionType):
        self.__permission = permission

    @property
    def constraints(self) -> List[OCLConstraint]:
        """The constraints of the policy rule."""
        return self.__constraints

    @constraints.setter
    def constraints(self, constraints: List[OCLConstraint]):
        self.__constraints = constraints


    def add_constraint(self, constraint: OCLConstraint) -> PolicyRule:
        """Add a constraint to the policy rule."""
        self.constraints.append(constraint)
        return self


    def __repr__(self):
        return (
            f"PolicyRule(id='{self.id}', name='{self.name}', effect={self.effect}, subject={self.subject}, "
            f"resource={self.resource}, permission={self.permission}, constraints={self.constraints})"
        )


class Policy(Identifiable):
    """A policy is a collection of rules that evaluate access decisions.

    Args:
        id (str): Unique identifier of the policy.
        name (str): Human-readable name of the policy.
        priority (int): Priority used to order policy evaluation.
        rules (Optional[List[PolicyRule]]): Initial rules (defaults to empty).
    """

    def __init__(self, id: str, name: str, priority: int, rules: Optional[List[PolicyRule]] = None):
        super().__init__(id, name)
        self.priority: int = priority
        self.rules: List[PolicyRule] = rules if rules is not None else []

    @property
    def priority(self) -> int:
        """The priority of the policy."""
        return self.__priority

    @priority.setter
    def priority(self, priority: int):
        self.__priority = priority

    @property
    def rules(self) -> List[PolicyRule]:
        """The rules of the policy."""
        return self.__rules

    @rules.setter
    def rules(self, rules: List[PolicyRule]):
        self.__rules = rules

    def add_rule(self, rule: PolicyRule) -> Policy:
        """Add a rule to the policy."""
        self.rules.append(rule)
        return self

    def __repr__(self):
        return (
            f"Policy(id='{self.id}', name='{self.name}', priority={self.priority}, "
            f"rules={self.rules})"
        )
