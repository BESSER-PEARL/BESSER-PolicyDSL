import React, { useEffect, useMemo } from "react";
import { TableBlock } from "../components/runtime/TableBlock";
import { NavLink } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";
import { usePolicy } from "../contexts/PolicyContext";

const AuthorManagementScreen: React.FC = () => {
  const { userRole } = useAuth();
  const { canPerformAction, policies, loading, error, getViewableAttributes } = usePolicy();

  const canEdit_author_table = useMemo(() => canPerformAction("author_edit_action", "EDIT", userRole), [canPerformAction, userRole]);
  const canDelete_author_table = useMemo(() => canPerformAction("author_delete_action", "DELETE", userRole), [canPerformAction, userRole]);
  const canCreate_author_table = useMemo(() => canPerformAction("author_create_action", "CREATE", userRole), [canPerformAction, userRole]);
  const allColumns_author_table = useMemo(() => [{"label": "Name", "column_type": "field", "field": "name", "type": "str", "required": true}, {"label": "Email", "column_type": "field", "field": "email", "type": "str", "required": true}, {"label": "Books", "column_type": "lookup", "path": "publishes", "entity": "Book", "field": "title", "type": "list", "required": false}], []);
  const allFormColumns_author_table = useMemo(() => [{"column_type": "field", "field": "name", "label": "name", "type": "str", "required": true, "defaultValue": null}, {"column_type": "field", "field": "email", "label": "email", "type": "str", "required": true, "defaultValue": null}, {"column_type": "lookup", "path": "publishes", "field": "publishes", "lookup_field": "title", "entity": "Book", "type": "list", "required": false}], []);
  const viewableAttributes_author_table = useMemo(() => getViewableAttributes(userRole), [getViewableAttributes, userRole]);
  const filteredColumns_author_table = useMemo(() => {
    if (viewableAttributes_author_table.length === 0) return allColumns_author_table;
    return allColumns_author_table.filter((col: any) => col?.column_type === "lookup" ? viewableAttributes_author_table.includes(col.path) : viewableAttributes_author_table.includes(col.field));
  }, [allColumns_author_table, viewableAttributes_author_table]);
  const filteredFormColumns_author_table = useMemo(() => {
    if (viewableAttributes_author_table.length === 0) return allFormColumns_author_table;
    return allFormColumns_author_table.filter((col: any) => col?.required ? true : col?.column_type === "lookup" ? viewableAttributes_author_table.includes(col.path) : viewableAttributes_author_table.includes(col.field));
  }, [allFormColumns_author_table, viewableAttributes_author_table]);
  const tableOptions_author_table = useMemo(() => ({
    ...{"showHeader": true, "stripedRows": false, "showPagination": true, "rowsPerPage": 5, "actionButtons": true},
    actionButtons: true,
    canEdit: canEdit_author_table,
    canDelete: canDelete_author_table,
    canCreate: canCreate_author_table,
    columns: filteredColumns_author_table,
    formColumns: filteredFormColumns_author_table,
  }), [canEdit_author_table, canDelete_author_table, canCreate_author_table, filteredColumns_author_table, filteredFormColumns_author_table]);

  useEffect(() => {
    if (error) {
      console.error("[AuthorManagementScreen] Policies:", policies);
      console.error("[AuthorManagementScreen] Loading:", loading);
      console.error("[AuthorManagementScreen] Error:", error);
    }
  }, [policies, loading, error]);

  return (
    <>
      <div style={{ display: "flex", gap: "10px", flexWrap: "wrap", alignItems: "center", padding: "0 0 18px 0", margin: "0 auto 8px auto", maxWidth: "960px" }}>
        <NavLink to="/Author" end style={({ isActive }) => ({ padding: "8px 14px", borderRadius: "999px", textDecoration: "none", fontWeight: 600, color: isActive ? "#ffffff" : "#1f2937", background: isActive ? "#111827" : "#f3f4f6", border: isActive ? "1px solid #111827" : "1px solid #d1d5db" })}>Author management screen</NavLink>
        <NavLink to="/Book" style={({ isActive }) => ({ padding: "8px 14px", borderRadius: "999px", textDecoration: "none", fontWeight: 600, color: isActive ? "#ffffff" : "#1f2937", background: isActive ? "#111827" : "#f3f4f6", border: isActive ? "1px solid #111827" : "1px solid #d1d5db" })}>Book management screen</NavLink>
        <NavLink to="/Library" style={({ isActive }) => ({ padding: "8px 14px", borderRadius: "999px", textDecoration: "none", fontWeight: 600, color: isActive ? "#ffffff" : "#1f2937", background: isActive ? "#111827" : "#f3f4f6", border: isActive ? "1px solid #111827" : "1px solid #d1d5db" })}>Library management screen</NavLink>
      </div>
    <div id="Author">
    <TableBlock id="author_table" title="Author List" dataBinding={{"entity": "Author", "endpoint": "/author/"}} options={tableOptions_author_table} />
    <p id="author_text">{"Authors"}</p>    </div>
    </>
  );
};

export default AuthorManagementScreen;
