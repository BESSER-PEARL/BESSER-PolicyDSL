"""
DB Access Control Patch for generation_router.py
=================================================
This file contains ONLY the changes that need to be applied to:
    besser/utilities/web_modeling_editor/backend/routers/generation_router.py

HOW TO APPLY:
  1. Open generation_router.py
  2. At the top of the file (after the existing imports), add:
         from besser.generators.sql.sql_access_control_generator import SQLAccessControlGenerator
  3. Replace the existing _generate_web_app function (search for
     "async def _generate_web_app") with the version below.

That's the only change needed in the backend.
"""

# ── Step 1: add this import near the top of generation_router.py ──────────────
# from besser.generators.sql.sql_access_control_generator import SQLAccessControlGenerator


# ── Step 2: replace _generate_web_app with this version ───────────────────────

async def _generate_web_app(buml_model, gui_model, generator_class, config: dict, temp_dir: str,
                            agent_models=None, agent_configs=None, policy_model=None,
                            gui_policy_model=None):
    """Generate web application files.

    Supports multi-agent projects: ``agent_models`` is a list and each is emitted
    under ``agents/<slug>/`` in the generated output. When ``policy_model`` is
    provided, the backend enforces it (``backend/policies.json``). When
    ``gui_policy_model`` is provided, the frontend enforces GUI-level access
    control (``frontend/public/gui_policies.json``).

    When ``config["db_access_control"]`` is True and a ``policy_model`` exists,
    also generates a SQL access-control file (GRANT/REVOKE for server databases,
    or VIEWs for SQLite) inside the same output directory so it is included in
    the downloaded ZIP.
    """
    import asyncio  # already imported in the original file — kept here for clarity

    from besser.generators.sql.sql_access_control_generator import SQLAccessControlGenerator

    generator_instance = generator_class(
        buml_model, gui_model, output_dir=temp_dir,
        agent_models=agent_models, agent_configs=agent_configs,
        policy_model=policy_model,
        gui_policy_model=gui_policy_model,
    )
    await asyncio.to_thread(generator_instance.generate)

    # ── DB-level access control (new) ─────────────────────────────────────────
    # Only runs when:
    #   • the user enabled the toggle in the WME Access Control panel
    #   • a policy model was extracted from the class diagram
    if policy_model is not None and isinstance(config, dict) and config.get('db_access_control'):
        db_dialect = str(config.get('db_dialect', 'sqlite')).lower()
        db_ac_gen = SQLAccessControlGenerator(
            model=buml_model,
            policy=policy_model,
            output_dir=temp_dir,
            sql_dialect=db_dialect,
        )
        await asyncio.to_thread(db_ac_gen.generate)

    # The ZIP harvester in _create_zip_response walks the whole temp_dir, so
    # access_control_<dialect>.sql (or access_control_sqlite_views.sql) is
    # automatically included in the download without any further changes.
    from besser.utilities.web_modeling_editor.backend.routers.generation_router import _create_zip_response
    return _create_zip_response(temp_dir, "web_app")
