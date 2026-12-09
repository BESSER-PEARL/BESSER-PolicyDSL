"""
SQL Access Control Generator
----------------------------
Generates database-level access control statements from a BESSER Policy model.

- For PostgreSQL / MySQL / MariaDB / MSSQL: emits standard GRANT / REVOKE statements.
- For SQLite: emits CREATE VIEW statements per role (SQLite has no role/grant system).

Output files
~~~~~~~~~~~~
  access_control_<dialect>.sql   — run this against your database after the DDL
  access_control_sqlite_views.sql — SQLite-specific: views visible inside the .db file
"""

import os
import sqlite3
from datetime import datetime
from typing import Dict, List, Optional

from besser.BUML.metamodel.structural import DomainModel, Class
from besser.BUML.metamodel.policy_aware.policy_aware import (
    Policy, PolicyRule, Role, EffectType, PermissionType,
)
from besser.generators import GeneratorInterface
from besser.generators.structural_utils import get_foreign_keys


# ---------------------------------------------------------------------------
# Mapping: BESSER PermissionType -> SQL privilege keyword(s)
# ---------------------------------------------------------------------------
_PERM_TO_SQL = {
    PermissionType.VIEW:    ["SELECT"],
    PermissionType.CREATE:  ["INSERT"],
    PermissionType.EDIT:    ["UPDATE"],
    PermissionType.DELETE:  ["DELETE"],
    PermissionType.EXECUTE: ["EXECUTE"],
    # MASK / HIDE are handled specially — not a direct SQL privilege
    PermissionType.MASK:    [],
    PermissionType.HIDE:    [],
    PermissionType.ENABLE:  [],
    PermissionType.DISABLE: [],
}

# Dialects that support real GRANT / REVOKE / ROLE
_GRANT_DIALECTS = {"postgresql", "mysql", "mariadb", "mssql", "oracle"}


