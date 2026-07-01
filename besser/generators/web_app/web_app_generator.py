import html
import sys
import os
import webbrowser
import cgi
import shutil
import tempfile
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
from pathlib import Path
from typing import Any, Callable, Optional
from urllib.parse import parse_qs

from jinja2 import Environment, FileSystemLoader
from besser.BUML.metamodel.gui import Button, ButtonActionType, ButtonType, GUIModel
from besser.BUML.metamodel.policy_aware import EffectType, PermissionType, Policy, PolicyRule
#agent_extnsion:
from besser.BUML.metamodel.policy_aware.agent_aware import AgentPolicyExtension
from besser.BUML.metamodel.structural import Class, DomainModel, Property
from besser.generators.backend import BackendGenerator
from besser.generators.agents.baf_generator import BAFGenerator
#agent_extnsion:
from besser.generators.json.agent_policy_extension_json_generator import AgentPolicyExtensionJSONGenerator
from besser.generators.json.gui_policy_json_generator import GUIPolicyJSONGenerator
from besser.generators.react import ReactGenerator
from besser.generators.web_app.llm_policy_adapter import LLMPolicyAdapter, OpenAICompatibleChatClient
#agent_extnsion:
from besser.generators.web_app.agent_aware_policy_extension import validate_agent_policy_extension
from besser.generators import GeneratorInterface
from besser.utilities.buml_code_builder.common import safe_var_name


CompletionFn = Callable[[str], str]


def agent_slug(name) -> str:
    """Canonical filesystem slug for an agent.

    Reused across the web-app generator (``agents/<slug>/`` directories,
    docker-compose build contexts) and the GitHub/Render deploy pipeline.
    Accepts either a string or an object exposing ``.name``.

    Filesystem paths, container names, and hostnames are conventionally
    lowercase. ``lowercase=True`` is currently ``safe_var_name``'s default,
    but we pass it explicitly here to document the requirement and to keep
    this slug stable if the default ever changes.
    """
    raw = getattr(name, "name", name) if not isinstance(name, str) else name
    return safe_var_name(raw, lowercase=True) if raw else "agent"


