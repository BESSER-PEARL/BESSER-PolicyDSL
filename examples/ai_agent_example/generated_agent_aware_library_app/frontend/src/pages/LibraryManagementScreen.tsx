import React, { useEffect, useMemo } from "react";
import { TableBlock } from "../components/runtime/TableBlock";
import { AgentComponent } from "../components/AgentComponent";
import { NavLink } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";
import { usePolicy } from "../contexts/PolicyContext";

const LibraryManagementScreen: React.FC = () => {
  const { user, userRole, logout, setUserRole } = useAuth();
  const { canPerformAction, policies, loading, error, getViewableAttributes } = usePolicy();

  const canEdit_library_table = useMemo(() => canPerformAction("library_edit_action", "EDIT", userRole), [canPerformAction, userRole]);
  const canDelete_library_table = useMemo(() => canPerformAction("library_delete_action", "DELETE", userRole), [canPerformAction, userRole]);
  const canCreate_library_table = useMemo(() => canPerformAction("library_create_action", "CREATE", userRole), [canPerformAction, userRole]);
  const allColumns_library_table = useMemo(() => [{"label": "Name", "column_type": "field", "field": "name", "type": "str", "required": true}, {"label": "Address", "column_type": "field", "field": "address", "type": "str", "required": true}, {"label": "Books", "column_type": "lookup", "path": "has", "entity": "Book", "field": "title", "type": "list", "required": false}], []);
  const allFormColumns_library_table = useMemo(() => [{"column_type": "field", "field": "name", "label": "name", "type": "str", "required": true, "defaultValue": null}, {"column_type": "field", "field": "address", "label": "address", "type": "str", "required": true, "defaultValue": null}, {"column_type": "lookup", "path": "has", "field": "has", "lookup_field": "title", "entity": "Book", "type": "list", "required": false}], []);
  const viewableAttributes_library_table = useMemo(() => getViewableAttributes(userRole), [getViewableAttributes, userRole]);
  const filteredColumns_library_table = useMemo(() => {
    if (viewableAttributes_library_table.length === 0) return allColumns_library_table;
    return allColumns_library_table.filter((col: any) => col?.column_type === "lookup" ? viewableAttributes_library_table.includes(col.path) : viewableAttributes_library_table.includes(col.field));
  }, [allColumns_library_table, viewableAttributes_library_table]);
  const filteredFormColumns_library_table = useMemo(() => {
    if (viewableAttributes_library_table.length === 0) return allFormColumns_library_table;
    return allFormColumns_library_table.filter((col: any) => col?.required ? true : col?.column_type === "lookup" ? viewableAttributes_library_table.includes(col.path) : viewableAttributes_library_table.includes(col.field));
  }, [allFormColumns_library_table, viewableAttributes_library_table]);
  const tableOptions_library_table = useMemo(() => ({
    ...{"showHeader": true, "stripedRows": false, "showPagination": true, "rowsPerPage": 5, "actionButtons": true},
    actionButtons: true,
    canEdit: canEdit_library_table,
    canDelete: canDelete_library_table,
    canCreate: canCreate_library_table,
    columns: filteredColumns_library_table,
    formColumns: filteredFormColumns_library_table,
  }), [canEdit_library_table, canDelete_library_table, canCreate_library_table, filteredColumns_library_table, filteredFormColumns_library_table]);

  useEffect(() => {
    if (error) {
      console.error("[LibraryManagementScreen] Policies:", policies);
      console.error("[LibraryManagementScreen] Loading:", loading);
      console.error("[LibraryManagementScreen] Error:", error);
    }
  }, [policies, loading, error]);

  return (
    <>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "8px", padding: "12px 0", margin: "0 auto 16px auto", maxWidth: "960px" }}>
        <div>Role: <strong>{userRole}</strong></div>
        <div style={{ display: "flex", gap: "8px", alignItems: "center", flexWrap: "wrap" }}>
          <select value={userRole} onChange={(e) => setUserRole(e.target.value)} style={{ padding: "6px 10px", borderRadius: "8px" }} >
          <option value="Faculty">Faculty</option>
          <option value="Student">Student</option>
          </select>
          <button onClick={logout} style={{ padding: "6px 10px", borderRadius: "8px" }}>Sign out</button>
        </div>
      </div>
      <div style={{ display: "flex", gap: "10px", flexWrap: "wrap", alignItems: "center", padding: "0 0 18px 0", margin: "0 auto 8px auto", maxWidth: "960px" }}>
        <NavLink to="/Author" style={({ isActive }) => ({ padding: "8px 14px", borderRadius: "999px", textDecoration: "none", fontWeight: 600, color: isActive ? "#ffffff" : "#1f2937", background: isActive ? "#111827" : "#f3f4f6", border: isActive ? "1px solid #111827" : "1px solid #d1d5db" })}>Author management screen</NavLink>
        <NavLink to="/Book" style={({ isActive }) => ({ padding: "8px 14px", borderRadius: "999px", textDecoration: "none", fontWeight: 600, color: isActive ? "#ffffff" : "#1f2937", background: isActive ? "#111827" : "#f3f4f6", border: isActive ? "1px solid #111827" : "1px solid #d1d5db" })}>Book management screen</NavLink>
        <NavLink to="/Library" end style={({ isActive }) => ({ padding: "8px 14px", borderRadius: "999px", textDecoration: "none", fontWeight: 600, color: isActive ? "#ffffff" : "#1f2937", background: isActive ? "#111827" : "#f3f4f6", border: isActive ? "1px solid #111827" : "1px solid #d1d5db" })}>Library management screen</NavLink>
      </div>
    <div id="Library" style={{"padding": "24px", "maxWidth": "960px", "margin": "0 auto"}}>
    <AgentComponent id="library_agent_panel" agent-name="LibraryAgent" agent-title="Library Agent" />
    <TableBlock id="library_table" title="Library List" dataBinding={{"entity": "Library", "endpoint": "/library/"}} options={tableOptions_library_table} />
    <p id="library_text">{"Libraries"}</p>    </div>
    </>
  );
};

export default LibraryManagementScreen;
