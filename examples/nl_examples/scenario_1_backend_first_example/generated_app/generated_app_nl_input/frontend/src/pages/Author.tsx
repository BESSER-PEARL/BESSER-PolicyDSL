import React, { useEffect, useMemo } from "react";
import { TableBlock } from "../components/runtime/TableBlock";
import { NavLink } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";
import { usePolicy } from "../contexts/PolicyContext";

const Author: React.FC = () => {
  const { userRole } = useAuth();
  const { canPerformAction, policies, loading, error, getViewableAttributes } = usePolicy();

  const canEdit_table_author_2 = useMemo(() => canPerformAction("author_edit_action", "EDIT", userRole), [canPerformAction, userRole]);
  const canDelete_table_author_2 = useMemo(() => canPerformAction("author_delete_action", "DELETE", userRole), [canPerformAction, userRole]);
  const canCreate_table_author_2 = useMemo(() => canPerformAction("author_create_action", "CREATE", userRole), [canPerformAction, userRole]);
  const allColumns_table_author_2 = useMemo(() => [{"label": "Name", "column_type": "field", "field": "name", "type": "str", "required": false}, {"label": "Email", "column_type": "field", "field": "email", "type": "str", "required": false}, {"label": "Books", "column_type": "lookup", "path": "publishes", "entity": "", "field": "title", "type": "str", "required": false}], []);
  const allFormColumns_table_author_2 = useMemo(() => [{"column_type": "field", "field": "name", "label": "name", "type": "str", "required": true, "defaultValue": null}, {"column_type": "field", "field": "email", "label": "email", "type": "str", "required": true, "defaultValue": null}, {"column_type": "lookup", "path": "publishes", "field": "publishes", "lookup_field": "title", "entity": "Book", "type": "list", "required": false}], []);
  const viewableAttributes_table_author_2 = useMemo(() => getViewableAttributes(userRole), [getViewableAttributes, userRole]);
  const filteredColumns_table_author_2 = useMemo(() => {
    if (viewableAttributes_table_author_2.length === 0) return allColumns_table_author_2;
    return allColumns_table_author_2.filter((col: any) => col?.column_type === "lookup" ? viewableAttributes_table_author_2.includes(col.path) : viewableAttributes_table_author_2.includes(col.field));
  }, [allColumns_table_author_2, viewableAttributes_table_author_2]);
  const filteredFormColumns_table_author_2 = useMemo(() => {
    if (viewableAttributes_table_author_2.length === 0) return allFormColumns_table_author_2;
    return allFormColumns_table_author_2.filter((col: any) => col?.required ? true : col?.column_type === "lookup" ? viewableAttributes_table_author_2.includes(col.path) : viewableAttributes_table_author_2.includes(col.field));
  }, [allFormColumns_table_author_2, viewableAttributes_table_author_2]);
  const tableOptions_table_author_2 = useMemo(() => ({
    ...{"showHeader": true, "stripedRows": false, "showPagination": true, "rowsPerPage": 5, "actionButtons": false},
    actionButtons: true,
    canEdit: canEdit_table_author_2,
    canDelete: canDelete_table_author_2,
    canCreate: canCreate_table_author_2,
    columns: filteredColumns_table_author_2,
    formColumns: filteredFormColumns_table_author_2,
  }), [canEdit_table_author_2, canDelete_table_author_2, canCreate_table_author_2, filteredColumns_table_author_2, filteredFormColumns_table_author_2]);

  useEffect(() => {
    if (error) {
      console.error("[Author] Policies:", policies);
      console.error("[Author] Loading:", loading);
      console.error("[Author] Error:", error);
    }
  }, [policies, loading, error]);

  return (
    <>
      <div style={{ display: "flex", gap: "10px", flexWrap: "wrap", alignItems: "center", padding: "0 0 18px 0", margin: "0 auto 8px auto", maxWidth: "960px" }}>
        <NavLink to="/home" style={({ isActive }) => ({ padding: "8px 14px", borderRadius: "999px", textDecoration: "none", fontWeight: 600, color: isActive ? "#ffffff" : "#1f2937", background: isActive ? "#111827" : "#f3f4f6", border: isActive ? "1px solid #111827" : "1px solid #d1d5db" })}>Home</NavLink>
        <NavLink to="/library" style={({ isActive }) => ({ padding: "8px 14px", borderRadius: "999px", textDecoration: "none", fontWeight: 600, color: isActive ? "#ffffff" : "#1f2937", background: isActive ? "#111827" : "#f3f4f6", border: isActive ? "1px solid #111827" : "1px solid #d1d5db" })}>Library</NavLink>
        <NavLink to="/book" style={({ isActive }) => ({ padding: "8px 14px", borderRadius: "999px", textDecoration: "none", fontWeight: 600, color: isActive ? "#ffffff" : "#1f2937", background: isActive ? "#111827" : "#f3f4f6", border: isActive ? "1px solid #111827" : "1px solid #d1d5db" })}>Book</NavLink>
        <NavLink to="/author" end style={({ isActive }) => ({ padding: "8px 14px", borderRadius: "999px", textDecoration: "none", fontWeight: 600, color: isActive ? "#ffffff" : "#1f2937", background: isActive ? "#111827" : "#f3f4f6", border: isActive ? "1px solid #111827" : "1px solid #d1d5db" })}>Author</NavLink>
      </div>
    <div id="page-author-2">
    <div id="ii3sg" style={{"width": "auto", "height": "100vh", "padding": "0", "margin": "0", "position": "static", "textAlign": "left", "zIndex": 0, "--chart-color-palette": "default"}}>
      <main id="icmpg" style={{"width": "auto", "height": "auto", "padding": "40px", "margin": "0", "position": "static", "textAlign": "left", "zIndex": 0, "background": "#f5f5f5", "--chart-color-palette": "default"}}>
        <h1 id="ixp5e" style={{"width": "auto", "height": "auto", "padding": "0", "margin": "0 0 4px 0", "fontSize": "32px", "position": "static", "textAlign": "left", "zIndex": 0, "color": "#333", "--chart-color-palette": "default"}}>{"Author"}</h1>
        <p id="iq9jd" style={{"width": "auto", "height": "auto", "padding": "0", "margin": "0 0 24px 0", "position": "static", "textAlign": "left", "zIndex": 0, "color": "#666", "--chart-color-palette": "default"}}>{"Manage Author data"}</p>
        <TableBlock id="table-author-2" styles={{"width": "100%", "height": "auto", "padding": "0", "margin": "16px 0 0 0", "position": "static", "textAlign": "left", "zIndex": 0, "--chart-color-palette": "default"}} title="Author List" dataBinding={{"entity": "Author", "endpoint": "/author/"}} options={tableOptions_table_author_2} />
      </main>
    </div>    </div>
    </>
  );
};

export default Author;
