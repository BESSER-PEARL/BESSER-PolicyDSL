from __future__ import annotations

from enum import Enum
from typing import List, Optional

from besser.BUML.metamodel.structural import NamedElement
from besser.BUML.metamodel.gui import ViewElement


class EffectType(Enum):
    """Determines the effect of a policy rule.

    Members:
        ALLOW: The rule grants the permission.
        DENY: The rule denies the permission.
    """

    ALLOW = "ALLOW"
    DENY = "DENY"


class ResourceType(Enum):
    """Defines the kind of GUI resource the policy can apply to.

    Members:
        VIEW: A view/container resource.
        COMPONENT: A UI component.
        ACTION: An executable UI action.
        DATA: A data binding/resource.
    """

    VIEW = "VIEW"
    COMPONENT = "COMPONENT"
    ACTION = "ACTION"
    DATA = "DATA"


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


class ConstraintType(Enum):
    """Represents the type of constraint used in attribute-based access control.

    Members:
        CONTEXT: Constraint evaluated over the execution context.
        STATE: Constraint evaluated over application/state variables.
        DATA: Constraint evaluated over data values.
    """

    CONTEXT = "CONTEXT"
    STATE = "STATE"
    DATA = "DATA"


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


class Resource(Identifiable):
    """A GUI resource that can be protected by a policy.

    Args:
        id (str): Unique identifier of the resource.
        name (str): Human-readable name of the resource.
        resource_type (ResourceType): Category of resource the policy applies to.
    """

    def __init__(self, id: str, name: str, resource_type: ResourceType):
        super().__init__(id, name)
        self.resource_type: ResourceType = resource_type

    @property
    def resource_type(self) -> ResourceType:
        """The type of the resource."""
        return self.__resource_type

    @resource_type.setter
    def resource_type(self, resource_type: ResourceType):
        self.__resource_type = resource_type

    def __repr__(self):
        return (
            f"Resource(id='{self.id}', name='{self.name}', "
            f"resource_type={self.resource_type})"
        )


class ViewContainer(Resource):
    """A container that groups UI components.

    Args:
        id (str): Unique identifier of the container.
        name (str): Human-readable name of the container.
        resource_type (ResourceType): Resource category. Defaults to :attr:`ResourceType.VIEW`.
    """

    def __init__(self, id: str, name: str, resource_type: ResourceType = ResourceType.VIEW):
        super().__init__(id, name, resource_type)

    def __repr__(self):
        return f"ViewContainer(id='{self.id}', name='{self.name}', resource_type={self.resource_type})"


class UIComponent(Resource):
    """A UI component that can be shown or hidden.

    Args:
        id (str): Unique identifier of the component.
        name (str): Human-readable name of the component.
        resource_type (ResourceType): Resource category. Defaults to :attr:`ResourceType.COMPONENT`.
    """

    def __init__(self, id: str, name: str, resource_type: ResourceType = ResourceType.COMPONENT):
        super().__init__(id, name, resource_type)

    def __repr__(self):
        return f"UIComponent(id='{self.id}', name='{self.name}', resource_type={self.resource_type})"


class Action(Resource):
    """Represents an actionable element in the UI.

    Args:
        id (str): Unique identifier of the action.
        name (str): Human-readable name of the action.
        resource_type (ResourceType): Resource category. Defaults to :attr:`ResourceType.ACTION`.
    """

    def __init__(self, id: str, name: str, resource_type: ResourceType = ResourceType.ACTION):
        super().__init__(id, name, resource_type)

    def __repr__(self):
        return f"Action(id='{self.id}', name='{self.name}', resource_type={self.resource_type})"


class DataBinding(Resource):
    """Represents a data binding resource that can be masked or edited.

    Args:
        id (str): Unique identifier of the data binding.
        name (str): Human-readable name of the data binding.
        resource_type (ResourceType): Resource category. Defaults to :attr:`ResourceType.DATA`.
    """

    def __init__(self, id: str, name: str, resource_type: ResourceType = ResourceType.DATA):
        super().__init__(id, name, resource_type)

    def __repr__(self):
        return f"DataBinding(id='{self.id}', name='{self.name}', resource_type={self.resource_type})"


class Permission():
    """Defines a permission evaluated by a policy rule.

    Args:
        permission_type (PermissionType): The permission to evaluate.
    """

    def __init__(self, permission_type: PermissionType):
        self.permission_type: PermissionType = permission_type

    @property
    def permission_type(self) -> PermissionType:
        """The type of the permission."""
        return self.__permission_type

    @permission_type.setter
    def permission_type(self, permission_type: PermissionType):
        self.__permission_type = permission_type

    def __repr__(self):
        return f"Permission(permission_type={self.permission_type})"


class Constraint():
    """Defines a constraint expression attached to a policy rule.

    Args:
        name (str): Constraint name/identifier.
        expression (str): Constraint expression (e.g., an ABAC predicate).
        constraint_type (ConstraintType): Category of constraint.
    """

    def __init__(self, name: str, expression: str, constraint_type: ConstraintType):
        self.name: str = name
        self.expression: str = expression
        self.constraint_type: ConstraintType = constraint_type

    @property
    def name(self) -> str:
        """The name of the constraint."""
        return self.__name

    @name.setter
    def name(self, name: str):
        self.__name = name

    @property
    def expression(self) -> str:
        """The expression of the constraint."""
        return self.__expression

    @expression.setter
    def expression(self, expression: str):
        self.__expression = expression

    @property
    def constraint_type(self) -> ConstraintType:
        """The type of the constraint."""
        return self.__constraint_type

    @constraint_type.setter
    def constraint_type(self, constraint_type: ConstraintType):
        self.__constraint_type = constraint_type

    def __repr__(self):
        return (
            f"Constraint(name='{self.name}', expression='{self.expression}', "
            f"constraint_type={self.constraint_type})"
        )


class PolicyRule(Identifiable):
    """A rule within a policy that ties subject, resource, permission and constraints.

    Args:
        id (str): Unique identifier of the rule.
        name (str): Human-readable name of the rule.
        effect (EffectType): Whether the permission is allowed or denied.
        subject (Subject): Subject (user/role) the rule applies to.
        resource (ViewElement): GUI element the rule applies to.
        permission (Permission): Permission to evaluate for the resource.
        constraints (Optional[List[Constraint]]): Optional constraint list (defaults to empty).
    """

    def __init__(
        self,
        id: str,
        name: str,
        effect: EffectType,
        subject: Subject,
        resource: ViewElement,
        permission: Permission,
        constraints: Optional[List[Constraint]] = None,
    ):
        super().__init__(id, name)
        self.effect: EffectType = effect
        self.subject: Subject = subject
        self.resource: ViewElement = resource
        self.permission: Permission = permission
        self.constraints: List[Constraint] = constraints if constraints is not None else []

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
    def resource(self) -> ViewElement:
        """The resource of the policy rule."""
        return self.__resource

    @resource.setter
    def resource(self, resource: ViewElement):
        self.__resource = resource

    @property
    def permission(self) -> Permission:
        """The permission of the policy rule."""
        return self.__permission

    @permission.setter
    def permission(self, permission: Permission):
        self.__permission = permission

    @property
    def constraints(self) -> List[Constraint]:
        """The constraints of the policy rule."""
        return self.__constraints

    @constraints.setter
    def constraints(self, constraints: List[Constraint]):
        self.__constraints = constraints


    def add_constraint(self, constraint: Constraint) -> PolicyRule:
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
