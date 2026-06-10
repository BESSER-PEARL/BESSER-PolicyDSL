import React, { useEffect, useMemo } from "react";
import { TableBlock } from "../components/runtime/TableBlock";
import { NavLink } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";
import { usePolicy } from "../contexts/PolicyContext";

const Library: React.FC = () => {
  const { userRole } = useAuth();
  const { canPerformAction, policies, loading, error, getViewableAttributes } = usePolicy();

  const canEdit_table_library_0 = useMemo(() => canPerformAction("library_edit_action", "EDIT", userRole), [canPerformAction, userRole]);
  const canDelete_table_library_0 = useMemo(() => canPerformAction("library_delete_action", "DELETE", userRole), [canPerformAction, userRole]);
  const canCreate_table_library_0 = useMemo(() => canPerformAction("library_create_action", "CREATE", userRole), [canPerformAction, userRole]);
  const allColumns_table_library_0 = useMemo(() => [{"label": "Name", "column_type": "field", "field": "name", "type": "str", "required": false}, {"label": "Address", "column_type": "field", "field": "address", "type": "str", "required": false}, {"label": "Books", "column_type": "lookup", "path": "has", "entity": "", "field": "title", "type": "str", "required": false}], []);
  const allFormColumns_table_library_0 = useMemo(() => [{"column_type": "field", "field": "name", "label": "name", "type": "str", "required": true, "defaultValue": null}, {"column_type": "field", "field": "address", "label": "address", "type": "str", "required": true, "defaultValue": null}, {"column_type": "lookup", "path": "has", "field": "has", "lookup_field": "title", "entity": "Book", "type": "list", "required": false}], []);
  const viewableAttributes_table_library_0 = useMemo(() => getViewableAttributes(userRole), [getViewableAttributes, userRole]);
  const filteredColumns_table_library_0 = useMemo(() => {
    if (viewableAttributes_table_library_0.length === 0) return allColumns_table_library_0;
    return allColumns_table_library_0.filter((col: any) => col?.column_type === "lookup" ? viewableAttributes_table_library_0.includes(col.path) : viewableAttributes_table_library_0.includes(col.field));
  }, [allColumns_table_library_0, viewableAttributes_table_library_0]);
  const filteredFormColumns_table_library_0 = useMemo(() => {
    if (viewableAttributes_table_library_0.length === 0) return allFormColumns_table_library_0;
    return allFormColumns_table_library_0.filter((col: any) => col?.required ? true : col?.column_type === "lookup" ? viewableAttributes_table_library_0.includes(col.path) : viewableAttributes_table_library_0.includes(col.field));
  }, [allFormColumns_table_library_0, viewableAttributes_table_library_0]);
  const tableOptions_table_library_0 = useMemo(() => ({
    ...{"showHeader": true, "stripedRows": false, "showPagination": true, "rowsPerPage": 5, "actionButtons": false},
    actionButtons: true,
    canEdit: canEdit_table_library_0,
    canDelete: canDelete_table_library_0,
    canCreate: canCreate_table_library_0,
    columns: filteredColumns_table_library_0,
    formColumns: filteredFormColumns_table_library_0,
  }), [canEdit_table_library_0, canDelete_table_library_0, canCreate_table_library_0, filteredColumns_table_library_0, filteredFormColumns_table_library_0]);

  useEffect(() => {
    if (error) {
      console.error("[Library] Policies:", policies);
      console.error("[Library] Loading:", loading);
      console.error("[Library] Error:", error);
    }
  }, [policies, loading, error]);

  return (
    <>
      <div style={{ display: "flex", gap: "10px", flexWrap: "wrap", alignItems: "center", padding: "0 0 18px 0", margin: "0 auto 8px auto", maxWidth: "960px" }}>
        <NavLink to="/home" style={({ isActive }) => ({ padding: "8px 14px", borderRadius: "999px", textDecoration: "none", fontWeight: 600, color: isActive ? "#ffffff" : "#1f2937", background: isActive ? "#111827" : "#f3f4f6", border: isActive ? "1px solid #111827" : "1px solid #d1d5db" })}>Home</NavLink>
        <NavLink to="/library" end style={({ isActive }) => ({ padding: "8px 14px", borderRadius: "999px", textDecoration: "none", fontWeight: 600, color: isActive ? "#ffffff" : "#1f2937", background: isActive ? "#111827" : "#f3f4f6", border: isActive ? "1px solid #111827" : "1px solid #d1d5db" })}>Library</NavLink>
        <NavLink to="/book" style={({ isActive }) => ({ padding: "8px 14px", borderRadius: "999px", textDecoration: "none", fontWeight: 600, color: isActive ? "#ffffff" : "#1f2937", background: isActive ? "#111827" : "#f3f4f6", border: isActive ? "1px solid #111827" : "1px solid #d1d5db" })}>Book</NavLink>
        <NavLink to="/author" style={({ isActive }) => ({ padding: "8px 14px", borderRadius: "999px", textDecoration: "none", fontWeight: 600, color: isActive ? "#ffffff" : "#1f2937", background: isActive ? "#111827" : "#f3f4f6", border: isActive ? "1px solid #111827" : "1px solid #d1d5db" })}>Author</NavLink>
      </div>
    <div id="page-library-0">
    <div id="iq5mj" style={{"width": "auto", "height": "100vh", "padding": "0", "margin": "0", "position": "static", "textAlign": "left", "zIndex": 0, "--chart-color-palette": "default"}}>
      <main id="ivp6j" style={{"width": "auto", "height": "auto", "padding": "40px", "margin": "0", "position": "static", "textAlign": "left", "zIndex": 0, "background": "#f5f5f5", "--chart-color-palette": "default"}}>
        <h1 id="i1hoz" style={{"width": "auto", "height": "auto", "padding": "0", "margin": "0 0 4px 0", "fontSize": "32px", "position": "static", "textAlign": "left", "zIndex": 0, "color": "#333", "--chart-color-palette": "default"}}>{"Library"}</h1>
        <p id="idvjp" style={{"width": "auto", "height": "auto", "padding": "0", "margin": "0 0 24px 0", "position": "static", "textAlign": "left", "zIndex": 0, "color": "#666", "--chart-color-palette": "default"}}>{"Manage Library data"}</p>
        <TableBlock id="table-library-0" styles={{"width": "100%", "height": "auto", "padding": "0", "margin": "16px 0 0 0", "position": "static", "textAlign": "left", "zIndex": 0, "--chart-color-palette": "default"}} title="Library List" dataBinding={{"entity": "Library", "endpoint": "/library/"}} options={tableOptions_table_library_0} />
      </main>
    </div>    </div>
    </>
  );
};

export default Library;