class SQLAccessControlGenerator(GeneratorInterface):
    """Generates SQL access-control statements from a BESSER Policy model.

    Args:
        model (DomainModel): The structural (class diagram) model.
        policy (Policy): The policy model containing roles and rules.
        output_dir (str, optional): Directory to write output files.
        sql_dialect (str): One of sqlite, postgresql, mysql, mariadb, mssql, oracle.
        orm_compatible (bool): Grant entity-level SELECT for ORM-backed web apps;
            API serialization remains responsible for field-level masking.
    """

    def __init__(
        self,
        model: DomainModel,
        policy: Policy,
        output_dir: Optional[str] = None,
        sql_dialect: str = "sqlite",
        orm_compatible: bool = False,
    ):
        super().__init__(model, output_dir)
        self.policy = policy
        self.sql_dialect = sql_dialect.lower()
        self.orm_compatible = orm_compatible

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------

    def generate(self):
        final_output_dir = self.output_dir or os.path.join(os.getcwd(), "output")
        os.makedirs(final_output_dir, exist_ok=True)

        if self.sql_dialect == "sqlite":
            self._generate_sqlite_views(final_output_dir)
        elif self.sql_dialect in _GRANT_DIALECTS:
            self._generate_grant_revoke(final_output_dir)
        else:
            raise ValueError(
                f"Unsupported dialect '{self.sql_dialect}'. "
                f"Choose one of: sqlite, {', '.join(sorted(_GRANT_DIALECTS))}"
            )

    # ------------------------------------------------------------------
    # SQLite path — VIEWs stored inside the .db file
    # ------------------------------------------------------------------

    def _generate_sqlite_views(self, output_dir: str):
        """
        SQLite does not support GRANT/REVOKE.
        Instead we create one VIEW per (role, table) combination that exposes
        only the columns the role is permitted to see.
        These views ARE stored inside the .db file and are visible with any
        SQLite browser tool.
        """
        lines = self._header("sqlite (views)")
        lines.append("-- NOTE: SQLite has no GRANT/REVOKE. Access control is implemented")
        lines.append("--       as restricted VIEWs. Each view exposes only the columns")
        lines.append("--       allowed for that role. Apply by running this file with:")
        lines.append("--       sqlite3 your_app.db < access_control_sqlite_views.sql")
        lines.append("")

        tables = self._table_names()
        roles  = self._collect_roles()

        for role in roles:
            role_tag = role.name.lower().replace(" ", "_")
            lines.append(f"-- ── Role: {role.name} ──────────────────────────────────────")

            for table_name in tables:
                class_obj = self._find_class(table_name)
                if class_obj is None:
                    continue

                visible_cols = self._visible_columns_for_role(role, class_obj)

                if not visible_cols:
                    # Role has no VIEW permission on this table — skip
                    lines.append(f"-- {role.name}: no SELECT access on '{table_name}'")
                    continue

                view_name = f"v_{role_tag}_{table_name.lower()}"
                col_list  = ", ".join(visible_cols)

                lines.append(f"DROP VIEW IF EXISTS {view_name};")
                lines.append(f"CREATE VIEW {view_name} AS")
                lines.append(f"    SELECT {col_list}")
                lines.append(f"    FROM {table_name.lower()};")
                lines.append("")

        lines.append("-- End of SQLite access-control views")

        out_path = os.path.join(output_dir, "access_control_sqlite_views.sql")
        self._write(out_path, lines)
        print(f"[SQLAccessControlGenerator] Written: {out_path}")

        # Try to apply views directly to the .db file if it already exists.
        # The FastAPI/SQLAlchemy web-app generator puts the DB at:
        #   backend/data/<ModelName>.db   (current default via "sqlite:///./data/…")
        # Older or custom builds may use:
        #   backend/<ModelName>.db
        # Standalone SQLAlchemy-only generation: no DB yet (created at runtime).
        db_name = (self.model.name or "db").replace(" ", "_") + ".db"
        candidate_paths = [
            os.path.join(output_dir, "backend", "data", db_name),
            os.path.join(output_dir, "backend", db_name),
            os.path.join(output_dir, "data", db_name),
            os.path.join(output_dir, db_name),
        ]
        sql_text = "\n".join(lines)
        applied = False
        for db_path in candidate_paths:
            if os.path.exists(db_path):
                self._apply_views_to_sqlite(db_path, sql_text)
                applied = True
                break
        if not applied:
            # DB does not exist yet — it is created at app startup by SQLAlchemy.
            # Write a helper script the user can run once after starting the app.
            self._write_sqlite_apply_script(output_dir, db_name)

    # ------------------------------------------------------------------
    # PostgreSQL / MySQL / MariaDB / MSSQL / Oracle — real GRANT / REVOKE
    # ------------------------------------------------------------------

    def _generate_grant_revoke(self, output_dir: str):
        """Emit dialect-correct DCL statements.

        Dialect notes (from DCL Wikipedia + official docs):
          postgresql — GRANT/REVOKE with double-quoted identifiers, DO $$ block
                       for idempotent role creation, REVOKE FROM PUBLIC.
          mysql      — Account-Management syntax: roles quoted 'name', tables
                       `db`.`table`, column backtick-quoted.  No PUBLIC concept.
          mariadb    — Like MySQL but roles are bare identifiers (no @host needed).
          mssql      — T-SQL: [bracket] identifiers, dbo schema, CREATE ROLE with
                       IF NOT EXISTS guard via sys.database_principals.  Has DENY
                       (explicit ban — different from REVOKE).
          oracle     — PL/SQL: bare identifiers (no IF NOT EXISTS for roles),
                       schema-qualified tables, REVOKE FROM PUBLIC supported.
        """
        dialect = self.sql_dialect
        db_name = (self.model.name or "mydb").lower().replace(" ", "_")
        tables  = self._table_names()
        roles   = self._collect_roles()

        lines = self._header(dialect)

        # ── 1. Create roles (idempotent where the dialect supports it) ──
        lines.append("-- ── Step 1: Create roles ────────────────────────────────────")
        for role in roles:
            db_role_name = self._database_role_name(role.name, dialect)
            lines.extend(self._create_role_stmts(db_role_name, dialect))
        lines.append("")

        # ── 2. Revoke public defaults (PostgreSQL and Oracle only) ───────
        lines.append("-- ── Step 2: Revoke default public access ───────────────────")
        for table_name in tables:
            stmt = self._revoke_public_stmt(table_name, dialect, db_name)
            if stmt:
                lines.append(stmt)
        lines.append("")

        # ── 3. Per-role grants / denies ───────────────────────────────────
        lines.append("-- ── Step 3: Grant / Deny privileges per role ───────────────")
        for role in roles:
            lines.append(f"-- Role: {role.name}")
            db_role_name = self._database_role_name(role.name, dialect)
            # Revoke all existing privileges for this role on every table so that
            # re-running this script is idempotent and removes any extra grants
            # that were applied manually (e.g. a previous "full privileges" override).
            for table_name in tables:
                stmt = self._revoke_role_stmt(table_name, db_role_name, dialect, db_name)
                if stmt:
                    lines.append(stmt)
            for table_name in tables:
                class_obj = self._find_class(table_name)
                if class_obj is None:
                    endpoints = self._many_to_many_associations().get(table_name)
                    if endpoints and all(
                        (endpoint := self._find_class(class_name)) is not None
                        and self._has_select_privilege(role, endpoint)
                        for class_name in endpoints
                    ):
                        lines.append(self._grant_stmt("SELECT", table_name, db_role_name, dialect, db_name))
                    continue

                allow_privs, deny_privs, masked_cols = self._privileges_for_role(
                    role, class_obj
                )
                if self.orm_compatible and masked_cols is not None:
                    allow_privs.append("SELECT")
                    masked_cols = None

                # Table-level GRANTs
                for priv in allow_privs:
                    lines.append(self._grant_stmt(priv, table_name, db_role_name, dialect, db_name))

                # Denied privileges.
                # After "REVOKE ALL FROM PUBLIC", roles start with zero privileges, so
                # REVOKE is only meaningful when overriding a GRANT issued earlier in this
                # script (e.g. a role that is also a member of a broader group that was
                # granted something).  For MSSQL we always emit DENY because it has a
                # stronger semantic than REVOKE even on a clean-slate DB.
                for priv in deny_privs:
                    if dialect == "mssql" or priv in allow_privs:
                        # MSSQL: explicit DENY overrides any inherited GRANT.
                        # Others: only REVOKE when we also GRANTed (prevents no-op noise).
                        lines.extend(
                            self._deny_or_revoke_stmts(priv, table_name, db_role_name, dialect, db_name)
                        )

                # Column-level SELECT when only a subset of columns is visible
                if masked_cols:
                    lines.append(
                        self._grant_column_stmt(masked_cols, table_name, db_role_name, dialect, db_name)
                    )

            lines.append("")

        # ── 4. Grant role membership to the app connection user (PostgreSQL) ──
        # SET ROLE requires the session user to be a member of the target role
        # (or to be a superuser).  Running this script as the same privileged
        # user that is in DATABASE_URL grants membership automatically.
        # If you run this script as a different account than the one in
        # DATABASE_URL, execute these GRANTs manually against your database.
        if dialect == "postgresql":
            lines.append("-- ── Step 4: Grant role membership to the application connection user ──")
            lines.append("-- The app uses SET ROLE to switch to each application role per request.")
            lines.append("-- The connecting DB user (from DATABASE_URL) must be a member of every")
            lines.append("-- application role.  Running this script as that same user grants it.")
            lines.append("-- If you run this script as a different account, run these GRANTs manually.")
            for role in roles:
                db_role_name = self._database_role_name(role.name, dialect)
                lines.append(f'GRANT "{db_role_name}" TO CURRENT_USER;')
            lines.append("")

        lines.append(f"-- End of access-control script ({dialect})")

        filename = f"access_control_{dialect}.sql"
        out_path = os.path.join(output_dir, filename)
        self._write(out_path, lines)
        print(f"[SQLAccessControlGenerator] Written: {out_path}")

    # ------------------------------------------------------------------
    # Dialect-specific statement builders
    # ------------------------------------------------------------------

    @staticmethod
    def _database_role_name(role_name: str, dialect: str) -> str:
        """Match PostgreSQL role names to the app's lowercase role normalization."""
        return role_name.lower() if dialect == "postgresql" else role_name

    @staticmethod
    def _create_role_stmts(role_name: str, dialect: str) -> List[str]:
        """Return the line(s) that create a role, idempotently where possible."""
        if dialect == "postgresql":
            # Role name is double-quoted to handle reserved words (e.g. "user").
            return [
                "DO $$ BEGIN",
                f'  CREATE ROLE "{role_name}";',
                "EXCEPTION WHEN duplicate_object THEN NULL;",
                "END $$;",
            ]
        if dialect == "mysql":
            # MySQL 8+: CREATE ROLE IF NOT EXISTS — roles quoted like strings
            return [f"CREATE ROLE IF NOT EXISTS '{role_name}';"]
        if dialect == "mariadb":
            # MariaDB: bare identifier, IF NOT EXISTS supported
            return [f"CREATE ROLE IF NOT EXISTS {role_name};"]
        if dialect == "mssql":
            # T-SQL: CREATE ROLE guarded by a check on sys.database_principals
            return [
                f"IF NOT EXISTS (",
                f"    SELECT 1 FROM sys.database_principals",
                f"    WHERE name = N'{role_name}' AND type = 'R'",
                f")",
                f"    CREATE ROLE [{role_name}];",
            ]
        if dialect == "oracle":
            # Oracle has no IF NOT EXISTS for roles; wrap in PL/SQL to suppress ORA-01921
            return [
                "BEGIN",
                f"  EXECUTE IMMEDIATE 'CREATE ROLE {role_name}';",
                "EXCEPTION WHEN OTHERS THEN",
                "  IF SQLCODE != -1921 THEN RAISE; END IF;",
                "END;",
                "/",
            ]
        return [f"CREATE ROLE {role_name};"]

    @staticmethod
    def _revoke_role_stmt(table_name: str, role_name: str, dialect: str, db_name: str) -> str:
        """Return REVOKE ALL … FROM <role> to clean slate before re-granting."""
        t = table_name.lower()
        if dialect == "postgresql":
            return f'REVOKE ALL ON TABLE "{t}" FROM "{role_name}";'
        if dialect == "mysql":
            return f"REVOKE ALL ON `{db_name}`.`{t}` FROM '{role_name}';"
        if dialect == "mariadb":
            return f"REVOKE ALL ON `{db_name}`.`{t}` FROM {role_name};"
        if dialect == "mssql":
            return f"REVOKE ALL ON [dbo].[{t}] FROM [{role_name}];"
        if dialect == "oracle":
            return f"REVOKE ALL ON {t} FROM {role_name};"
        return ""

    @staticmethod
    def _revoke_public_stmt(table_name: str, dialect: str, db_name: str) -> str:
        """Return REVOKE … FROM PUBLIC where supported, or empty string."""
        t = table_name.lower()
        if dialect == "postgresql":
            return f'REVOKE ALL ON TABLE "{t}" FROM PUBLIC;'
        if dialect == "oracle":
            return f"REVOKE ALL ON {t} FROM PUBLIC;"
        # MySQL / MariaDB have no PUBLIC pseudo-role.
        # MSSQL's PUBLIC exists but removing ALL from it is rarely correct.
        return ""

    @staticmethod
    def _grant_stmt(priv: str, table_name: str, role_name: str, dialect: str, db_name: str) -> str:
        """Return a single GRANT privilege statement."""
        t = table_name.lower()
        if dialect == "postgresql":
            return f'GRANT {priv} ON TABLE "{t}" TO "{role_name}";'
        if dialect == "mysql":
            return f"GRANT {priv} ON `{db_name}`.`{t}` TO '{role_name}';"
        if dialect == "mariadb":
            return f"GRANT {priv} ON `{db_name}`.`{t}` TO {role_name};"
        if dialect == "mssql":
            return f"GRANT {priv} ON [dbo].[{t}] TO [{role_name}];"
        if dialect == "oracle":
            return f"GRANT {priv} ON {t} TO {role_name};"
        return f"GRANT {priv} ON {t} TO {role_name};"

    @staticmethod
    def _deny_or_revoke_stmts(
        priv: str, table_name: str, role_name: str, dialect: str, db_name: str
    ) -> List[str]:
        """MSSQL uses DENY (explicit ban); all other dialects use REVOKE."""
        t = table_name.lower()
        if dialect == "mssql":
            # DENY prevents the privilege even if the user is also a member
            # of another role that GRANTs it — stronger than REVOKE.
            return [f"DENY {priv} ON [dbo].[{t}] TO [{role_name}];"]
        if dialect == "postgresql":
            return [f'REVOKE {priv} ON TABLE "{t}" FROM "{role_name}";']
        if dialect == "mysql":
            return [f"REVOKE {priv} ON `{db_name}`.`{t}` FROM '{role_name}';"]
        if dialect == "mariadb":
            return [f"REVOKE {priv} ON `{db_name}`.`{t}` FROM {role_name};"]
        if dialect == "oracle":
            return [f"REVOKE {priv} ON {t} FROM {role_name};"]
        return [f"REVOKE {priv} ON {t} FROM {role_name};"]

    @staticmethod
    def _grant_column_stmt(
        cols: List[str], table_name: str, role_name: str, dialect: str, db_name: str
    ) -> str:
        """Return a column-level GRANT SELECT statement."""
        t = table_name.lower()
        if dialect == "postgresql":
            col_list = ", ".join(f'"{c}"' for c in cols)
            return f'GRANT SELECT ({col_list}) ON TABLE "{t}" TO "{role_name}";'
        if dialect == "mysql":
            col_list = ", ".join(f"`{c}`" for c in cols)
            return f"GRANT SELECT ({col_list}) ON `{db_name}`.`{t}` TO '{role_name}';"
        if dialect == "mariadb":
            col_list = ", ".join(f"`{c}`" for c in cols)
            return f"GRANT SELECT ({col_list}) ON `{db_name}`.`{t}` TO {role_name};"
        if dialect == "mssql":
            # T-SQL column-level: GRANT SELECT ON table(col1, col2) TO role
            col_list = ", ".join(f"[{c}]" for c in cols)
            return f"GRANT SELECT ON [dbo].[{t}]({col_list}) TO [{role_name}];"
        if dialect == "oracle":
            col_list = ", ".join(cols)
            return f"GRANT SELECT ({col_list}) ON {t} TO {role_name};"
        col_list = ", ".join(cols)
        return f"GRANT SELECT ({col_list}) ON {t} TO {role_name};"

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _collect_roles(self) -> List[Role]:
        seen, roles = set(), []
        for rule in self.policy.rules:
            subj = rule.subject
            if isinstance(subj, Role) and subj.id not in seen:
                seen.add(subj.id)
                roles.append(subj)
        return roles

    def _table_names(self) -> List[str]:
        return [
            cls.name
            for cls in self.model.get_classes()
        ] + list(self._many_to_many_associations())

    def _many_to_many_associations(self) -> Dict[str, List[str]]:
        """Return generated junction-table names and their endpoint classes."""
        return {
            association.name.lower(): [end.type.name for end in association.ends]
            for association in sorted(self.model.associations, key=lambda item: item.name)
            if len(association.ends) == 2
            and all(end.multiplicity.max > 1 for end in association.ends)
        }

    def _has_select_privilege(self, role: Role, class_obj: Class) -> bool:
        allow_privs, _, column_grants = self._privileges_for_role(role, class_obj)
        return "SELECT" in allow_privs or column_grants is not None

    def _find_class(self, table_name: str) -> Optional[Class]:
        for cls in self.model.get_classes():
            if cls.name == table_name:
                return cls
        return None

    def _fk_columns_for_class(self, class_obj: Class) -> List[str]:
        """Return the FK column names that the SQLAlchemy generator adds to this class's table.

        Many-to-one and one-to-one associations introduce a ``{property_name}_id``
        column on the owning side.  ``get_foreign_keys`` returns exactly this mapping,
        so we collect the FK column names for *class_obj* from there.
        """
        fkeys: Dict[str, List[str]] = get_foreign_keys(self.model)
        cols: List[str] = []
        for class_name, prop_name in fkeys.values():
            if class_name == class_obj.name:
                cols.append(f"{prop_name}_id")
        return cols

    @staticmethod
    def _entity_slug(class_obj: Class) -> str:
        """Normalise class name to the same slug used in WME resource IDs.

        policy_diagram_processor.py uses lowercase + underscores for all
        resource IDs (e.g. "Library" → "library", "BookAuthor" → "book_author").
        """
        import re as _re
        value = (class_obj.name or "").strip().lower()
        value = _re.sub(r"[^a-z0-9]+", "_", value).strip("_")
        return value or "resource"

    def _rules_for(self, role: Role, class_obj: Class) -> List[PolicyRule]:
        """Return all policy rules for *role* that concern *class_obj*.

        WME policy rules use _NamedResource objects whose .id follows the
        patterns:
          - "<entity_slug>_list_view"   (VIEW action)
          - "<entity_slug>_create_action" / _edit_action / _delete_action
          - a list of _NamedResource(id="<entity_slug>.<field>")  (field visibility)

        We match by entity slug extracted from the resource id, NOT by class name.
        """
        entity_slug = self._entity_slug(class_obj)
        result: List[PolicyRule] = []
        for r in self.policy.rules:
            if not (isinstance(r.subject, Role) and r.subject.id == role.id):
                continue
            resource = r.resource
            if resource is None:
                continue
            # Case 1: single _NamedResource → id like "library_list_view"
            if hasattr(resource, "id") and not isinstance(resource, (list, tuple)):
                if str(resource.id).startswith(entity_slug + "_"):
                    result.append(r)
            # Case 2: list of _NamedResource → ids like "library.name"
            elif isinstance(resource, (list, tuple)):
                for item in resource:
                    if hasattr(item, "id") and str(item.id).startswith(entity_slug + "."):
                        result.append(r)
                        break
        return result

    def _visible_columns_for_role(self, role: Role, class_obj: Class) -> List[str]:
        """Return columns visible to the role (for SQLite view generation).

        Returns [] if the role has no VIEW (SELECT) permission on this table.
        Returns all columns if VIEW is granted but no field-level rule exists.
        Returns only the listed fields when a field-visibility rule is present.
        """
        entity_slug = self._entity_slug(class_obj)
        rules = self._rules_for(role, class_obj)

        # Role must have an explicit ALLOW on the list_view resource
        has_view = any(
            r.permission == PermissionType.VIEW
            and r.effect == EffectType.ALLOW
            and hasattr(r.resource, "id")
            and not isinstance(r.resource, (list, tuple))
            and str(r.resource.id) == f"{entity_slug}_list_view"
            for r in rules
        )
        if not has_view:
            return []

        # Include FK columns so a partial field policy on a class that owns
        # a foreign key (e.g. book.locatedIn_id) is detected as a restriction.
        all_cols = ["id"] + [a.name for a in class_obj.attributes] + self._fk_columns_for_class(class_obj)

        # Find field-visibility rules (resource is a list of "entity.field" items)
        field_rules = [
            r for r in rules
            if isinstance(r.resource, (list, tuple))
            and r.permission == PermissionType.VIEW
            and r.effect == EffectType.ALLOW
        ]

        if not field_rules:
            # No field restriction — all columns are visible
            return all_cols

        # Return only the fields listed in the field-visibility rule (plus "id")
        attr_names = {a.name for a in class_obj.attributes}
        visible: List[str] = ["id"]
        for rule in field_rules:
            for item in rule.resource:
                if hasattr(item, "id"):
                    item_id = str(item.id)
                    if "." in item_id:
                        field_name = item_id.split(".", 1)[1]
                        if field_name in attr_names and field_name not in visible:
                            visible.append(field_name)
        for fk_column in self._fk_columns_for_class(class_obj):
            if fk_column not in visible:
                visible.append(fk_column)
        return visible

    def _privileges_for_role(self, role: Role, class_obj: Class):
        """Return (allow_privs, deny_privs, column_list_or_None).

        column_list is a list of visible column names when the role has only
        partial column access (SELECT on a subset of columns); None otherwise.
        """
        entity_slug = self._entity_slug(class_obj)
        rules = self._rules_for(role, class_obj)

        # Map resource id suffix → SQL privilege
        resource_to_priv = {
            f"{entity_slug}_list_view":    "SELECT",
            f"{entity_slug}_create_action": "INSERT",
            f"{entity_slug}_edit_action":   "UPDATE",
            f"{entity_slug}_delete_action": "DELETE",
        }

        allow_privs: List[str] = []
        deny_privs:  List[str] = []

        for r in rules:
            resource = r.resource
            if isinstance(resource, (list, tuple)):
                continue  # field-visibility rule — handled separately
            if not hasattr(resource, "id"):
                continue
            priv = resource_to_priv.get(str(resource.id))
            if priv is None:
                continue
            if r.effect == EffectType.ALLOW:
                if priv not in allow_privs:
                    allow_privs.append(priv)
            else:
                if priv not in deny_privs:
                    deny_privs.append(priv)

        # If SELECT is granted, check whether field-visibility restricts columns
        if "SELECT" in allow_privs:
            all_cols = ["id"] + [a.name for a in class_obj.attributes] + self._fk_columns_for_class(class_obj)
            visible = self._visible_columns_for_role(role, class_obj)
            if visible and set(visible) != set(all_cols):
                # Replace table-level SELECT with column-level SELECT
                allow_privs = [p for p in allow_privs if p != "SELECT"]
                return allow_privs, deny_privs, visible

        return allow_privs, deny_privs, None

    def _apply_views_to_sqlite(self, db_path: str, sql_text: str):
        """Apply the view-creation SQL directly to an existing SQLite .db file."""
        try:
            conn = sqlite3.connect(db_path)
            conn.executescript(sql_text)
            conn.commit()
            conn.close()
            print(f"[SQLAccessControlGenerator] Views applied to: {db_path}")
        except Exception as exc:
            print(f"[SQLAccessControlGenerator] WARNING: could not apply views to {db_path}: {exc}")

    def _write_sqlite_apply_script(self, output_dir: str, db_name: str):
        """Write apply_access_control.py next to the generated files.

        Run this script once after first starting the app (which creates the DB
        via SQLAlchemy's Base.metadata.create_all) to add the role-specific views.

        The script probes common DB locations relative to its own directory.
        We write the script to backend/ when that subdirectory already exists
        (web-app generation); otherwise we write it directly into output_dir
        (standalone SQLAlchemy generation).
        """
        backend_dir = os.path.join(output_dir, "backend")
        script_dir = backend_dir if os.path.isdir(backend_dir) else output_dir
        script_path = os.path.join(script_dir, "apply_access_control.py")
        lines = [
            '"""',
            "Apply SQLite access-control views.",
            "Run once after the app has started at least once (so the DB tables exist):",
            "    python apply_access_control.py",
            '"""',
            "import os, sqlite3",
            "",
            "HERE     = os.path.dirname(os.path.abspath(__file__))",
            f'DB_NAME  = "{db_name}"',
            "# FastAPI/SQLAlchemy default: backend/data/<db>; fallback: backend/<db>",
            "DB_PATH  = os.path.join(HERE, 'data', DB_NAME)",
            "if not os.path.exists(DB_PATH):",
            "    DB_PATH = os.path.join(HERE, DB_NAME)",
            "if not os.path.exists(DB_PATH):",
            "    raise FileNotFoundError(",
            "        f'Database not found at {DB_PATH}. '",
            "        'Start the app first so SQLAlchemy creates the tables, then re-run this script.'",
            "    )",
            "",
            "# SQL file is in the same folder as this script (backend/)",
            "SQL_PATH = os.path.join(HERE, 'access_control_sqlite_views.sql')",
            "if not os.path.exists(SQL_PATH):",
            "    SQL_PATH = os.path.join(HERE, '..', 'access_control_sqlite_views.sql')",
            "with open(SQL_PATH) as f:",
            "    sql = f.read()",
            "conn = sqlite3.connect(DB_PATH)",
            "conn.executescript(sql)",
            "conn.commit()",
            "conn.close()",
            'print("Access-control views created in", DB_PATH)',
        ]
        with open(script_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        print(f"[SQLAccessControlGenerator] Helper script written: {script_path}")
        print(f"[SQLAccessControlGenerator] Run after first app start: python backend/apply_access_control.py")

    def _header(self, dialect_label: str) -> List[str]:
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        return [
            f"-- ============================================================",
            f"-- Database Access Control Script",
            f"-- Generated by BESSER SQLAccessControlGenerator",
            f"-- Policy : {self.policy.name}",
            f"-- Dialect: {dialect_label}",
            f"-- Model  : {self.model.name}",
            f"-- Date   : {ts}",
            f"-- ============================================================",
            "",
        ]

    @staticmethod
    def _write(path: str, lines: List[str]):
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