##############################
#   Web Application Generator
##############################
class WebAppGenerator(GeneratorInterface):
    """
    WebAppGenerator is responsible for generating a web application structure based on
    input B-UML and GUI models. It implements the GeneratorInterface and facilitates
    the creation of a web application.

    Args:
        model (DomainModel): The B-UML model representing the application's domain.
        gui_model (GUIModel): The GUI model instance containing necessary configurations.
        output_dir (str, optional): Directory where generated code will be saved. Defaults to None.
        agent_models (list, optional): List of agent models. Each agent is generated into
            ``agents/<name>/`` under the output directory.
        agent_configs (dict, optional): Mapping of ``agent.name`` -> config dict, passed
            per agent to the underlying :class:`BAFGenerator`.
        agent_model: **Deprecated.** Single-agent back-compat shim. Prefer ``agent_models``.
        agent_config: **Deprecated.** Single-agent back-compat shim. Prefer ``agent_configs``.
    """

    def __init__(
        self,
        model: DomainModel,
        gui_model: GUIModel,
        output_dir: str = None,
        agent_models=None,
        agent_configs=None,
        agent_model=None,
        agent_config=None,
        policy_model=None,
        gui_policy_model=None,
        #agent_extnsion is optional because the generator can still produce a valid app without it
        agent_policy_extension: AgentPolicyExtension = None,
    ):

        super().__init__(model, output_dir)
        self.gui_model = gui_model
        self._policy_model = policy_model
        self._gui_policy_model = gui_policy_model
        #agent_extnsion
        self._agent_policy_extension = agent_policy_extension
        if agent_model is not None and not agent_models:
            agent_models = [agent_model]
        if agent_config is not None and not agent_configs:
            name = getattr(agent_model, "name", "agent") if agent_model is not None else "agent"
            agent_configs = {name: agent_config}
        self.agent_models = list(agent_models or [])
        self.agent_configs = dict(agent_configs or {})
        # Jinja environment configuration
        templates_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates")
        self.env = Environment(loader=FileSystemLoader(templates_path), trim_blocks=True,
                               lstrip_blocks=True, extensions=['jinja2.ext.do'])
        self.env.filters['agent_slug'] = agent_slug

    @property
    def agent_model(self):
        """Deprecated: returns the first agent model, if any."""
        return self.agent_models[0] if self.agent_models else None

    @property
    def agent_config(self):
        """Deprecated: returns the config of the first agent, if any."""
        if not self.agent_models:
            return None
        return self.agent_configs.get(getattr(self.agent_models[0], "name", None))

    def generate(self):
        """
        Generates web application code based on the provided B-UML and GUI models.
        If any agent models are provided, also generates agent code (one per agent).

        Returns:
            None, but store the generated code in the specified output directory.
        """
        self._generate_frontend(self.env)
        self._generate_backend(self.env)
        #agent_extnsion
        self._generate_agent_policy_extension()
        if self.agent_models:
            self._generate_agent(self.env)
        self._generate_docker_files(self.env)
    #agent_extnsion
    def _generate_agent_policy_extension(self):
        if self._agent_policy_extension is None:
            return

        issues = validate_agent_policy_extension(self._agent_policy_extension)
        errors = [issue for issue in issues if issue.get("level") == "ERROR"]
        if errors:
            details = "\n".join(f"[{issue['code']}] {issue['message']}" for issue in errors)
            raise RuntimeError(f"Agent-aware policy extension validation failed:\n{details}")

        backend_dir = self.build_generation_path("backend")
        frontend_public_dir = self.build_generation_path(os.path.join("frontend", "public"))
        AgentPolicyExtensionJSONGenerator(self._agent_policy_extension, output_dir=backend_dir).generate()
        AgentPolicyExtensionJSONGenerator(self._agent_policy_extension, output_dir=frontend_public_dir).generate()

    @staticmethod
    def _load_variable_from_python_file(file_path: str, variable_name: str):
        """Import a Python file by path and return the requested exported variable."""
        resolved_path = Path(file_path).expanduser().resolve()
        if not resolved_path.is_file():
            raise FileNotFoundError(f"Model file not found: {resolved_path}")

        module_name = f"wizard_model_{resolved_path.stem}_{abs(hash(str(resolved_path)))}"
        module_dir = str(resolved_path.parent)
        added_to_sys_path = False
        if module_dir not in sys.path:
            sys.path.insert(0, module_dir)
            added_to_sys_path = True

        try:
            spec = importlib.util.spec_from_file_location(module_name, resolved_path)
            if spec is None or spec.loader is None:
                raise ImportError(f"Unable to load Python module from: {resolved_path}")

            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        finally:
            if added_to_sys_path:
                try:
                    sys.path.remove(module_dir)
                except ValueError:
                    pass

        if not hasattr(module, variable_name):
            raise AttributeError(
                f"Variable '{variable_name}' was not found in model file: {resolved_path}"
            )
        return getattr(module, variable_name)

    @staticmethod
    def _store_uploaded_model_file(upload_field, temp_dir: str, label: str) -> str:
        """Persist an uploaded model file to a temporary directory and return its path."""
        filename = os.path.basename(upload_field.filename or "")
        if not filename:
            raise RuntimeError(f"{label} upload is missing a filename.")
        if not filename.lower().endswith(".py"):
            raise RuntimeError(f"{label} must be a Python .py file.")

        target_path = os.path.join(temp_dir, filename)
        with open(target_path, "wb") as target_file:
            shutil.copyfileobj(upload_field.file, target_file)
        return target_path

    @staticmethod
    def _build_llm_completion(
        api_key: str,
        llm_model: str,
        base_url: str,
        completion_fn: Optional[CompletionFn] = None,
    ) -> CompletionFn:
        """Build the completion function used by the LLM policy adapter."""
        if completion_fn is not None:
            return completion_fn
        if not api_key:
            raise RuntimeError(
                "OPENAI_API_KEY is empty. Provide it in the wizard or export it before generation."
            )
        return OpenAICompatibleChatClient(
            api_key=api_key,
            model=llm_model,
            base_url=base_url,
        )

    @staticmethod
    def _policy_slug(value: str) -> str:
        return safe_var_name(value, lowercase=True) if value else "generated"

    @classmethod
    def _domain_class_map(cls, domain_model: Optional[DomainModel]) -> dict[str, Class]:
        classes: dict[str, Class] = {}
        if domain_model is None:
            return classes
        for item in getattr(domain_model, "types", []) or []:
            if isinstance(item, Class):
                classes[cls._policy_slug(item.name)] = item
        return classes

    @classmethod
    def _domain_property_map(cls, domain_model: Optional[DomainModel]) -> dict[str, Property]:
        properties: dict[str, Property] = {}
        for class_obj in cls._domain_class_map(domain_model).values():
            for attr in getattr(class_obj, "attributes", []) or []:
                attr.owner = class_obj
                properties[f"{cls._policy_slug(class_obj.name)}.{cls._policy_slug(attr.name)}"] = attr
        return properties

    @classmethod
    def _gui_screen_map(cls, gui_model: Optional[GUIModel]) -> dict[str, Any]:
        screens: dict[str, Any] = {}
        if gui_model is None:
            return screens
        for module in getattr(gui_model, "modules", []) or []:
            for screen in getattr(module, "screens", []) or []:
                screens[cls._policy_slug(screen.name)] = screen
        return screens

    @classmethod
    def _make_gui_button(cls, entity_name: str, action_name: str) -> Button:
        action_labels = {
            "create": ("Add", ButtonActionType.Add, f"{entity_name}AddButton"),
            "edit": ("Edit", ButtonActionType.Navigate, f"{entity_name}EditButton"),
            "delete": ("Delete", ButtonActionType.Navigate, f"{entity_name}DeleteButton"),
        }
        label, action_type, button_name = action_labels[action_name]
        return Button(
            name=button_name,
            description=f"Generated {action_name} button for {entity_name}",
            label=label,
            buttonType=ButtonType.CustomizableButton,
            actionType=action_type,
        )

    @classmethod
    def _synthesize_gui_policy_from_backend_policy(
        cls,
        backend_policy: Optional[Policy],
        domain_model: Optional[DomainModel],
        gui_model: Optional[GUIModel],
    ) -> Optional[Policy]:
        if backend_policy is None:
            return None

        class_map = cls._domain_class_map(domain_model)
        property_map = cls._domain_property_map(domain_model)
        screen_map = cls._gui_screen_map(gui_model)
        button_cache: dict[str, Button] = {}
        gui_rules: list[PolicyRule] = []
        rule_keys: set[tuple[str, str, str, str, str]] = set()

        perm_view = PermissionType.VIEW
        perm_enable = PermissionType.ENABLE
        perm_disable = PermissionType.DISABLE
        perm_hide = PermissionType.HIDE

        field_allow_map: dict[tuple[str, str], set[str]] = {}
        field_scope_map: dict[tuple[str, str], set[str]] = {}
        field_deny_map: dict[tuple[str, str], set[str]] = {}

        def add_gui_rule(*, rule_id: str, rule_name: str, subject, resource, permission, effect) -> None:
            resource_name = getattr(resource, "name", getattr(resource, "id", str(resource)))
            key = (
                getattr(subject, "id", ""),
                str(resource_name),
                permission.name,
                effect.name,
                rule_id,
            )
            if key in rule_keys:
                return
            rule_keys.add(key)
            gui_rules.append(
                PolicyRule(
                    id=rule_id,
                    name=rule_name,
                    effect=effect,
                    subject=subject,
                    resource=resource,
                    permission=permission,
                )
            )

        rules = getattr(backend_policy, "rules", []) or []
        if isinstance(rules, set):
            rules = sorted(rules, key=lambda rule: getattr(rule, "id", ""))

        for backend_rule in rules:
            subject = getattr(backend_rule, "subject", None)
            if subject is None:
                continue
            permission_type = getattr(backend_rule, "permission", None)
            effect = getattr(backend_rule, "effect", None)
            resource = getattr(backend_rule, "resource", None)
            role_entity_key = None

            if isinstance(resource, (list, tuple, set)):
                for field in resource:
                    if not isinstance(field, Property) or not getattr(field, "owner", None):
                        continue
                    entity_slug = cls._policy_slug(field.owner.name)
                    field_slug = cls._policy_slug(field.name)
                    role_entity_key = (subject.id, entity_slug)
                    field_scope_map.setdefault(role_entity_key, set()).add(field_slug)
                    if permission_type == PermissionType.VIEW:
                        if effect == EffectType.ALLOW:
                            field_allow_map.setdefault(role_entity_key, set()).add(field_slug)
                        elif effect == EffectType.DENY:
                            field_deny_map.setdefault(role_entity_key, set()).add(field_slug)
                continue

            if isinstance(resource, Property) and getattr(resource, "owner", None):
                entity_slug = cls._policy_slug(resource.owner.name)
                field_slug = cls._policy_slug(resource.name)
                role_entity_key = (subject.id, entity_slug)
                field_scope_map.setdefault(role_entity_key, set()).add(field_slug)
                if permission_type == PermissionType.VIEW:
                    if effect == EffectType.ALLOW:
                        field_allow_map.setdefault(role_entity_key, set()).add(field_slug)
                    elif effect == EffectType.DENY:
                        field_deny_map.setdefault(role_entity_key, set()).add(field_slug)
                continue

            # The metamodel no longer defines a Resource class; entity-level
            # backend resources are now lightweight objects carrying a stable
            # id (e.g. "book_list_view" / "book_edit_action"). Anything without
            # such an id (already handled fields/lists above) is skipped.
            resource_id = str(getattr(resource, "id", "") or "")
            if not resource_id:
                continue
            entity_name = getattr(resource, "name", None) or resource_id.split("_", 1)[0].title()
            entity_slug = cls._policy_slug(entity_name)
            screen_resource = screen_map.get(entity_slug) or class_map.get(entity_slug)

            if permission_type == PermissionType.VIEW and resource_id.endswith("_list_view") and screen_resource is not None:
                if effect == EffectType.ALLOW:
                    add_gui_rule(
                        rule_id=f"gui_from_backend_{backend_rule.id}",
                        rule_name=f"Gui{backend_rule.name}",
                        subject=subject,
                        resource=screen_resource,
                        permission=perm_view,
                        effect=EffectType.ALLOW,
                    )
                elif effect == EffectType.DENY:
                    add_gui_rule(
                        rule_id=f"gui_from_backend_{backend_rule.id}",
                        rule_name=f"Gui{backend_rule.name}",
                        subject=subject,
                        resource=screen_resource,
                        permission=perm_hide,
                        effect=EffectType.DENY,
                    )
                continue

            action_map = {
                PermissionType.CREATE: "create",
                PermissionType.EDIT: "edit",
                PermissionType.DELETE: "delete",
            }
            action_name = action_map.get(permission_type)
            if action_name and resource_id.endswith(f"_{action_name}_action"):
                button_key = f"{entity_slug}:{action_name}"
                if button_key not in button_cache:
                    button_cache[button_key] = cls._make_gui_button(entity_name, action_name)
                add_gui_rule(
                    rule_id=f"gui_from_backend_{backend_rule.id}",
                    rule_name=f"Gui{backend_rule.name}",
                    subject=subject,
                    resource=button_cache[button_key],
                    permission=perm_enable if effect == EffectType.ALLOW else perm_disable,
                    effect=EffectType.ALLOW if effect == EffectType.ALLOW else EffectType.DENY,
                )

        for (role_id, entity_slug), visible_fields in field_allow_map.items():
            entity = class_map.get(entity_slug)
            if entity is None:
                continue
            subject = next(
                (rule.subject for rule in gui_rules if getattr(rule.subject, "id", None) == role_id),
                None,
            )
            if subject is None:
                subject = next(
                    (rule.subject for rule in rules if getattr(getattr(rule, "subject", None), "id", None) == role_id),
                    None,
                )
            if subject is None:
                continue

            for attr in getattr(entity, "attributes", []) or []:
                attr.owner = entity
                field_slug = cls._policy_slug(attr.name)
                field_key = f"{entity_slug}.{field_slug}"
                property_resource = property_map.get(field_key)
                if property_resource is None:
                    continue
                if field_slug in visible_fields:
                    add_gui_rule(
                        rule_id=f"gui_field_view_{role_id}_{entity_slug}_{field_slug}",
                        rule_name=f"{subject.name}CanView{entity.name}{attr.name.title()}",
                        subject=subject,
                        resource=property_resource,
                        permission=perm_view,
                        effect=EffectType.ALLOW,
                    )
                elif field_slug in field_scope_map.get((role_id, entity_slug), set()) or visible_fields:
                    add_gui_rule(
                        rule_id=f"gui_field_hide_{role_id}_{entity_slug}_{field_slug}",
                        rule_name=f"{subject.name}CannotView{entity.name}{attr.name.title()}",
                        subject=subject,
                        resource=property_resource,
                        permission=perm_hide,
                        effect=EffectType.DENY,
                    )

        for (role_id, entity_slug), denied_fields in field_deny_map.items():
            subject = next(
                (rule.subject for rule in rules if getattr(getattr(rule, "subject", None), "id", None) == role_id),
                None,
            )
            entity = class_map.get(entity_slug)
            if subject is None or entity is None:
                continue
            for field_slug in denied_fields:
                property_resource = property_map.get(f"{entity_slug}.{field_slug}")
                if property_resource is None:
                    continue
                add_gui_rule(
                    rule_id=f"gui_field_hide_{role_id}_{entity_slug}_{field_slug}",
                    rule_name=f"{subject.name}CannotView{entity.name}{property_resource.name.title()}",
                    subject=subject,
                    resource=property_resource,
                    permission=perm_hide,
                    effect=EffectType.DENY,
                )

        if not gui_rules:
            return None

        return Policy(
            id=f"policy_{cls._policy_slug(backend_policy.name)}_gui",
            name=f"{backend_policy.name}GUIFallback",
            priority=getattr(backend_policy, "priority", 1),
            rules=gui_rules,
        )

    @classmethod
    def generate_from_policy_descriptions(
        cls,
        *,
        model: DomainModel,
        gui_model: GUIModel,
        output_dir: str,
        backend_policy_description: str = "",
        gui_policy_description: str = "",
        api_key: str = "",
        llm_model: str = "gpt-4.1-mini",
        base_url: str = "https://api.openai.com/v1/chat/completions",
        completion_fn: Optional[CompletionFn] = None,
        backend_completion_fn: Optional[CompletionFn] = None,
        gui_completion_fn: Optional[CompletionFn] = None,
        agent_models=None,
        agent_configs=None,
        agent_model=None,
        agent_config=None,
        #agent_extnsion: is optional because the generator can still produce a valid app without it
        agent_policy_extension: AgentPolicyExtension = None,
    ) -> dict[str, Any]:
        """Run the full NL -> policy model -> validation -> app generation flow."""
        adapter = LLMPolicyAdapter()
        backend_policy = None
        gui_policy = None

        use_shared_completion = (
            completion_fn is not None
            or bool(backend_policy_description.strip())
            or bool(gui_policy_description.strip())
        )
        shared_completion = None
        if use_shared_completion:
            shared_completion = cls._build_llm_completion(
                api_key,
                llm_model,
                base_url,
                completion_fn=completion_fn,
            )

        if backend_policy_description.strip():
            backend_completion = backend_completion_fn or shared_completion
            if backend_completion is None:
                raise RuntimeError("A backend completion function or API configuration is required.")
            backend_policy, _issues = adapter.validated_backend_policy_model_from_nl(
                policy_description=backend_policy_description.strip(),
                domain_model=model,
                completion_fn=backend_completion,
                policy_name="BackendPolicyFromNL",
            )

        if gui_policy_description.strip():
            gui_completion = gui_completion_fn or shared_completion
            if gui_completion is None:
                raise RuntimeError("A GUI completion function or API configuration is required.")
            gui_policy, _issues = adapter.validated_gui_policy_model_from_nl(
                policy_description=gui_policy_description.strip(),
                gui_model=gui_model,
                domain_model=model,
                completion_fn=gui_completion,
                policy_name="GuiPolicyFromNL",
            )

        if gui_policy is None and backend_policy is not None:
            gui_policy = cls._synthesize_gui_policy_from_backend_policy(
                backend_policy,
                model,
                gui_model,
            )

        generator = cls(
            model=model,
            gui_model=gui_model,
            output_dir=output_dir,
            agent_models=agent_models,
            agent_configs=agent_configs,
            agent_model=agent_model,
            agent_config=agent_config,
            policy_model=backend_policy,
            gui_policy_model=gui_policy,
            #agent_extnsion:
            agent_policy_extension=agent_policy_extension,
        )
        generator.generate()
        return {
            "output_dir": str(Path(output_dir).resolve()),
            "backend_policy_path": str(Path(output_dir, "backend", "policies.json").resolve()),
            "gui_policy_path": str(Path(output_dir, "frontend", "public", "gui_policies.json").resolve()),
            #agent_extnsion:
            "agent_policy_extension_path": str(Path(output_dir, "backend", "agent_policy_extension.json").resolve()),
            "backend_rule_count": len(backend_policy.rules) if backend_policy is not None else 0,
            "gui_rule_count": len(gui_policy.rules) if gui_policy is not None else 0,
            "backend_policy_generated": backend_policy is not None,
            "gui_policy_generated": gui_policy is not None,
            #agent_extnsion:
            "agent_policy_extension_generated": agent_policy_extension is not None,
        }

    @classmethod
    def generate_from_model_files_and_policy_descriptions(
        cls,
        *,
        domain_model_file: str,
        gui_model_file: str,
        output_dir: str,
        backend_policy_description: str = "",
        gui_policy_description: str = "",
        api_key: str = "",
        llm_model: str = "gpt-4.1-mini",
        base_url: str = "https://api.openai.com/v1/chat/completions",
        domain_model_var: str = "domain_model",
        gui_model_var: str = "gui_model",
        completion_fn: Optional[CompletionFn] = None,
        backend_completion_fn: Optional[CompletionFn] = None,
        gui_completion_fn: Optional[CompletionFn] = None,
        agent_models=None,
        agent_configs=None,
        agent_model=None,
        agent_config=None,
        #agent_extnsion:
        agent_policy_extension: AgentPolicyExtension = None,
    ) -> dict[str, Any]:
        """Load the models from Python files, then run the NL-policy pipeline."""
        model = cls._load_variable_from_python_file(domain_model_file, domain_model_var)
        gui_model = cls._load_variable_from_python_file(gui_model_file, gui_model_var)
        return cls.generate_from_policy_descriptions(
            model=model,
            gui_model=gui_model,
            output_dir=output_dir,
            backend_policy_description=backend_policy_description,
            gui_policy_description=gui_policy_description,
            api_key=api_key,
            llm_model=llm_model,
            base_url=base_url,
            completion_fn=completion_fn,
            backend_completion_fn=backend_completion_fn,
            gui_completion_fn=gui_completion_fn,
            agent_models=agent_models,
            agent_configs=agent_configs,
            agent_model=agent_model,
            agent_config=agent_config,
            #agent_extnsion:
            agent_policy_extension=agent_policy_extension,
        )

    @staticmethod
    def _render_policy_wizard_page(
        values: dict[str, str],
        *,
        result: Optional[dict[str, Any]] = None,
        error: Optional[str] = None,
        title: str,
        heading: str,
        lead: str,
        include_backend_policy: bool,
        include_model_file_inputs: bool,
    ) -> str:
        """Render the policy-input wizard page hosted by the generator."""
        success_html = ""
        if result is not None:
            success_html = (
                "<section class='panel success'>"
                "<h2>Generation finished</h2>"
                f"<p>The app was generated into <code>{html.escape(result['output_dir'])}</code>.</p>"
                "</section>"
            )

        error_html = ""
        if error:
            error_html = (
                "<section class='panel error'>"
                "<h2>Generation failed</h2>"
                f"<pre>{html.escape(error)}</pre>"
                "</section>"
            )

        def field(name: str) -> str:
            return html.escape(values.get(name, ""))

        def path_hint(name: str) -> str:
            hint_value = values.get(name, "").strip()
            if not hint_value:
                return ""
            return (
                "<div class='upload-hint'>"
                "</div>"
            )

        backend_block = ""
        model_file_block = ""
        pipeline_label = "NL description -&gt; policy model via LLM -&gt; validation -&gt; JSON generation -&gt; app generation"
        if include_backend_policy:
            backend_block = (
                "<div>"
                "<label for='backend_policy_description'>Backend policy description</label>"
                f"<textarea id='backend_policy_description' name='backend_policy_description'>{field('backend_policy_description')}</textarea>"
                "</div>"
            )
        else:
            pipeline_label = "GUI NL description -&gt; GUI policy model via LLM -&gt; validation -&gt; JSON generation -&gt; app generation"

        if include_model_file_inputs:
            model_file_block = (
                "<div class='row top-grid'>"
                "<div>"
                "<label for='domain_model_file'>Domain model file</label>"
                "<label class='upload-card' for='domain_model_upload'>"
                "<input id='domain_model_upload' name='domain_model_upload' type='file' accept='.py'>"
                "<span class='upload-icon'>Upload</span>"
                "<span class='upload-title'>Drop the domain model here or click to browse</span>"
                "<span class='upload-subtitle'>Supported format: .py</span>"
                "<span class='upload-filename' id='domain_model_upload_name'>No file selected</span>"
                "</label>"
                f"{path_hint('domain_model_file')}"
                "</div>"
                "<div>"
                "<label for='gui_model_file'>GUI model file</label>"
                "<label class='upload-card' for='gui_model_upload'>"
                "<input id='gui_model_upload' name='gui_model_upload' type='file' accept='.py'>"
                "<span class='upload-icon'>Upload</span>"
                "<span class='upload-title'>Drop the GUI model here or click to browse</span>"
                "<span class='upload-subtitle'>Supported format: .py</span>"
                "<span class='upload-filename' id='gui_model_upload_name'>No file selected</span>"
                "</label>"
                f"{path_hint('gui_model_file')}"
                "</div>"
                "<div>"
                "<label for='api_key'>OpenAI API key</label>"
                f"<input id='api_key' name='api_key' type='password' value='{field('api_key')}' required>"
                "</div>"
                "<div>"
                "<label for='output_dir'>Output directory</label>"
                f"<input id='output_dir' name='output_dir' value='{field('output_dir')}' required>"
                "</div>"
                "</div>"
            )

        return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(title)}</title>
  <style>
    :root {{
      color-scheme: light;
            --bg: #eef5f3;
            --panel: #fbfffd;
            --ink: #17211d;
            --muted: #5c6c66;
            --line: #c8d9d2;
            --accent: #0f766e;
            --accent-dark: #0b5b55;
            --success: #e5f6ef;
            --success-line: #9dcfb9;
            --error: #fbeceb;
            --error-line: #d39b96;
            --upload-bg: #f5fbf9;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
            font-family: "Segoe UI", Tahoma, sans-serif;
      color: var(--ink);
      background:
                radial-gradient(circle at top left, rgba(15, 118, 110, 0.12), transparent 30%),
                linear-gradient(135deg, #eef5f3 0%, #ddebe6 100%);
    }}
        main {{ max-width: 1100px; margin: 0 auto; padding: 40px 22px 56px; }}
        .hero {{ margin-bottom: 28px; }}
        h1 {{ margin: 0 0 10px; font-size: 2.45rem; line-height: 1.02; letter-spacing: -0.03em; }}
        .lead {{ margin: 0; max-width: 780px; color: var(--muted); font-size: 1.04rem; line-height: 1.6; }}
    .panel {{
            background: rgba(251, 255, 253, 0.96);
      border: 1px solid var(--line);
            border-radius: 22px;
            padding: 24px;
            box-shadow: 0 24px 60px rgba(23, 33, 29, 0.08);
      margin-bottom: 18px;
    }}
    .success {{ background: var(--success); border-color: var(--success-line); }}
    .error {{ background: var(--error); border-color: var(--error-line); }}
    form {{ display: grid; gap: 18px; }}
        .row {{ display: grid; gap: 16px; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); }}
        .top-grid {{ margin-bottom: 4px; }}
        label {{ display: block; font-weight: 700; margin-bottom: 8px; font-size: 0.95rem; }}
    .hint {{ margin-top: 6px; color: var(--muted); font-size: 0.92rem; }}
    input, textarea {{
      width: 100%;
      border: 1px solid var(--line);
            border-radius: 14px;
            padding: 13px 15px;
      font: inherit;
      color: var(--ink);
            background: #ffffff;
    }}
        input:focus, textarea:focus {{ outline: 2px solid rgba(15, 118, 110, 0.18); border-color: var(--accent); }}
        textarea {{ min-height: 220px; resize: vertical; }}
        code, pre {{ font-family: Consolas, "Courier New", monospace; }}
    pre {{ white-space: pre-wrap; margin: 0; }}
        .upload-card {{
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            gap: 6px;
            min-height: 170px;
            padding: 20px;
            border: 2px dashed #c8dfe2;
            border-radius: 18px;
            background: linear-gradient(180deg, #ffffff 0%, var(--upload-bg) 100%);
            color: var(--muted);
            text-align: center;
            cursor: pointer;
            transition: border-color 0.2s ease, transform 0.2s ease, box-shadow 0.2s ease;
        }}
        .upload-card:hover {{ border-color: var(--accent); transform: translateY(-1px); box-shadow: 0 14px 30px rgba(15, 118, 110, 0.08); }}
        .upload-card.drag {{ border-color: var(--accent); background: #effaf7; }}
        .upload-card input[type='file'] {{ display: none; }}
        .upload-icon {{
            display: inline-flex;
            align-items: center;
            justify-content: center;
            min-width: 64px;
            padding: 8px 14px;
            border-radius: 999px;
            background: rgba(15, 118, 110, 0.1);
            color: var(--accent);
            font-size: 0.83rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.05em;
        }}
        .upload-title {{ color: var(--ink); font-weight: 700; font-size: 1rem; }}
        .upload-subtitle {{ color: var(--muted); font-size: 0.92rem; }}
        .upload-filename {{ color: var(--accent-dark); font-size: 0.9rem; font-weight: 600; }}
        .upload-hint {{ margin-top: 8px; color: var(--muted); font-size: 0.84rem; line-height: 1.45; }}
    .actions {{ display: flex; justify-content: space-between; gap: 14px; align-items: center; flex-wrap: wrap; }}
    .meta {{ color: var(--muted); font-size: 0.95rem; }}
    button {{
      border: 0;
      border-radius: 999px;
            padding: 14px 24px;
      font: inherit;
      font-weight: 700;
      background: var(--accent);
            color: #f7fffc;
      cursor: pointer;
            box-shadow: 0 12px 28px rgba(15, 118, 110, 0.22);
    }}
    button:hover {{ background: var(--accent-dark); }}
  </style>
</head>
<body>
  <main>
    <section class="hero">
      <h1>{html.escape(heading)}</h1>
      <p class="lead">{html.escape(lead)}</p>
    </section>
    {success_html}
    {error_html}
    <section class="panel">
            <form method="post" action="/generate" enctype="multipart/form-data">
                {model_file_block}
                                <div class="hint">Provide at least one policy description: backend, GUI, or both.</div>
        <div class="row">
          {backend_block}
          <div>
            <label for="gui_policy_description">GUI policy description</label>
            <textarea id="gui_policy_description" name="gui_policy_description">{field('gui_policy_description')}</textarea>
          </div>
        </div>
        <div class="actions">
          <p class="meta">Pipeline: {pipeline_label}</p>
          <button type="submit">Generate App</button>
        </div>
      </form>
    </section>
  </main>
    <script>
        const bindUploadCard = (inputId, outputId) => {{
            const input = document.getElementById(inputId);
            const output = document.getElementById(outputId);
            if (!input || !output) return;
            const card = input.closest('.upload-card');
            input.addEventListener('change', () => {{
                output.textContent = input.files && input.files.length ? input.files[0].name : 'No file selected';
            }});
            ['dragenter', 'dragover'].forEach((eventName) => {{
                card.addEventListener(eventName, (event) => {{
                    event.preventDefault();
                    card.classList.add('drag');
                }});
            }});
            ['dragleave', 'drop'].forEach((eventName) => {{
                card.addEventListener(eventName, (event) => {{
                    event.preventDefault();
                    card.classList.remove('drag');
                }});
            }});
        }};
        bindUploadCard('domain_model_upload', 'domain_model_upload_name');
        bindUploadCard('gui_model_upload', 'gui_model_upload_name');
    </script>
</body>
</html>"""

    @classmethod
    def run_policy_input_wizard(
        cls,
        *,
        model: DomainModel,
        gui_model: GUIModel,
        output_dir: str,
        default_domain_model_file: str = "",
        default_gui_model_file: str = "",
        domain_model_var: str = "domain_model",
        gui_model_var: str = "gui_model",
        default_backend_description: str = "",
        default_gui_description: str = "",
        default_api_key: str = "",
        llm_model: str = "gpt-4.1-mini",
        base_url: str = "https://api.openai.com/v1/chat/completions",
        completion_fn: Optional[CompletionFn] = None,
        backend_completion_fn: Optional[CompletionFn] = None,
        gui_completion_fn: Optional[CompletionFn] = None,
        agent_models=None,
        agent_configs=None,
        agent_model=None,
        agent_config=None,
        include_backend_policy: bool = True,
        title: str = "BESSER Policy Pipeline Wizard",
        heading: str = "PolicyML App Generation Wizard",
        lead: str = "",
        host: str = "127.0.0.1",
        port: int = 8765,
        include_model_file_inputs: bool = False,
    ) -> None:
        """Serve the generator-hosted policy-input wizard and run generation from it."""
        defaults = {
            "domain_model_file": default_domain_model_file,
            "gui_model_file": default_gui_model_file,
            "domain_model_file_label": Path(default_domain_model_file).name if default_domain_model_file else "",
            "gui_model_file_label": Path(default_gui_model_file).name if default_gui_model_file else "",
            "api_key": default_api_key,
            "llm_model": llm_model,
            "base_url": base_url,
            "output_dir": output_dir,
            "backend_policy_description": default_backend_description,
            "gui_policy_description": default_gui_description,
        }

        class PipelineWizardHandler(BaseHTTPRequestHandler):
            def _write_html(self, body: str, status: HTTPStatus = HTTPStatus.OK) -> None:
                payload = body.encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def do_GET(self):  # noqa: N802
                if self.path not in {"/", "/index.html"}:
                    self.send_error(HTTPStatus.NOT_FOUND)
                    return
                self._write_html(
                    cls._render_policy_wizard_page(
                        defaults,
                        title=title,
                        heading=heading,
                        lead=lead,
                        include_backend_policy=include_backend_policy,
                        include_model_file_inputs=include_model_file_inputs,
                    )
                )

            def do_POST(self):  # noqa: N802
                if self.path != "/generate":
                    self.send_error(HTTPStatus.NOT_FOUND)
                    return

                content_type = self.headers.get("Content-Type", "")
                if content_type.startswith("multipart/form-data"):
                    form = cgi.FieldStorage(
                        fp=self.rfile,
                        headers=self.headers,
                        environ={
                            "REQUEST_METHOD": "POST",
                            "CONTENT_TYPE": content_type,
                        },
                    )

                    def text_value(name: str, default: str = "") -> str:
                        field = form[name] if name in form else None
                        if field is None:
                            return default
                        if isinstance(field, list):
                            field = field[0]
                        return field.value if getattr(field, "value", None) is not None else default

                    domain_upload = form["domain_model_upload"] if "domain_model_upload" in form else None
                    gui_upload = form["gui_model_upload"] if "gui_model_upload" in form else None
                else:
                    content_length = int(self.headers.get("Content-Length", "0"))
                    raw_body = self.rfile.read(content_length).decode("utf-8")
                    parsed_form = parse_qs(raw_body, keep_blank_values=True)

                    def text_value(name: str, default: str = "") -> str:
                        return parsed_form.get(name, [default])[0]

                    domain_upload = None
                    gui_upload = None

                values = {
                    "domain_model_file": text_value("domain_model_file", default_domain_model_file),
                    "gui_model_file": text_value("gui_model_file", default_gui_model_file),
                    "domain_model_file_label": Path(default_domain_model_file).name if default_domain_model_file else "",
                    "gui_model_file_label": Path(default_gui_model_file).name if default_gui_model_file else "",
                    "api_key": text_value("api_key", ""),
                    "llm_model": text_value("llm_model", llm_model),
                    "base_url": text_value("base_url", base_url),
                    "output_dir": text_value("output_dir", output_dir),
                    "backend_policy_description": text_value("backend_policy_description", default_backend_description),
                    "gui_policy_description": text_value("gui_policy_description", default_gui_description),
                }
                if not include_backend_policy:
                    values["backend_policy_description"] = ""

                try:
                    if not values["backend_policy_description"].strip() and not values["gui_policy_description"].strip():
                        raise RuntimeError(
                            "Provide at least one policy description: backend, GUI, or both."
                        )

                    if include_model_file_inputs:
                        with tempfile.TemporaryDirectory(prefix="besser_policy_wizard_") as temp_dir:
                            domain_model_path = values["domain_model_file"]
                            gui_model_path = values["gui_model_file"]
                            if domain_upload is not None and getattr(domain_upload, "filename", ""):
                                domain_model_path = cls._store_uploaded_model_file(
                                    domain_upload,
                                    temp_dir,
                                    "Domain model",
                                )
                                values["domain_model_file_label"] = Path(domain_upload.filename).name
                            if gui_upload is not None and getattr(gui_upload, "filename", ""):
                                gui_model_path = cls._store_uploaded_model_file(
                                    gui_upload,
                                    temp_dir,
                                    "GUI model",
                                )
                                values["gui_model_file_label"] = Path(gui_upload.filename).name

                            if not domain_model_path:
                                raise RuntimeError("Domain model file is required.")
                            if not gui_model_path:
                                raise RuntimeError("GUI model file is required.")

                            result = cls.generate_from_model_files_and_policy_descriptions(
                                domain_model_file=domain_model_path,
                                gui_model_file=gui_model_path,
                                output_dir=values["output_dir"],
                                backend_policy_description=values["backend_policy_description"],
                                gui_policy_description=values["gui_policy_description"],
                                api_key=values["api_key"],
                                llm_model=values["llm_model"],
                                base_url=values["base_url"],
                                domain_model_var=domain_model_var,
                                gui_model_var=gui_model_var,
                                completion_fn=completion_fn,
                                backend_completion_fn=backend_completion_fn,
                                gui_completion_fn=gui_completion_fn,
                                agent_models=agent_models,
                                agent_configs=agent_configs,
                                agent_model=agent_model,
                                agent_config=agent_config,
                            )
                    else:
                        result = cls.generate_from_policy_descriptions(
                            model=model,
                            gui_model=gui_model,
                            output_dir=values["output_dir"],
                            backend_policy_description=values["backend_policy_description"],
                            gui_policy_description=values["gui_policy_description"],
                            api_key=values["api_key"],
                            llm_model=values["llm_model"],
                            base_url=values["base_url"],
                            completion_fn=completion_fn,
                            backend_completion_fn=backend_completion_fn,
                            gui_completion_fn=gui_completion_fn,
                            agent_models=agent_models,
                            agent_configs=agent_configs,
                            agent_model=agent_model,
                            agent_config=agent_config,
                        )
                    self._write_html(
                        cls._render_policy_wizard_page(
                            values,
                            result=result,
                            title=title,
                            heading=heading,
                            lead=lead,
                            include_backend_policy=include_backend_policy,
                            include_model_file_inputs=include_model_file_inputs,
                        )
                    )
                except Exception as exc:  # pragma: no cover - manual UI path
                    self._write_html(
                        cls._render_policy_wizard_page(
                            values,
                            error=str(exc),
                            title=title,
                            heading=heading,
                            lead=lead,
                            include_backend_policy=include_backend_policy,
                            include_model_file_inputs=include_model_file_inputs,
                        ),
                        status=HTTPStatus.INTERNAL_SERVER_ERROR,
                    )

            def log_message(self, format, *args):  # noqa: A003
                return

        server = ThreadingHTTPServer((host, port), PipelineWizardHandler)
        wizard_url = f"http://{host}:{port}/"
        print(f"Policy pipeline wizard available at: {wizard_url}")
        try:
            webbrowser.open(wizard_url)
        except Exception:
            pass
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("Policy pipeline wizard stopped.")
        finally:
            server.server_close()

    def _generate_frontend(self, _env):
        # Generate frontend code in 'frontend' subfolder
        frontend_dir = os.path.join(self.output_dir, "frontend") if self.output_dir else "frontend"
        frontend_gen = ReactGenerator(
            self.model,
            self.gui_model,
            output_dir=frontend_dir,
            backend_policies_active=self._policy_model is not None,
            gui_policy_model=self._gui_policy_model,
            policy_model=self._policy_model,
        )
        frontend_gen.generate()

        if self._gui_policy_model is not None:
            public_dir = os.path.join(frontend_dir, "public")
            os.makedirs(public_dir, exist_ok=True)
            GUIPolicyJSONGenerator(self._gui_policy_model, output_dir=public_dir).generate()

    def _generate_backend(self, _env):
        # Generate backend code in 'backend' subfolder
        backend_dir = os.path.join(self.output_dir, "backend") if self.output_dir else "backend"
        backend_gen = BackendGenerator(self.model, output_dir=backend_dir, policy_model=self._policy_model)
        backend_gen.generate()

    def _generate_agent(self, _env):
        """Generate agent code for every configured agent model.

        Each agent is emitted into ``agents/<slug>/`` under the output directory
        so that multi-agent projects don't collide.
        """
        agents_root = os.path.join(self.output_dir, "agents") if self.output_dir else "agents"
        os.makedirs(agents_root, exist_ok=True)

        seen_slugs = set()
        for agent in self.agent_models:
            slug = agent_slug(agent)
            # Defensive dedupe in case the upstream uniqueness guards fail.
            base = slug
            suffix = 2
            while slug in seen_slugs:
                slug = f"{base}_{suffix}"
                suffix += 1
            seen_slugs.add(slug)

            agent_dir = os.path.join(agents_root, slug)
            os.makedirs(agent_dir, exist_ok=True)
            cfg = self.agent_configs.get(getattr(agent, "name", None))
            BAFGenerator(agent, output_dir=agent_dir, config=cfg).generate()

    def _generate_docker_files(self, env):
        """
        Generates Docker-related files for deployment.

        Args:
            env: The Jinja2 environment for template rendering.
        """
        # Generate docker-compose.yml
        docker_compose_template = env.get_template('docker-compose.yml.j2')
        docker_compose_path = os.path.join(self.output_dir, 'docker-compose.yml')
        with open(docker_compose_path, 'w', encoding='utf-8') as f:
            f.write(docker_compose_template.render(
                agent_models=self.agent_models,
                # Back-compat: keep the scalar variable populated so any out-of-tree
                # template fork that still reads ``agent_model`` keeps working.
                agent_model=self.agent_models[0] if self.agent_models else None,
                name=self.model.name,
            ))

        # Generate frontend Dockerfile
        frontend_dockerfile_template = env.get_template('frontend.Dockerfile.j2')
        frontend_dockerfile_path = os.path.join(self.output_dir, 'frontend', 'Dockerfile')
        os.makedirs(os.path.dirname(frontend_dockerfile_path), exist_ok=True)
        with open(frontend_dockerfile_path, 'w', encoding='utf-8') as f:
            f.write(frontend_dockerfile_template.render())

        # Generate backend Dockerfile
        backend_dockerfile_template = env.get_template('backend.Dockerfile.j2')
        backend_dockerfile_path = os.path.join(self.output_dir, 'backend', 'Dockerfile')
        os.makedirs(os.path.dirname(backend_dockerfile_path), exist_ok=True)
        with open(backend_dockerfile_path, 'w', encoding='utf-8') as f:
            f.write(backend_dockerfile_template.render())

        # Generate one Dockerfile per agent under agents/<slug>/Dockerfile
        if self.agent_models:
            agent_dockerfile_template = env.get_template('agent.Dockerfile.j2')
            for agent in self.agent_models:
                slug = agent_slug(agent)
                agent_dockerfile_path = os.path.join(self.output_dir, 'agents', slug, 'Dockerfile')
                os.makedirs(os.path.dirname(agent_dockerfile_path), exist_ok=True)
                with open(agent_dockerfile_path, 'w', encoding='utf-8') as f:
                    f.write(agent_dockerfile_template.render(agent_model=agent))
