from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List, Optional, Set
from besser.BUML.metamodel.policy_aware.policy_aware import Policy, PolicyRule


class _PageRenderContext:
    """Per-page render flags and collected requirements.

    Used while rendering a single page to track which imports/hooks/guards are
    needed by the generated TSX.
    """

    def __init__(self) -> None:
        self.imports: Set[str] = set()
        self.needs_navigate: bool = False
        self.needs_nav_link: bool = False
        self.policy_tables: List[Dict[str, Any]] = []
        self.policy_nav_checks: List[Dict[str, str]] = []
        self.needs_set_user_role: bool = False
        # GUI policy extensions
        self.gui_policy_tables: List[Dict[str, Any]] = []
        self.gui_policy_nav_checks: List[Dict[str, str]] = []
        self.has_gui_mask_fields: bool = False
        # Page flags (used for scoped styling tweaks)
        self.is_main_page: bool = False
        self.is_home_actions_page: bool = False


class PageBuilderMixin:
    """Mixin that renders TSX pages from a serialized GUI model."""

    def _generate_pages(self):
        """Build real TSX pages and App.tsx, and remove legacy renderer artifacts."""
        components_payload, _, meta = self._serialize_gui_model()
        pages = components_payload.get("pages", [])
        self._page_path_map = self._build_page_path_map(pages)
        self._page_entity_map = self._build_page_entity_map(pages)
        self._policy_role_names = self._extract_policy_role_names()
        selector_style_map = self._build_selector_style_map()

        # Preprocess GUI policies if a gui_policy_model is available
        self._preprocess_gui_policies()

        page_infos = self._write_page_components(pages, selector_style_map)
        self._write_app_tsx(page_infos, meta)
        self._generate_protected_route_component(page_infos)

    def _build_selector_style_map(self) -> Dict[str, Dict[str, Any]]:
        selector_style_map: Dict[str, Dict[str, Any]] = {}
        for entry in self._style_map.values():
            for selector in entry.get("selectors", []) or []:
                if selector not in selector_style_map:
                    selector_style_map[selector] = entry.get("style", {}) or {}
        return selector_style_map

    def _write_page_components(
        self, pages: List[Dict[str, Any]], selector_style_map: Dict[str, Dict[str, Any]]
    ) -> List[Dict[str, Any]]:

        pages_dir = self.build_generation_path("src/pages")
        os.makedirs(pages_dir, exist_ok=True)

        used_names: Set[str] = set()
        page_infos: List[Dict[str, Any]] = []
        navigation_pages: List[Dict[str, str]] = []

        for idx, page in enumerate(pages):
            raw_name = page.get("name") or page.get("id") or f"Page{idx + 1}"
            route_path = page.get("route_path") or self._path_from_name(raw_name)
            if route_path:
                navigation_pages.append({"label": str(raw_name), "route_path": route_path})

        for idx, page in enumerate(pages):
            raw_name = page.get("name") or page.get("id") or f"Page{idx + 1}"
            component_name = self._to_pascal_case(raw_name)
            if not component_name:
                component_name = f"Page{idx + 1}"
            if component_name[0].isdigit():
                component_name = f"Page{component_name}"

            base_name = component_name
            counter = 1
            while component_name in used_names:
                counter += 1
                component_name = f"{base_name}{counter}"
            used_names.add(component_name)

            context = _PageRenderContext()
            context.is_main_page = bool(page.get("is_main"))
            components = page.get("components") or []
            context.is_home_actions_page = bool(
                context.is_main_page
                and components
                and all((c.get("type") in {"button", "link"} for c in components))
            )
            jsx = self._render_page_jsx(page, selector_style_map, context)

            # Determine if this main page needs a role selector
            is_main = context.is_main_page
            policy_mode = bool(
                getattr(self, "_backend_policies_active", False)
                or getattr(self, "_has_gui_policies", False)
            )
            role_names = self._policy_role_names if (is_main and policy_mode) else []
            needs_role_selector = bool(role_names)

            if needs_role_selector:
                context.imports.add("AuthContext")
                context.needs_set_user_role = True

            role_selector_hook = ""
            role_selector_jsx = ""
            page_navigation_jsx = ""
            if needs_role_selector:
                role_selector_hook = self._build_role_selector_hooks(context, role_names)
                role_selector_jsx = self._build_role_selector_jsx(
                    role_names,
                    max_width=("520px" if context.is_home_actions_page else "960px"),
                )
            if len(navigation_pages) > 1:
                context.needs_nav_link = True
                page_navigation_jsx = self._build_page_navigation_jsx(
                    navigation_pages,
                    current_route=page.get("route_path") or self._path_from_name(raw_name) or "/",
                    max_width=("520px" if context.is_home_actions_page else "960px"),
                )

            imports = self._build_page_imports(context)
            has_any_nav_checks = bool(context.policy_nav_checks) or bool(context.gui_policy_nav_checks)
            if context.policy_tables or context.gui_policy_tables:
                react_import = "import React, { useEffect, useMemo } from \"react\";\n"
            elif has_any_nav_checks or needs_role_selector:
                react_import = "import React, { useMemo } from \"react\";\n"
            else:
                react_import = "import React from \"react\";\n"
            navigate_hook = "  const navigate = useNavigate();\n" if context.needs_navigate else ""
            policy_hooks = self._build_policy_table_hooks(context, component_name)
            nav_hooks = self._build_policy_nav_hooks(context)
            # GUI policy hooks
            gui_policy_hooks = self._build_gui_policy_hooks(context, component_name)
            gui_nav_hooks = self._build_gui_policy_nav_hooks(context)
            gui_screen_check = self._build_gui_screen_access_check(context)
            mask_utility = self._build_mask_utility(context)

            file_contents = (
                react_import
                + ("import { useNavigate } from \"react-router-dom\";\n" if context.needs_navigate else "")
                + imports
                + "\n"
                + mask_utility
                + f"const {component_name}: React.FC = () => {{\n"
                + navigate_hook
                + policy_hooks
                + gui_policy_hooks
                + nav_hooks
                + gui_nav_hooks
                + gui_screen_check
                + role_selector_hook
                + "  return (\n"
            )
            if role_selector_jsx or page_navigation_jsx:
                file_contents += "    <>\n" + role_selector_jsx + page_navigation_jsx + jsx + "    </>\n"
            else:
                file_contents += jsx
            file_contents += (
                "  );\n"
                + "};\n\n"
                + f"export default {component_name};\n"
            )

            file_path = os.path.join(pages_dir, f"{component_name}.tsx")
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(file_contents)

            route_path = page.get("route_path") or "/"
            entity_slugs_from_tables = [t["entity_name"].lower() for t in context.policy_tables]
            if not entity_slugs_from_tables and getattr(self, "_backend_policies_active", False):
                # Try _page_entity_map first (populated from table components with explicit entity field)
                entity_slugs_from_tables = getattr(self, "_page_entity_map", {}).get(route_path, [])
            if not entity_slugs_from_tables and getattr(self, "_backend_policies_active", False):
                # Last resort: derive slug from route path itself (e.g. "/book" → ["book"]).
                # Safe because canPerformAction returns true when no policy rule exists for
                # the derived resource name, so non-entity pages are never accidentally blocked.
                slug = route_path.lstrip("/").split("/")[0] if route_path and route_path != "/" else ""
                if slug:
                    entity_slugs_from_tables = [slug]
            page_infos.append(
                {
                    "component_name": component_name,
                    "file_name": f"./pages/{component_name}",
                    "route_path": route_path,
                    "is_main": bool(page.get("is_main")),
                    "page_id": page.get("id"),
                    "needs_policy": bool(context.policy_tables) or bool(entity_slugs_from_tables),
                    "entity_slugs": entity_slugs_from_tables,
                }
            )

        return page_infos

    @staticmethod
    def _build_page_path_map(pages: List[Dict[str, Any]]) -> Dict[str, str]:
        page_path_map: Dict[str, str] = {}
        for page in pages or []:
            page_id = page.get("id")
            route_path = page.get("route_path")
            if not route_path:
                name = page.get("name") or page_id
                route_path = PageBuilderMixin._path_from_name(name)
            if not route_path:
                continue
            if page_id:
                page_path_map[page_id] = route_path
                page_path_map[f"page:{page_id}"] = route_path
            if page.get("name"):
                page_path_map[str(page["name"])] = route_path
        return page_path_map

    def _build_page_entity_map(self, pages: List[Dict[str, Any]]) -> Dict[str, List[str]]:
        """Map route_path -> list of entity slugs for pages that contain tables."""
        entity_map: Dict[str, List[str]] = {}
        for page in pages:
            entities = self._collect_page_entities(page.get("components") or [])
            if entities:
                route = page.get("route_path") or self._path_from_name(
                    page.get("name") or page.get("id")
                )
                if route:
                    entity_map[route] = entities
        return entity_map

    @staticmethod
    def _collect_page_entities(components: List[Dict[str, Any]]) -> List[str]:
        """Recursively collect entity slugs from table components."""
        entities: List[str] = []
        for comp in components:
            if comp.get("type") == "table":
                entity = comp.get("entity")
                if entity is None:
                    entity = (comp.get("props") or {}).get("entity")
                if isinstance(entity, str) and entity.strip():
                    entities.append(entity.strip().lower())
            children = comp.get("children") or []
            if children:
                entities.extend(PageBuilderMixin._collect_page_entities(children))
        return list(dict.fromkeys(entities))

    def _build_page_imports(self, context: _PageRenderContext) -> str:
        imports: List[str] = []
        if "ChartBlock" in context.imports:
            imports.append("import { ChartBlock } from \"../components/runtime/ChartBlock\";")
        if "TableBlock" in context.imports:
            imports.append("import { TableBlock } from \"../components/runtime/TableBlock\";")
        if "MetricCardBlock" in context.imports:
            imports.append("import { MetricCardBlock } from \"../components/runtime/MetricCardBlock\";")
        if "DataListBlock" in context.imports:
            imports.append("import { DataListBlock } from \"../components/runtime/DataListBlock\";")
        if "AgentComponent" in context.imports:
            imports.append("import { AgentComponent } from \"../components/AgentComponent\";")
        if "MethodButton" in context.imports:
            imports.append("import { MethodButton } from \"../components/MethodButton\";")
        if context.needs_nav_link:
            imports.append("import { NavLink } from \"react-router-dom\";")

        if "AuthContext" in context.imports:
            imports.append("import { useAuth } from \"../contexts/AuthContext\";")
        if "PolicyContext" in context.imports:
            imports.append("import { usePolicy } from \"../contexts/PolicyContext\";")
        if "GUIPolicyContext" in context.imports:
            imports.append("import { useGUIPolicy } from \"../contexts/GUIPolicyContext\";")

        if not imports:
            return ""
        return "\n".join(imports) + "\n"

    def _render_page_jsx(
        self,
        page: Dict[str, Any],
        selector_style_map: Dict[str, Dict[str, Any]],
        context: _PageRenderContext,
    ) -> str:
        page_id = page.get("id") or ""
        components = page.get("components") or []

        page_style = self._compute_style(
            component_id=page_id,
            class_list=[],
            selector_style_map=selector_style_map,
            has_children=bool(components),
        )

        # Home/main-page layout improvements (scoped):
        # When the main page is essentially a navigation hub (only buttons/links),
        # render it as a centered "action panel".
        if context.is_home_actions_page:
            page_style.setdefault("padding", "32px 24px")
            page_style.setdefault("maxWidth", "520px")
            page_style.setdefault("margin", "0 auto")
            page_style.setdefault("display", "flex")
            page_style.setdefault("flexDirection", "column")
            page_style.setdefault("gap", "14px")
            page_style.setdefault("alignItems", "center")
            page_style.setdefault("justifyContent", "center")
            page_style.setdefault("minHeight", "60vh")
        elif context.is_main_page:
            page_style.setdefault("padding", "24px")
            page_style.setdefault("maxWidth", "960px")
            page_style.setdefault("margin", "0 auto")

        props = self._build_element_props(
            component_id=page_id,
            class_list=[],
            style=page_style,
            attributes={},
            on_click_expr=None,
        )

        children_jsx = self._render_component_list(components, selector_style_map, context, indent=4)
        if children_jsx:
            return (
                f"    <div{props}>\n"
                + children_jsx
                + "    </div>\n"
            )
        return f"    <div{props} />\n"

    def _render_component_list(
        self,
        components: List[Dict[str, Any]],
        selector_style_map: Dict[str, Dict[str, Any]],
        context: _PageRenderContext,
        indent: int,
    ) -> str:
        rendered = []
        for component in components:
            rendered.append(
                self._render_component(component, selector_style_map, context, indent)
            )
        return "\n".join([line for line in rendered if line])

    def _render_component(
        self,
        node: Dict[str, Any],
        selector_style_map: Dict[str, Dict[str, Any]],
        context: _PageRenderContext,
        indent: int,
    ) -> str:
        comp_type = node.get("type") or "component"
        component_id = node.get("id") or ""
        class_list = node.get("class_list") or []
        attributes = dict(node.get("attributes") or {})
        children = node.get("children") or []

        style = self._compute_style(
            component_id=component_id,
            class_list=class_list,
            selector_style_map=selector_style_map,
            has_children=bool(children),
        )

        # Home action hub: make the main navigation buttons consistent and readable.
        if context.is_home_actions_page and comp_type in {"button", "link"}:
            style.setdefault("minWidth", "240px")
            style["textAlign"] = "center"
            style.setdefault("cursor", "pointer")
            if style.get("fontSize") in ("13px", "12px"):
                style["fontSize"] = "15px"
            if style.get("padding") in ("6px 14px", "6px 12px"):
                style["padding"] = "10px 18px"
            style.setdefault("borderRadius", "10px")

        indent_str = " " * indent

        # Containers
        if comp_type in {"container", "wrapper", "component"}:
            tag = self._select_container_tag(node.get("tag"))
            props = self._build_element_props(component_id, class_list, style, attributes, None)
            if children:
                children_jsx = self._render_component_list(children, selector_style_map, context, indent + 2)
                return (
                    f"{indent_str}<{tag}{props}>\n"
                    + children_jsx
                    + f"\n{indent_str}</{tag}>"
                )
            return f"{indent_str}<{tag}{props} />"

        # Text
        if comp_type == "text":
            tag = self._select_text_tag(node.get("tag"))
            content = node.get("content") or ""
            content_expr = f"{{{json.dumps(content, ensure_ascii=False)}}}"
            props = self._build_element_props(component_id, class_list, style, attributes, None)
            return f"{indent_str}<{tag}{props}>{content_expr}</{tag}>"

        # Button
        if comp_type in {"button", "action-button"}:
            return self._render_button(node, component_id, class_list, style, attributes, context, indent_str)

        # Link
        if comp_type in {"link", "link-button"}:
            url = node.get("url") or ""
            target_path = self._resolve_target_path(node)
            on_click_expr = None
            if target_path and (not url or url == "#" or not str(url).startswith("http")):
                context.needs_navigate = True
                on_click_expr = (
                    f"(e) => {{ e.preventDefault(); navigate({json.dumps(target_path)}); }}"
                )
                url = target_path
            if not url or url == "#":
                url = target_path or "/"

            link_attrs = dict(attributes)
            link_attrs.pop("href", None)
            props = self._build_element_props(
                component_id,
                class_list,
                style,
                link_attrs,
                on_click_expr,
                extra_props={
                    "href": url,
                    "target": node.get("target") or None,
                    "rel": node.get("rel") or None,
                },
            )
            label = node.get("label") or node.get("name") or ""
            content_expr = f"{{{json.dumps(label, ensure_ascii=False)}}}"
            return f"{indent_str}<a{props}>{content_expr}</a>"

        # Image
        if comp_type == "image":
            img_attrs = dict(attributes)
            img_attrs.pop("src", None)
            img_attrs.pop("alt", None)
            props = self._build_element_props(
                component_id,
                class_list,
                style,
                img_attrs,
                None,
                extra_props={
                    "src": node.get("src") or "",
                    "alt": node.get("alt") or node.get("description") or "",
                },
            )
            return f"{indent_str}<img{props} />"

        # Input
        if comp_type == "input":
            input_type = (node.get("input_type") or attributes.get("type") or "text")
            input_attrs = dict(attributes)
            input_attrs.pop("type", None)
            props = self._build_element_props(
                component_id,
                class_list,
                style,
                input_attrs,
                None,
                extra_props={
                    "type": str(input_type).lower(),
                    "placeholder": attributes.get("placeholder") or "",
                },
            )
            return f"{indent_str}<input{props} />"

        # Form
        if comp_type == "form":
            on_submit_expr = "(e) => { e.preventDefault(); }"
            props = self._build_element_props(component_id, class_list, style, attributes, None)
            props += " onSubmit={" + on_submit_expr + "}"
            inputs = node.get("inputs") or []
            input_lines = []
            for input_field in inputs:
                input_id = input_field.get("id") or ""
                label = input_field.get("label") or input_id
                field_type = (input_field.get("type") or "text").lower()
                label_expr = f"{{{json.dumps(label, ensure_ascii=False)}}}"
                input_lines.append(
                    f"{indent_str}  <div style={{{{\"marginBottom\": \"10px\"}}}}>\n"
                    f"{indent_str}    <label htmlFor={json.dumps(input_id)} style={{{{\"display\": \"block\", \"marginBottom\": \"5px\"}}}}>"
                    f"{label_expr}"
                    f"</label>\n"
                    f"{indent_str}    <input id={json.dumps(input_id)} type={json.dumps(field_type)} />\n"
                    f"{indent_str}  </div>"
                )
            inner = "\n".join(input_lines) if input_lines else ""
            return (
                f"{indent_str}<form{props}>\n"
                + inner
                + f"\n{indent_str}  <button type=\"submit\">Submit</button>\n"
                + f"{indent_str}</form>"
            )

        # Menu
        if comp_type == "menu":
            items = node.get("items") or []
            props = self._build_element_props(component_id, class_list, style, attributes, None)
            menu_list_style = self._format_prop(
                "style",
                {"listStyle": "none", "padding": 0, "margin": 0},
            )
            list_item_style = self._format_prop(
                "style",
                {"display": "inline-block", "marginRight": "15px"},
            )
            item_lines = []
            for item in items:
                label = item.get("label") or ""
                url = item.get("url") or ""
                if not url or url == "#":
                    url = self._page_path_map.get(label) or "/"
                target = item.get("target")
                rel = item.get("rel")
                label_expr = f"{{{json.dumps(label, ensure_ascii=False)}}}"
                item_lines.append(
                    f"{indent_str}    <li {list_item_style}>"
                    f"<a href={json.dumps(url)}"
                    + (f" target={json.dumps(target)}" if target else "")
                    + (f" rel={json.dumps(rel)}" if rel else "")
                    + f">{label_expr}</a></li>"
                )
            items_jsx = "\n".join(item_lines)
            return (
                f"{indent_str}<nav{props}>\n"
                f"{indent_str}  <ul {menu_list_style}>\n"
                + items_jsx
                + f"\n{indent_str}  </ul>\n"
                + f"{indent_str}</nav>"
            )

        # Data List
        if comp_type == "data-list":
            context.imports.add("DataListBlock")
            props = self._build_component_props(
                component_id=component_id,
                class_list=class_list,
                style=style,
                extra_props={
                    "dataSources": node.get("data_sources") or [],
                },
            )
            return f"{indent_str}<DataListBlock{props} />"

        # Embedded content (iframe)
        if comp_type == "embedded-content":
            iframe_attrs = dict(attributes)
            iframe_attrs.pop("src", None)
            props = self._build_element_props(
                component_id,
                class_list,
                style,
                iframe_attrs,
                None,
                extra_props={
                    "src": node.get("src") or "",
                    "title": node.get("description") or node.get("name") or "Embedded content",
                },
            )
            return f"{indent_str}<iframe{props} />"

        # Charts
        if comp_type in {"bar-chart", "line-chart", "pie-chart", "radar-chart", "radial-bar-chart"}:
            context.imports.add("ChartBlock")
            props = self._build_component_props(
                component_id=component_id,
                class_list=class_list,
                style=style,
                extra_props={
                    "chartType": comp_type,
                    "title": node.get("title"),
                    "color": node.get("color"),
                    "chart": node.get("chart"),
                    "series": node.get("series"),
                    "dataBinding": node.get("data_binding"),
                },
                style_prop_name="styles",
                include_class_name=False,
            )
            return f"{indent_str}<ChartBlock{props} />"

        # Table
        if comp_type == "table":
            context.imports.add("TableBlock")
            table_options_var = None
            # Backend policy table registration
            if getattr(self, "_backend_policies_active", False):
                table_options_var = self._register_policy_table_context(node, component_id, context)
            # GUI policy table registration — always run when GUI policies exist so that
            # field masking/hiding applies even when backend policies are also active.
            # When backend already registered this table, GUI resources are attached to
            # the existing backend entry instead of creating a separate gui_policy entry.
            if getattr(self, "_has_gui_policies", False):
                gui_options_var = self._register_gui_policy_table_context(node, component_id, context)
                if not table_options_var:
                    table_options_var = gui_options_var
            props = self._build_component_props(
                component_id=component_id,
                class_list=class_list,
                style=style,
                extra_props={
                    "title": node.get("title"),
                    "dataBinding": node.get("data_binding"),
                },
                style_prop_name="styles",
                include_class_name=False,
            )
            if table_options_var:
                props += f" options={{{table_options_var}}}"
            else:
                options_value = node.get("chart")
                if options_value is not None:
                    props += f" {self._format_prop('options', options_value)}"
            return f"{indent_str}<TableBlock{props} />"

        # Metric card
        if comp_type == "metric-card":
            context.imports.add("MetricCardBlock")
            props = self._build_component_props(
                component_id=component_id,
                class_list=class_list,
                style=style,
                extra_props={
                    "metric": node.get("metric"),
                    "dataBinding": node.get("data_binding"),
                },
                style_prop_name="styles",
                include_class_name=False,
            )
            return f"{indent_str}<MetricCardBlock{props} />"

        # Agent component
        if comp_type == "agent-component":
            context.imports.add("AgentComponent")
            props = self._build_component_props(
                component_id=component_id,
                class_list=class_list,
                style=style,
                extra_props={
                    "agent-name": node.get("agent-name") or node.get("agent_name") or "",
                    "agent-title": node.get("agent-title") or node.get("agent_title") or "BESSER Agent",
                },
                style_prop_name="styles",
                include_class_name=False,
            )
            return f"{indent_str}<AgentComponent{props} />"

        # Fallback
        tag = self._select_container_tag(node.get("tag"))
        props = self._build_element_props(component_id, class_list, style, attributes, None)
        if children:
            children_jsx = self._render_component_list(children, selector_style_map, context, indent + 2)
            return (
                f"{indent_str}<{tag}{props}>\n"
                + children_jsx
                + f"\n{indent_str}</{tag}>"
            )
        return f"{indent_str}<{tag}{props} />"

    def _render_button(
        self,
        node: Dict[str, Any],
        component_id: str,
        class_list: List[str],
        style: Dict[str, Any],
        attributes: Dict[str, Any],
        context: _PageRenderContext,
        indent_str: str,
    ) -> str:
        action_type = node.get("action_type")
        if action_type == "run-method" or "endpoint" in attributes:
            context.imports.add("MethodButton")
            endpoint = attributes.get("endpoint")
            is_instance_method = attributes.get("is-instance-method")
            instance_source = attributes.get("instance-source")
            input_params = attributes.get("input-parameters") or {}
            parameters: List[Dict[str, Any]] = []
            if isinstance(input_params, dict):
                for name, param_meta in input_params.items():
                    if isinstance(param_meta, dict):
                        parameter: Dict[str, Any] = {
                            "name": name,
                            "type": str(param_meta.get("type", "any")),
                            "required": bool(param_meta.get("required", True)),
                        }
                        if "default" in param_meta:
                            parameter["default"] = param_meta.get("default")
                        if param_meta.get("input_kind"):
                            parameter["inputKind"] = str(param_meta.get("input_kind"))
                        if param_meta.get("entity"):
                            parameter["entity"] = str(param_meta.get("entity"))
                        if param_meta.get("lookup_field"):
                            parameter["lookupField"] = str(param_meta.get("lookup_field"))
                        if isinstance(param_meta.get("options"), list):
                            parameter["options"] = param_meta.get("options")
                        parameters.append(parameter)
                    else:
                        parameters.append({"name": name, "type": str(param_meta), "required": True})
            elif isinstance(input_params, list):
                for item in input_params:
                    if not isinstance(item, dict):
                        continue
                    name = item.get("name")
                    if not name:
                        continue
                    parameter: Dict[str, Any] = {
                        "name": name,
                        "type": str(item.get("type", "any")),
                        "required": bool(item.get("required", True)),
                    }
                    if "default" in item:
                        parameter["default"] = item.get("default")
                    if item.get("inputKind"):
                        parameter["inputKind"] = str(item.get("inputKind"))
                    if item.get("entity"):
                        parameter["entity"] = str(item.get("entity"))
                    if item.get("lookupField"):
                        parameter["lookupField"] = str(item.get("lookupField"))
                    if isinstance(item.get("options"), list):
                        parameter["options"] = item.get("options")
                    parameters.append(parameter)
            label = attributes.get("button-label") or node.get("label") or node.get("name") or "Execute"

            props = self._build_component_props(
                component_id=component_id,
                class_list=class_list,
                style=style,
                extra_props={
                    "endpoint": endpoint,
                    "label": label,
                    "parameters": parameters if parameters else None,
                    "isInstanceMethod": self._to_bool(is_instance_method),
                    "instanceSourceTableId": instance_source,
                },
            )
            return f"{indent_str}<MethodButton{props} />"

        target_path = self._resolve_target_path(node)
        on_click_expr = None
        if target_path:
            context.needs_navigate = True
            on_click_expr = f"() => navigate({json.dumps(target_path)})"

        props = self._build_element_props(component_id, class_list, style, attributes, on_click_expr)
        label = node.get("label") or node.get("name") or "Button"
        content_expr = f"{{{json.dumps(label, ensure_ascii=False)}}}"

        # Check if target page is policy-protected → hide button if no VIEW permission
        if target_path:
            page_entity_map = getattr(self, "_page_entity_map", {})
            target_entities = page_entity_map.get(target_path, [])
            if target_entities and getattr(self, "_backend_policies_active", False):
                context.imports.add("AuthContext")
                context.imports.add("PolicyContext")
                entity_slug = target_entities[0]
                view_resource = f"{entity_slug}_list_view"
                var_name = f"canView_{self._sanitize_identifier(entity_slug)}"
                if not any(nc.get("var_name") == var_name for nc in context.policy_nav_checks):
                    context.policy_nav_checks.append(
                        {
                            "entity_slug": entity_slug,
                            "view_resource": view_resource,
                            "var_name": var_name,
                        }
                    )
                return f"{indent_str}{{{var_name} && <button{props}>{content_expr}</button>}}"
            elif target_entities and getattr(self, "_has_gui_policies", False):
                entity_slug = target_entities[0]
                screen_resource = self._find_matching_gui_screen_resource(entity_slug)
                if screen_resource:
                    context.imports.add("AuthContext")
                    context.imports.add("GUIPolicyContext")
                    var_name = f"gui_canAccess_{self._sanitize_identifier(entity_slug)}"
                    if not any(nc.get("var_name") == var_name for nc in context.gui_policy_nav_checks):
                        context.gui_policy_nav_checks.append(
                            {
                                "entity_slug": entity_slug,
                                "screen_resource": screen_resource,
                                "var_name": var_name,
                            }
                        )
                    return f"{indent_str}{{{var_name} && <button{props}>{content_expr}</button>}}"
        return f"{indent_str}<button{props}>{content_expr}</button>"

    # ------------------------------------------------------------------ #
    # Prop helpers
    # ------------------------------------------------------------------ #
    def _build_element_props(
        self,
        component_id: str,
        class_list: List[str],
        style: Dict[str, Any],
        attributes: Dict[str, Any],
        on_click_expr: Optional[str],
        extra_props: Optional[Dict[str, Any]] = None,
    ) -> str:
        props: List[str] = []
        if component_id:
            props.append(f" id={json.dumps(component_id)}")

        class_names = [cls[1:] if cls.startswith(".") else cls for cls in (class_list or []) if cls]
        if class_names:
            props.append(f" className={json.dumps(' '.join(class_names))}")

        if style:
            props.append(f" {self._format_prop('style', style)}")

        if on_click_expr:
            props.append(" onClick={" + on_click_expr + "}")

        cleaned_attrs = dict(attributes or {})
        for key in ("id", "class", "className", "style"):
            cleaned_attrs.pop(key, None)

        if extra_props:
            for key, value in extra_props.items():
                if value is not None and value != "":
                    props.append(f" {self._format_prop(key, value)}")

        if cleaned_attrs:
            props.append(f" {{...{json.dumps(cleaned_attrs, ensure_ascii=False)}}}")

        return "".join(props)

    def _build_component_props(
        self,
        component_id: str,
        class_list: List[str],
        style: Dict[str, Any],
        extra_props: Dict[str, Any],
        style_prop_name: str = "style",
        include_class_name: bool = True,
    ) -> str:
        props: List[str] = []
        if component_id:
            props.append(f" id={json.dumps(component_id)}")

        if include_class_name:
            class_names = [cls[1:] if cls.startswith(".") else cls for cls in (class_list or []) if cls]
            if class_names:
                props.append(f" className={json.dumps(' '.join(class_names))}")

        if style:
            props.append(f" {self._format_prop(style_prop_name, style)}")

        for key, value in (extra_props or {}).items():
            if value is None or value == "":
                continue
            props.append(f" {self._format_prop(key, value)}")

        return "".join(props)

    @staticmethod
    def _format_prop(name: str, value: Any) -> str:
        if isinstance(value, bool):
            return f"{name}={{{str(value).lower()}}}"
        if isinstance(value, (int, float)):
            return f"{name}={{{value}}}"
        if isinstance(value, (list, dict)):
            return f"{name}={{{json.dumps(value, ensure_ascii=False)}}}"
        return f"{name}={json.dumps(value, ensure_ascii=False)}"

    # ------------------------------------------------------------------ #
    # Style helpers for page rendering
    # ------------------------------------------------------------------ #
    def _compute_style(
        self,
        component_id: str,
        class_list: List[str],
        selector_style_map: Dict[str, Dict[str, Any]],
        has_children: bool,
    ) -> Dict[str, Any]:
        style: Dict[str, Any] = {}
        if component_id:
            selector = f"#{component_id}"
            if selector in selector_style_map:
                style.update(selector_style_map[selector])

        for cls in class_list or []:
            selector = cls if cls.startswith((".", "#")) else f".{cls}"
            if selector in selector_style_map:
                style.update(selector_style_map[selector])

        if "gjs-cell" in (class_list or []) and has_children:
            if "height" in style:
                style["height"] = "auto"

        if "gjs-row" in (class_list or []):
            if style.get("display") == "table":
                style["display"] = "flex"
                style.setdefault("flexWrap", "wrap")

        if "gjs-cell" in (class_list or []):
            if style.get("display") in ("table-cell", "block"):
                style.pop("display", None)
            width = style.get("width")
            if isinstance(width, str) and width.strip().endswith("%"):
                style.pop("width", None)
            style.setdefault("flex", "1 1 calc(33.333% - 20px)")
            style.setdefault("minWidth", "250px")

        return style

    # ------------------------------------------------------------------ #
    # Navigation helpers
    # ------------------------------------------------------------------ #
    def _resolve_target_path(self, node: Dict[str, Any]) -> Optional[str]:
        if node.get("target_screen_path"):
            return node.get("target_screen_path")
        target_screen_id = node.get("target_screen_id")
        if target_screen_id:
            mapped = getattr(self, "_page_path_map", {}).get(target_screen_id)
            if mapped:
                return mapped

        events = node.get("events") or []
        for event in events:
            actions = event.get("actions") or []
            for action in actions:
                if action.get("kind") == "Transition":
                    target_path = action.get("target_screen_path")
                    if not target_path:
                        target_id = action.get("target_screen_id") or action.get("target_screen")
                        if target_id:
                            target_path = getattr(self, "_page_path_map", {}).get(target_id)
                    return target_path or self._path_from_name(action.get("target_screen"))
        return None

    @staticmethod
    def _path_from_name(name: Optional[str]) -> Optional[str]:
        if not name:
            return None
        return "/" + str(name).strip().lower().replace(" ", "-")

    # ------------------------------------------------------------------ #
    # Tag helpers
    # ------------------------------------------------------------------ #
    @staticmethod
    def _select_container_tag(tag: Optional[str]) -> str:
        valid_tags = {
            "section",
            "article",
            "header",
            "footer",
            "nav",
            "aside",
            "main",
            "div",
            "ul",
            "ol",
            "li",
            "span",
        }
        tag_value = (tag or "").lower()
        return tag_value if tag_value in valid_tags else "div"

    @staticmethod
    def _select_text_tag(tag: Optional[str]) -> str:
        valid_tags = {"h1", "h2", "h3", "h4", "h5", "h6", "p", "span", "div", "strong", "em", "li"}
        tag_value = (tag or "").lower()
        return tag_value if tag_value in valid_tags else "p"

    # ------------------------------------------------------------------ #
    # Utility helpers for pages
    # ------------------------------------------------------------------ #
    @staticmethod
    def _to_pascal_case(value: str) -> str:
        if not value:
            return ""
        parts = re.split(r"[^a-zA-Z0-9]+", value)
        return "".join(part.capitalize() for part in parts if part)

    @staticmethod
    def _to_bool(value: Any) -> Optional[bool]:
        if value is None:
            return None
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.strip().lower() == "true"
        return bool(value)

    @staticmethod
    def _to_camel_case(value: str) -> str:
        if not value:
            return ""
        parts = re.split(r"[^a-zA-Z0-9]+", value)
        parts = [p for p in parts if p]
        if not parts:
            return ""
        return parts[0].lower() + "".join(part.capitalize() for part in parts[1:])

    @staticmethod
    def _sanitize_identifier(value: str) -> str:
        sanitized = re.sub(r"[^a-zA-Z0-9_]", "_", value or "")
        if not sanitized:
            sanitized = "table"
        if sanitized[0].isdigit():
            sanitized = f"table_{sanitized}"
        return sanitized

    def _infer_table_entity_name(self, node: Dict[str, Any]) -> Optional[str]:
        data_binding = node.get("data_binding") or {}
        entity = data_binding.get("entity")
        if isinstance(entity, str) and entity.strip():
            return self._to_pascal_case(entity)

        endpoint = data_binding.get("endpoint")
        if isinstance(endpoint, str) and endpoint.strip():
            endpoint_clean = endpoint.strip("/")
            if endpoint_clean:
                return self._to_pascal_case(endpoint_clean.split("/")[0])
        return None

    def _derive_table_columns_from_buml(self, entity_name: str):
        """Derive columns and form_columns from the BUML domain model for a given entity.

        Returns (columns, form_columns) or (None, None) when the entity is not found.
        """
        model = getattr(self, "model", None)
        if not model:
            return None, None

        buml_class = None
        for t in getattr(model, "types", set()):
            if hasattr(t, "attributes") and t.name.lower() == entity_name.lower():
                buml_class = t
                break

        if not buml_class:
            return None, None

        columns: List[Dict[str, Any]] = []
        form_columns: List[Dict[str, Any]] = []

        try:
            attrs = sorted(list(buml_class.all_attributes()), key=lambda a: getattr(a, "timestamp", None) or "")
        except Exception:
            attrs = list(buml_class.attributes)

        for attr in attrs:
            field_type = getattr(attr, "type", None)
            type_name = getattr(field_type, "name", "str") if field_type else "str"
            mult = getattr(attr, "multiplicity", None)
            is_optional = getattr(attr, "is_optional", False)
            required = (not is_optional) and bool(mult and getattr(mult, "min", 0) > 0)
            columns.append({
                "label": attr.name.replace("_", " ").title(),
                "column_type": "field",
                "field": attr.name,
                "type": type_name,
                "required": False,
            })
            form_columns.append({
                "column_type": "field",
                "field": attr.name,
                "label": attr.name,
                "type": type_name,
                "required": required,
                "defaultValue": getattr(attr, "default_value", None),
            })

        try:
            ends = sorted(list(buml_class.all_association_ends()), key=lambda e: getattr(e, "timestamp", None) or "")
        except Exception:
            ends = []

        for end in ends:
            if hasattr(end, "is_navigable") and not end.is_navigable:
                continue
            target = getattr(end, "type", None)
            if not target:
                continue
            try:
                target_attrs = sorted(list(target.all_attributes()), key=lambda a: getattr(a, "timestamp", None) or "")
            except Exception:
                target_attrs = list(getattr(target, "attributes", []))
            lookup_field = target_attrs[0].name if target_attrs else "name"
            max_mult = getattr(getattr(end, "multiplicity", None), "max", 1)
            is_list = max_mult == "*" or (isinstance(max_mult, int) and max_mult > 1) or max_mult == -1
            mult = getattr(end, "multiplicity", None)
            required = bool(mult and getattr(mult, "min", 0) > 0)
            columns.append({
                "label": end.name.replace("_", " ").title(),
                "column_type": "lookup",
                "path": end.name,
                "entity": getattr(target, "name", ""),
                "field": lookup_field,
                "type": "list" if is_list else "str",
                "required": False,
            })
            form_columns.append({
                "column_type": "lookup",
                "path": end.name,
                "field": end.name,
                "lookup_field": lookup_field,
                "entity": getattr(target, "name", ""),
                "type": "list" if is_list else "str",
                "required": required,
            })

        return columns, form_columns

    def _register_policy_table_context(
        self,
        node: Dict[str, Any],
        component_id: str,
        context: _PageRenderContext,
    ) -> Optional[str]:
        options = node.get("chart")
        if not isinstance(options, dict):
            return None

        entity_name = self._infer_table_entity_name(node)

        # Fallback: infer entity name from title ("book List" → "Book") or
        # component id ("table-book-0" → "Book") when data_binding is absent.
        if not entity_name:
            title = node.get("title") or ""
            first_word = (title.split()[0] if title.split() else "")
            if first_word:
                entity_name = self._to_pascal_case(first_word)
        if not entity_name and component_id:
            parts = component_id.replace("_", "-").split("-")
            if len(parts) >= 2 and parts[0] == "table":
                entity_name = self._to_pascal_case(parts[1])

        if not entity_name:
            return None

        columns = options.get("columns")
        form_columns = options.get("formColumns", options.get("form_columns"))

        # When columns / form_columns are missing, derive them from the BUML domain model.
        if not isinstance(columns, list) or not isinstance(form_columns, list):
            derived_cols, derived_form_cols = self._derive_table_columns_from_buml(entity_name)
            if derived_cols is not None:
                columns = derived_cols
                form_columns = derived_form_cols
            else:
                return None

        # Inject data_binding when absent so TableBlock knows its endpoint.
        if not node.get("data_binding"):
            node["data_binding"] = {
                "entity": entity_name,
                "endpoint": f"/{entity_name.lower()}/",
            }

        table_key = self._sanitize_identifier(component_id or entity_name.lower())
        options_var_name = f"tableOptions_{table_key}"

        if any(entry.get("key") == table_key for entry in context.policy_tables):
            return options_var_name

        base_options = dict(options)
        base_options.pop("columns", None)
        base_options.pop("formColumns", None)
        base_options.pop("form_columns", None)
        base_options.pop("canEdit", None)
        base_options.pop("canDelete", None)
        base_options.pop("canCreate", None)

        context.imports.add("AuthContext")
        context.imports.add("PolicyContext")
        context.policy_tables.append(
            {
                "key": table_key,
                "entity_name": entity_name,
                "entity_var": self._to_camel_case(entity_name),
                "columns": columns,
                "form_columns": form_columns,
                "base_options": base_options,
                "options_var_name": options_var_name,
            }
        )
        return options_var_name

    def _build_policy_table_hooks(self, context: _PageRenderContext, page_name: str) -> str:
        if not context.policy_tables:
            return ""

        lines: List[str] = []
        if context.needs_set_user_role:
            lines.append("  const { user, userRole, logout, setUserRole } = useAuth();")
        else:
            lines.append("  const { userRole } = useAuth();")
        lines.append("  const { canPerformAction, policies, loading, error, getViewableAttributes } = usePolicy();")

        # When any backend-policy table also carries GUI field resources (masking/hiding),
        # pull shouldMask and shouldHide from the GUI policy context too.
        needs_gui_masking = any(t.get("gui_field_resources") for t in context.policy_tables)
        if needs_gui_masking:
            lines.append("  const { shouldMask, shouldHide } = useGUIPolicy();")
        lines.append("")

        for table in context.policy_tables:
            key = table["key"]
            entity_slug = table["entity_name"].lower()

            can_edit_var = f"canEdit_{key}"
            can_delete_var = f"canDelete_{key}"
            can_create_var = f"canCreate_{key}"
            all_columns_var = f"allColumns_{key}"
            all_form_columns_var = f"allFormColumns_{key}"
            viewable_var = f"viewableAttributes_{key}"
            filtered_columns_var = f"filteredColumns_{key}"
            filtered_form_columns_var = f"filteredFormColumns_{key}"
            options_var = table["options_var_name"]

            lines.extend(
                [
                    f"  const {can_edit_var} = useMemo(() => canPerformAction(\"{entity_slug}_edit_action\", \"EDIT\", userRole), [canPerformAction, userRole]);",
                    f"  const {can_delete_var} = useMemo(() => canPerformAction(\"{entity_slug}_delete_action\", \"DELETE\", userRole), [canPerformAction, userRole]);",
                    f"  const {can_create_var} = useMemo(() => canPerformAction(\"{entity_slug}_create_action\", \"CREATE\", userRole), [canPerformAction, userRole]);",
                    f"  const {all_columns_var} = useMemo(() => {json.dumps(table['columns'], ensure_ascii=False)}, []);",
                    f"  const {all_form_columns_var} = useMemo(() => {json.dumps(table['form_columns'], ensure_ascii=False)}, []);",
                    f"  const {viewable_var} = useMemo(() => getViewableAttributes(userRole, \"{entity_slug}\"), [getViewableAttributes, userRole]);",
                ]
            )

            # Build filteredColumns: start with backend view-attribute filtering, then
            # layer GUI masking/hiding on top when the table has GUI field resources.
            gui_field_resources = table.get("gui_field_resources") or {}
            gui_field_checks = [
                (fn, fi["resource_name"]) for fn, fi in gui_field_resources.items()
            ]

            if gui_field_checks:
                # Combined: backend view filter + GUI hide/mask pass
                gui_deps = f", shouldMask, shouldHide, userRole"
                lines.append(f"  const {filtered_columns_var} = useMemo(() => {{")
                lines.append(f"    const base = {viewable_var}.length === 0 ? {all_columns_var}")
                lines.append(f"      : {all_columns_var}.filter((col: any) => col?.column_type === \"lookup\" ? true : {viewable_var}.includes(col.field));")
                lines.append("    return base")
                lines.append(f"      .filter((col: any) => {{")
                lines.append("        const fieldName = col.field || col.path;")
                for fn, res in gui_field_checks:
                    lines.append(f"        if (fieldName === \"{fn}\" && shouldHide(\"{res}\", userRole)) return false;")
                lines.append("        return true;")
                lines.append("      })")
                lines.append("      .map((col: any) => {")
                lines.append("        const fieldName = col.field || col.path;")
                for fn, res in gui_field_checks:
                    lines.append(f"        if (fieldName === \"{fn}\" && shouldMask(\"{res}\", userRole)) return {{ ...col, mask: true }};")
                lines.append("        return col;")
                lines.append("      });")
                lines.append(f"  }}, [{all_columns_var}, {viewable_var}{gui_deps}]);")
                lines.append(f"  const {filtered_form_columns_var} = useMemo(() => {{")
                lines.append(f"    const base = {viewable_var}.length === 0 ? {all_form_columns_var}")
                lines.append(f"      : {all_form_columns_var}.filter((col: any) => col?.column_type === \"lookup\" ? true : col?.required ? true : {viewable_var}.includes(col.field));")
                lines.append(f"    return base.filter((col: any) => {{")
                lines.append("      const fieldName = col.field || col.path;")
                for fn, res in gui_field_checks:
                    lines.append(f"      if (fieldName === \"{fn}\" && shouldHide(\"{res}\", userRole)) return false;")
                lines.append("      return true;")
                lines.append("    });")
                lines.append(f"  }}, [{all_form_columns_var}, {viewable_var}{gui_deps}]);")
            else:
                # Backend-only filter (no GUI masking for this table)
                lines.append(f"  const {filtered_columns_var} = useMemo(() => {{")
                lines.append(f"    if ({viewable_var}.length === 0) return {all_columns_var};")
                lines.append(f"    return {all_columns_var}.filter((col: any) => col?.column_type === \"lookup\" ? true : {viewable_var}.includes(col.field));")
                lines.append(f"  }}, [{all_columns_var}, {viewable_var}]);")
                lines.append(f"  const {filtered_form_columns_var} = useMemo(() => {{")
                lines.append(f"    if ({viewable_var}.length === 0) return {all_form_columns_var};")
                lines.append(f"    return {all_form_columns_var}.filter((col: any) => col?.column_type === \"lookup\" ? true : col?.required ? true : {viewable_var}.includes(col.field));")
                lines.append(f"  }}, [{all_form_columns_var}, {viewable_var}]);")

            lines.extend(
                [
                    f"  const {options_var} = useMemo(() => ({{",
                    f"    ...{json.dumps(table['base_options'], ensure_ascii=False)},",
                    "    actionButtons: true,",
                    f"    canEdit: {can_edit_var},",
                    f"    canDelete: {can_delete_var},",
                    f"    canCreate: {can_create_var},",
                    f"    columns: {filtered_columns_var},",
                    f"    formColumns: {filtered_form_columns_var},",
                    f"  }}), [{can_edit_var}, {can_delete_var}, {can_create_var}, {filtered_columns_var}, {filtered_form_columns_var}]);",
                    "",
                ]
            )

        lines.extend(
            [
                "  useEffect(() => {",
                "    if (error) {",
                f"      console.error(\"[{page_name}] Policies:\", policies);",
                f"      console.error(\"[{page_name}] Loading:\", loading);",
                f"      console.error(\"[{page_name}] Error:\", error);",
                "    }",
                "  }, [policies, loading, error]);",
                "",
            ]
        )

        return "\n".join(lines) + "\n"

    def _build_policy_nav_hooks(self, context: _PageRenderContext) -> str:
        """Generate useMemo hooks for navigation buttons that target policy-protected pages."""
        if not context.policy_nav_checks:
            return ""

        lines: List[str] = []

        # Only add auth/policy hooks if not already added by table hooks
        if not context.policy_tables:
            if context.needs_set_user_role:
                lines.append("  const { user, userRole, logout, setUserRole } = useAuth();")
            else:
                lines.append("  const { userRole } = useAuth();")
            lines.append("  const { canPerformAction } = usePolicy();")
            lines.append("")

        for check in context.policy_nav_checks:
            lines.append(
                f"  const {check['var_name']} = useMemo(() => canPerformAction(\"{check['view_resource']}\", \"VIEW\", userRole), [canPerformAction, userRole]);"
            )

        lines.append("")
        return "\n".join(lines) + "\n"

    def _build_role_selector_hooks(self, context: _PageRenderContext, _role_names: List[str]) -> str:
        """Generate auth hooks for a simple role header when requested."""
        if context.policy_tables or context.policy_nav_checks or context.gui_policy_tables or context.gui_policy_nav_checks:
            return ""
        return "  const { user, userRole, setUserRole } = useAuth();\n\n"

    def _build_role_selector_jsx(self, role_names: List[str], *, max_width: str = "960px") -> str:
        """Minimal role selector header (kept intentionally unstyled)."""
        if not role_names:
            return ""
        options = "\n".join([f'          <option value="{r}">{r}</option>' for r in role_names])
        return (
            f"      <div style={{{{ display: \"flex\", justifyContent: \"space-between\", alignItems: \"center\", flexWrap: \"wrap\", gap: \"8px\", padding: \"12px 0\", margin: \"0 auto 16px auto\", maxWidth: {json.dumps(max_width)} }}}}>\n"
            "        <div>Role: <strong>{userRole}</strong></div>\n"
            "        <select value={userRole} onChange={(e) => setUserRole(e.target.value)} style={{ padding: \"6px 10px\", borderRadius: \"8px\" }} >\n"
            + options
            + "\n        </select>\n"
            "      </div>\n"
        )

    def _build_page_navigation_jsx(
        self,
        navigation_pages: List[Dict[str, str]],
        *,
        current_route: str,
        max_width: str = "960px",
    ) -> str:
        if len(navigation_pages) <= 1:
            return ""

        nav_link_style = "(({ isActive }) => ({ padding: \"8px 14px\", borderRadius: \"999px\", textDecoration: \"none\", fontWeight: 600, color: isActive ? \"#ffffff\" : \"#1f2937\", background: isActive ? \"#111827\" : \"#f3f4f6\", border: isActive ? \"1px solid #111827\" : \"1px solid #d1d5db\" }))"

        # Always include a "Home" link to "/" as the first navigation item so
        # entity pages have a clear way back to the home/dashboard page.
        items = [
            f"        <NavLink to=\"/\" style={{{nav_link_style}}}>🏠 Home</NavLink>",
        ]
        for page in navigation_pages:
            label = page["label"]
            route_path = page["route_path"]
            end_prop = " end" if route_path == current_route else ""
            items.append(
                f"        <NavLink to={json.dumps(route_path)}{end_prop} style={{{nav_link_style}}}>{label}</NavLink>"
            )

        return (
            f"      <div style={{{{ display: \"flex\", gap: \"10px\", flexWrap: \"wrap\", alignItems: \"center\", padding: \"0 0 18px 0\", margin: \"0 auto 8px auto\", maxWidth: {json.dumps(max_width)} }}}}>\n"
            + "\n".join(items)
            + "\n      </div>\n"
        )

    # ------------------------------------------------------------------ #
    # App.tsx generation for page routing
    # ------------------------------------------------------------------ #
    def _write_app_tsx(self, page_infos: List[Dict[str, Any]], meta: Dict[str, Any]) -> None:
        if not page_infos:
            return

        needs_backend_policy = bool(getattr(self, "_backend_policies_active", False)) or any(
            bool(page.get("needs_policy")) for page in page_infos
        )
        # has_protected_routes: True when any page has entity_slugs OR when backend
        # policies are active and any non-home route exists (route-path fallback).
        has_protected_routes = any(bool(page.get("entity_slugs")) for page in page_infos)
        if not has_protected_routes and needs_backend_policy:
            has_protected_routes = any(
                p.get("route_path", "/") not in ("/", "") for p in page_infos
            )
        needs_gui_policy = getattr(self, "_has_gui_policies", False)
        # needs_login controls LoginPage + RequireAuth guards.
        # AuthProvider is ALWAYS included so Home.tsx (useAuth) never crashes.
        needs_login = needs_backend_policy or needs_gui_policy

        default_route = None
        main_page_id = meta.get("main_page_id")
        for page in page_infos:
            if main_page_id and page.get("page_id") == main_page_id:
                default_route = page.get("route_path")
                break
        if not default_route:
            main_page = next((p for p in page_infos if p.get("is_main")), None)
            default_route = (main_page or page_infos[0]).get("route_path")

        import_lines = []
        for page in page_infos:
            import_lines.append(f"import {page['component_name']} from \"{page['file_name']}\";")
        imports = "\n".join(import_lines)

        route_lines = []
        for p in page_infos:
            entity_slugs = p.get("entity_slugs", [])
            if entity_slugs and needs_backend_policy:
                view_resource = f"{entity_slugs[0]}_list_view"
                inner = f"<ProtectedRoute viewResource=\"{view_resource}\"><{p['component_name']} /></ProtectedRoute>"
            else:
                inner = f"<{p['component_name']} />"
            if needs_login:
                route_lines.append(
                    f"            <Route path={json.dumps(p['route_path'])} element={{<RequireAuth>{inner}</RequireAuth>}} />"
                )
            else:
                route_lines.append(
                    f"            <Route path={json.dumps(p['route_path'])} element={{{inner}}} />"
                )
        routes = "\n".join(route_lines)

        require_auth_component = ""
        if needs_login:
            require_auth_component = (
                "\nconst RequireAuth: React.FC<{ children: React.ReactNode }> = ({ children }) => {\n"
                "  const { isAuthenticated } = useAuth();\n"
                "  if (!isAuthenticated) return <Navigate to=\"/login\" replace />;\n"
                "  return <>{children}</>;\n"
                "};\n"
            )

        app_contents = "".join(
            [
                "import React from \"react\";\n",
                "import { Routes, Route, Navigate } from \"react-router-dom\";\n",
                "import { TableProvider } from \"./contexts/TableContext\";\n",
                # AuthProvider is always imported — Home.tsx uses useAuth() unconditionally.
                # useAuth is only needed here when RequireAuth reads isAuthenticated.
                "import { AuthProvider" + (", useAuth" if needs_login else "") + " } from \"./contexts/AuthContext\";\n",
                "import { PolicyProvider } from \"./contexts/PolicyContext\";\n" if needs_backend_policy else "",
                "import { GUIPolicyProvider } from \"./contexts/GUIPolicyContext\";\n" if needs_gui_policy else "",
                "import ProtectedRoute from \"./components/ProtectedRoute\";\n" if has_protected_routes and needs_backend_policy else "",
                "import Home from \"./pages/Home\";\n",
                "import LoginPage from \"./pages/LoginPage\";\n" if needs_login else "",
                imports,
                "\n",
                require_auth_component,
                "\nfunction App() {\n",
                "  return (\n",
                "    <TableProvider>\n",
                # AuthProvider always wraps the tree so useAuth() in Home.tsx never throws.
                "      <AuthProvider>\n",
                "        <PolicyProvider>\n" if needs_backend_policy else "",
                "        <GUIPolicyProvider>\n" if needs_gui_policy else "",
                "      <div className=\"app-container\">\n",
                "        <main className=\"app-main\">\n",
                "          <Routes>\n",
                "            <Route path=\"/login\" element={<LoginPage />} />\n" if needs_login else "",
                routes,
                "\n",
                (f"            <Route path=\"/\" element={{<RequireAuth><Home /></RequireAuth>}} />\n" if needs_login else f"            <Route path=\"/\" element={{<Home />}} />\n"),
                "            <Route path=\"*\" element={<Navigate to=\"/\" replace />} />\n",
                "          </Routes>\n",
                "        </main>\n",
                "      </div>\n",
                "        </GUIPolicyProvider>\n" if needs_gui_policy else "",
                "        </PolicyProvider>\n" if needs_backend_policy else "",
                "      </AuthProvider>\n",
                "    </TableProvider>\n",
                "  );\n",
                "}\n",
                "export default App;\n",
            ]
        )

        app_path = self.build_generation_path("src/App.tsx")
        with open(app_path, "w", encoding="utf-8") as f:
            f.write(app_contents)

    def _generate_protected_route_component(self, page_infos: List[Dict[str, Any]]) -> None:
        """Generate ProtectedRoute.tsx if any page has policy-protected routes."""
        has_protected = any(bool(p.get("entity_slugs")) for p in page_infos)
        if not has_protected:
            return

        components_dir = self.build_generation_path("src/components")
        os.makedirs(components_dir, exist_ok=True)
        path = os.path.join(components_dir, "ProtectedRoute.tsx")

        content = (
            "import React from \"react\";\n"
            "import { useAuth } from \"../contexts/AuthContext\";\n"
            "import { usePolicy } from \"../contexts/PolicyContext\";\n"
            "\n"
            "interface ProtectedRouteProps {\n"
            "  viewResource: string;\n"
            "  children: React.ReactNode;\n"
            "}\n"
            "\n"
            "const ProtectedRoute: React.FC<ProtectedRouteProps> = ({ viewResource, children }) => {\n"
            "  const { userRole } = useAuth();\n"
            "  const { canPerformAction, loading } = usePolicy();\n"
            "\n"
            "  if (loading) {\n"
            "    return <div style={{ padding: \"40px\", textAlign: \"center\" }}>Loading...</div>;\n"
            "  }\n"
            "\n"
            "  const canView = canPerformAction(viewResource, \"VIEW\", userRole);\n"
            "\n"
            "  if (!canView) {\n"
            "    return (\n"
            "      <div style={{ padding: \"40px\", textAlign: \"center\" }}>\n"
            "        <h1>Access Denied</h1>\n"
            "        <p>You do not have permission to view this page with the role <strong>{userRole}</strong>.</p>\n"
            "      </div>\n"
            "    );\n"
            "  }\n"
            "\n"
            "  return <>{children}</>;\n"
            "};\n"
            "\n"
            "export default ProtectedRoute;\n"
        )

        with open(path, "w", encoding="utf-8") as f:
            f.write(content)

    # --------------------------------------------------------------------- #
    # GUI Policy helpers
    # --------------------------------------------------------------------- #

    def _preprocess_gui_policies(self):
        """Extract GUI policy rules into lookup structures for page generation."""
        gui_model = getattr(self, "_gui_policy_model", None)
        if not gui_model:
            self._has_gui_policies = False
            self._gui_screen_policies = {}
            self._gui_button_policies = {}
            self._gui_field_policies = {}
            self._gui_policy_roles = []
            return


        policy = gui_model
        if not isinstance(policy, Policy):
            if isinstance(gui_model, (list, tuple)):
                policy = next((p for p in gui_model if isinstance(p, Policy)), None)
            if not isinstance(policy, Policy):
                self._has_gui_policies = False
                self._gui_screen_policies = {}
                self._gui_button_policies = {}
                self._gui_field_policies = {}
                self._gui_policy_roles = []
                return

        from besser.BUML.metamodel.structural import Class, Property
        try:
            from besser.BUML.metamodel.gui import Button, Screen
        except ImportError:
            Screen = None
            Button = None

        screen_policies = {}
        button_policies = {}
        field_policies = {}
        roles = {}

        rules_iter = policy.rules
        if isinstance(rules_iter, set):
            rules_iter = sorted(rules_iter, key=lambda r: r.id if hasattr(r, "id") else "")

        for rule in rules_iter:
            if not isinstance(rule, PolicyRule):
                continue

            role = rule.subject
            roles[role.id] = role.name

            resource = rule.resource
            perm = rule.permission.value
            effect = rule.effect.value

            # Duck-typing fallback for _GuiResource shims from the WME converter.
            if hasattr(resource, "_gui_resource_type"):
                res_name = resource.name
                res_type = resource._gui_resource_type
            elif Screen and isinstance(resource, Screen):
                res_name = resource.name
                res_type = "screen"
            elif isinstance(resource, Class):
                res_name = resource.name
                res_type = "screen"
            elif Button and isinstance(resource, Button):
                res_name = resource.name
                res_type = "button"
            elif isinstance(resource, Property):
                owner_name = getattr(resource.owner, "name", "") if resource.owner else ""
                res_name = f"{owner_name}_{resource.name}" if owner_name else resource.name
                res_type = "field"
            else:
                res_name = getattr(resource, "name", str(resource))
                res_type = "component"

            entry = {
                "rule_id": rule.id,
                "role_id": role.id,
                "role_name": role.name,
                "effect": effect,
                "permission": perm,
                "resource_name": res_name,
            }

            if res_type == "screen":
                screen_policies.setdefault(res_name, []).append(entry)
            elif res_type == "button":
                button_policies.setdefault(res_name, []).append(entry)
            elif res_type == "field":
                field_policies.setdefault(res_name, []).append(entry)
            else:
                screen_policies.setdefault(res_name, []).append(entry)

        self._gui_screen_policies = screen_policies
        self._gui_button_policies = button_policies
        self._gui_field_policies = field_policies
        self._gui_policy_roles = list(roles.values())
        self._has_gui_policies = bool(screen_policies or button_policies or field_policies)

    def _find_matching_gui_screen_resource(self, entity_slug: str) -> Optional[str]:
        entity_lower = entity_slug.lower()
        for resource_name in self._gui_screen_policies:
            resource_lower = resource_name.lower()
            if entity_lower in resource_lower or resource_lower in entity_lower:
                return resource_name
        return None

    def _find_matching_gui_button_resources(self, entity_slug: str) -> Dict[str, Optional[str]]:
        entity_lower = entity_slug.lower()
        result: Dict[str, Optional[str]] = {"add": None, "edit": None, "delete": None}
        for resource_name in self._gui_button_policies:
            resource_lower = resource_name.lower()
            if entity_lower in resource_lower or resource_lower in entity_lower:
                if "add" in resource_lower:
                    result["add"] = resource_name
                elif "edit" in resource_lower:
                    result["edit"] = resource_name
                elif "delete" in resource_lower:
                    result["delete"] = resource_name
                else:
                    for action in ("edit", "delete", "add"):
                        if result[action] is None:
                            result[action] = resource_name
                            break
        return result

    def _find_matching_gui_field_resources(self, entity_slug: str) -> Dict[str, Dict[str, Any]]:
        entity_lower = entity_slug.lower()
        matching = {}
        for resource_name, rules in self._gui_field_policies.items():
            # WME GUI panel format: "Book List: Pages" (owner ": " field label)
            if ": " in resource_name:
                owner_part, field_label = resource_name.split(": ", 1)
                owner_lower = owner_part.lower()
                if entity_lower in owner_lower or owner_lower in entity_lower:
                    # Lowercase field label matches col.field (e.g. "Pages" -> "pages")
                    field_name = field_label.lower()
                    matching[field_name] = {"rules": rules, "resource_name": resource_name}
            else:
                # Legacy underscore format: "owner_field"
                parts = resource_name.split("_", 1)
                owner_lower = parts[0].lower() if parts else resource_name.lower()
                if entity_lower in owner_lower or owner_lower in entity_lower:
                    field_name = parts[1] if len(parts) > 1 else resource_name
                    matching[field_name] = {"rules": rules, "resource_name": resource_name}
        return matching

    def _register_gui_policy_table_context(
        self,
        node: Dict[str, Any],
        component_id: str,
        context: _PageRenderContext,
    ) -> Optional[str]:
        options = node.get("chart")
        if not isinstance(options, dict):
            return None

        entity_name = self._infer_table_entity_name(node)
        if not entity_name:
            return None

        columns = options.get("columns")
        form_columns = options.get("formColumns", options.get("form_columns"))
        if not isinstance(columns, list) or not isinstance(form_columns, list):
            return None

        field_resources = self._find_matching_gui_field_resources(entity_name)
        button_resources = self._find_matching_gui_button_resources(entity_name)
        has_any_button = any(v is not None for v in button_resources.values())
        if not field_resources and not has_any_button:
            return None

        table_key = self._sanitize_identifier(component_id or entity_name.lower())
        options_var_name = f"guiTableOptions_{table_key}"

        has_mask = any(
            any(r["permission"] == "MASK" for r in entry["rules"])
            for entry in field_resources.values()
        )
        if has_mask:
            context.has_gui_mask_fields = True

        context.imports.add("AuthContext")
        context.imports.add("GUIPolicyContext")

        # When the backend policy already registered this table, attach GUI
        # resources to that entry so _build_policy_table_hooks can apply
        # masking on top of the backend-filtered columns.  This avoids
        # generating a duplicate options variable for the same table.
        backend_entry = next(
            (t for t in context.policy_tables if t.get("key") == table_key), None
        )
        if backend_entry is not None:
            backend_entry["gui_field_resources"] = field_resources
            backend_entry["gui_button_resources"] = button_resources
            return None  # backend table entry is the authoritative options var

        if any(entry.get("key") == table_key for entry in context.gui_policy_tables):
            return options_var_name

        base_options = dict(options)
        base_options.pop("columns", None)
        base_options.pop("formColumns", None)
        base_options.pop("form_columns", None)

        context.gui_policy_tables.append(
            {
                "key": table_key,
                "entity_name": entity_name,
                "columns": columns,
                "form_columns": form_columns,
                "base_options": base_options,
                "options_var_name": options_var_name,
                "field_resources": field_resources,
                "button_resources": button_resources,
            }
        )
        return options_var_name

    def _build_gui_policy_hooks(self, context: _PageRenderContext, _page_name: str) -> str:
        if not context.gui_policy_tables:
            return ""

        lines: List[str] = []

        if not context.policy_tables and not context.policy_nav_checks:
            if context.needs_set_user_role:
                lines.append("  const { user, userRole, logout, setUserRole } = useAuth();")
            else:
                lines.append("  const { userRole } = useAuth();")
            lines.append("")

        lines.append("  const { shouldHide, isEnabled, shouldMask } = useGUIPolicy();")
        lines.append("")

        for table in context.gui_policy_tables:
            key = table["key"]
            all_columns_var = f"guiAllColumns_{key}"
            all_form_columns_var = f"guiAllFormColumns_{key}"
            filtered_columns_var = f"guiFilteredColumns_{key}"
            filtered_form_columns_var = f"guiFilteredFormColumns_{key}"
            options_var = table["options_var_name"]
            field_resources = table["field_resources"]

            lines.append(f"  const {all_columns_var} = useMemo(() => {json.dumps(table['columns'], ensure_ascii=False)}, []);")
            lines.append(f"  const {all_form_columns_var} = useMemo(() => {json.dumps(table['form_columns'], ensure_ascii=False)}, []);")

            if field_resources:
                field_checks = []
                for field_name, field_info in field_resources.items():
                    field_checks.append((field_name, field_info["resource_name"]))

                lines.append(f"  const {filtered_columns_var} = useMemo(() => {{")
                lines.append(f"    return {all_columns_var}.filter((col: any) => {{")
                lines.append("      const fieldName = col.field || col.path;")
                for field_name, resource_full in field_checks:
                    lines.append(f"      if (fieldName === \"{field_name}\" && shouldHide(\"{resource_full}\", userRole)) return false;")
                lines.append("      return true;")
                lines.append("    }).map((col: any) => {")
                for field_name, resource_full in field_checks:
                    lines.append(f"      if ((col.field || col.path) === \"{field_name}\" && shouldMask(\"{resource_full}\", userRole)) {{")
                    lines.append("        return { ...col, mask: true };")
                    lines.append("      }")
                lines.append("      return col;")
                lines.append("    });")
                lines.append(f"  }}, [{all_columns_var}, shouldHide, shouldMask, userRole]);")

                lines.append(f"  const {filtered_form_columns_var} = useMemo(() => {{")
                lines.append(f"    return {all_form_columns_var}.filter((col: any) => {{")
                lines.append("      const fieldName = col.field || col.path;")
                for field_name, resource_full in field_checks:
                    lines.append(f"      if (fieldName === \"{field_name}\" && shouldHide(\"{resource_full}\", userRole)) return false;")
                lines.append("      return true;")
                lines.append("    });")
                lines.append(f"  }}, [{all_form_columns_var}, shouldHide, userRole]);")
            else:
                lines.append(f"  const {filtered_columns_var} = {all_columns_var};")
                lines.append(f"  const {filtered_form_columns_var} = {all_form_columns_var};")

            button_resources = table.get("button_resources", {})
            can_create_var = f"guiCanCreate_{key}"
            can_edit_var = f"guiCanEdit_{key}"
            can_delete_var = f"guiCanDelete_{key}"
            add_res = button_resources.get("add")
            edit_res = button_resources.get("edit")
            delete_res = button_resources.get("delete")
            if add_res:
                lines.append(f"  const {can_create_var} = useMemo(() => isEnabled(\"{add_res}\", userRole), [isEnabled, userRole]);")
            else:
                lines.append(f"  const {can_create_var} = true;")
            if edit_res:
                lines.append(f"  const {can_edit_var} = useMemo(() => isEnabled(\"{edit_res}\", userRole), [isEnabled, userRole]);")
            else:
                lines.append(f"  const {can_edit_var} = true;")
            if delete_res:
                lines.append(f"  const {can_delete_var} = useMemo(() => isEnabled(\"{delete_res}\", userRole), [isEnabled, userRole]);")
            else:
                lines.append(f"  const {can_delete_var} = true;")

            base_options_json = json.dumps(table["base_options"], ensure_ascii=False)
            lines.append(f"  const {options_var} = useMemo(() => ({{")
            lines.append(f"    ...{base_options_json},")
            lines.append("    actionButtons: true,")
            lines.append(f"    canCreate: {can_create_var},")
            lines.append(f"    canEdit: {can_edit_var},")
            lines.append(f"    canDelete: {can_delete_var},")
            lines.append(f"    columns: {filtered_columns_var},")
            lines.append(f"    formColumns: {filtered_form_columns_var},")
            lines.append(f"  }}), [{can_create_var}, {can_edit_var}, {can_delete_var}, {filtered_columns_var}, {filtered_form_columns_var}]);")
            lines.append("")

        return "\n".join(lines) + "\n"

    def _build_gui_policy_nav_hooks(self, context: _PageRenderContext) -> str:
        if not context.gui_policy_nav_checks:
            return ""

        lines: List[str] = []

        if not context.policy_tables and not context.policy_nav_checks and not context.gui_policy_tables:
            if context.needs_set_user_role:
                lines.append("  const { user, userRole, logout, setUserRole } = useAuth();")
            else:
                lines.append("  const { userRole } = useAuth();")
            lines.append("  const { shouldHide } = useGUIPolicy();")
            lines.append("")

        for check in context.gui_policy_nav_checks:
            lines.append(
                f"  const {check['var_name']} = useMemo(() => !shouldHide(\"{check['screen_resource']}\", userRole), [shouldHide, userRole]);"
            )

        lines.append("")
        return "\n".join(lines) + "\n"

    def _build_gui_screen_access_check(self, context: _PageRenderContext) -> str:
        if not context.gui_policy_tables and not context.gui_policy_nav_checks:
            return ""

        for table in context.gui_policy_tables:
            entity_name = table["entity_name"]
            screen_resource = self._find_matching_gui_screen_resource(entity_name)
            if screen_resource:
                lines = [
                    f"  const screenHidden = useMemo(() => shouldHide(\"{screen_resource}\", userRole), [shouldHide, userRole]);",
                    "  if (screenHidden) {",
                    "    return (",
                    "      <div style={{ padding: \"40px\", textAlign: \"center\" }}>",
                    "        <h1>Access Denied</h1>",
                    "        <p>You do not have permission to view this page with the role <strong>{userRole}</strong>.</p>",
                    "      </div>",
                    "    );",
                    "  }",
                    "",
                ]
                return "\n".join(lines) + "\n"
        return ""

    def _build_mask_utility(self, context: _PageRenderContext) -> str:
        if not context.has_gui_mask_fields:
            return ""
        return (
            "const maskValue = (value: any): string => {\n"
            "  if (value === null || value === undefined) return \"\";\n"
            "  const str = String(value);\n"
            "  if (str.length <= 2) return \"*\".repeat(str.length);\n"
            "  return str[0] + \"*\".repeat(str.length - 2) + str[str.length - 1];\n"
            "};\n\n"
        )
    # --------------------------------------------------------------------- #
    # Context builders
    # --------------------------------------------------------------------- #
    # End of file
