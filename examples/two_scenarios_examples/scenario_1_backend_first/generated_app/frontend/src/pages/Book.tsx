import React, { useEffect, useMemo } from "react";
import { TableBlock } from "../components/runtime/TableBlock";
import { NavLink } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";
import { usePolicy } from "../contexts/PolicyContext";

const Book: React.FC = () => {
  const { userRole } = useAuth();
  const { canPerformAction, policies, loading, error, getViewableAttributes } = usePolicy();

  const canEdit_table_book_1 = useMemo(() => canPerformAction("book_edit_action", "EDIT", userRole), [canPerformAction, userRole]);
  const canDelete_table_book_1 = useMemo(() => canPerformAction("book_delete_action", "DELETE", userRole), [canPerformAction, userRole]);
  const canCreate_table_book_1 = useMemo(() => canPerformAction("book_create_action", "CREATE", userRole), [canPerformAction, userRole]);
  const allColumns_table_book_1 = useMemo(() => [{"label": "Title", "column_type": "field", "field": "title", "type": "str", "required": false}, {"label": "Pages", "column_type": "field", "field": "pages", "type": "str", "required": false}, {"label": "Release", "column_type": "field", "field": "release", "type": "str", "required": false}, {"label": "Library", "column_type": "lookup", "path": "locatedIn", "entity": "", "field": "name", "type": "str", "required": false}, {"label": "Authors", "column_type": "lookup", "path": "writedBy", "entity": "", "field": "name", "type": "str", "required": false}], []);
  const allFormColumns_table_book_1 = useMemo(() => [{"column_type": "field", "field": "title", "label": "title", "type": "str", "required": true, "defaultValue": null}, {"column_type": "field", "field": "pages", "label": "pages", "type": "int", "required": true, "defaultValue": null}, {"column_type": "field", "field": "release", "label": "release", "type": "date", "required": true, "defaultValue": null}, {"column_type": "lookup", "path": "locatedIn", "field": "locatedIn", "lookup_field": "address", "entity": "Library", "type": "str", "required": true}, {"column_type": "lookup", "path": "writedBy", "field": "writedBy", "lookup_field": "name", "entity": "Author", "type": "list", "required": true}], []);
  const viewableAttributes_table_book_1 = useMemo(() => getViewableAttributes(userRole), [getViewableAttributes, userRole]);
  const filteredColumns_table_book_1 = useMemo(() => {
    if (viewableAttributes_table_book_1.length === 0) return allColumns_table_book_1;
    return allColumns_table_book_1.filter((col: any) => col?.column_type === "lookup" ? viewableAttributes_table_book_1.includes(col.path) : viewableAttributes_table_book_1.includes(col.field));
  }, [allColumns_table_book_1, viewableAttributes_table_book_1]);
  const filteredFormColumns_table_book_1 = useMemo(() => {
    if (viewableAttributes_table_book_1.length === 0) return allFormColumns_table_book_1;
    return allFormColumns_table_book_1.filter((col: any) => col?.required ? true : col?.column_type === "lookup" ? viewableAttributes_table_book_1.includes(col.path) : viewableAttributes_table_book_1.includes(col.field));
  }, [allFormColumns_table_book_1, viewableAttributes_table_book_1]);
  const tableOptions_table_book_1 = useMemo(() => ({
    ...{"showHeader": true, "stripedRows": false, "showPagination": true, "rowsPerPage": 5, "actionButtons": false},
    actionButtons: true,
    canEdit: canEdit_table_book_1,
    canDelete: canDelete_table_book_1,
    canCreate: canCreate_table_book_1,
    columns: filteredColumns_table_book_1,
    formColumns: filteredFormColumns_table_book_1,
  }), [canEdit_table_book_1, canDelete_table_book_1, canCreate_table_book_1, filteredColumns_table_book_1, filteredFormColumns_table_book_1]);

  useEffect(() => {
    if (error) {
      console.error("[Book] Policies:", policies);
      console.error("[Book] Loading:", loading);
      console.error("[Book] Error:", error);
    }
  }, [policies, loading, error]);

  return (
    <>
      <div style={{ display: "flex", gap: "10px", flexWrap: "wrap", alignItems: "center", padding: "0 0 18px 0", margin: "0 auto 8px auto", maxWidth: "960px" }}>
        <NavLink to="/home" style={({ isActive }) => ({ padding: "8px 14px", borderRadius: "999px", textDecoration: "none", fontWeight: 600, color: isActive ? "#ffffff" : "#1f2937", background: isActive ? "#111827" : "#f3f4f6", border: isActive ? "1px solid #111827" : "1px solid #d1d5db" })}>Home</NavLink>
        <NavLink to="/library" style={({ isActive }) => ({ padding: "8px 14px", borderRadius: "999px", textDecoration: "none", fontWeight: 600, color: isActive ? "#ffffff" : "#1f2937", background: isActive ? "#111827" : "#f3f4f6", border: isActive ? "1px solid #111827" : "1px solid #d1d5db" })}>Library</NavLink>
        <NavLink to="/book" end style={({ isActive }) => ({ padding: "8px 14px", borderRadius: "999px", textDecoration: "none", fontWeight: 600, color: isActive ? "#ffffff" : "#1f2937", background: isActive ? "#111827" : "#f3f4f6", border: isActive ? "1px solid #111827" : "1px solid #d1d5db" })}>Book</NavLink>
        <NavLink to="/author" style={({ isActive }) => ({ padding: "8px 14px", borderRadius: "999px", textDecoration: "none", fontWeight: 600, color: isActive ? "#ffffff" : "#1f2937", background: isActive ? "#111827" : "#f3f4f6", border: isActive ? "1px solid #111827" : "1px solid #d1d5db" })}>Author</NavLink>
      </div>
    <div id="page-book-1">
    <div id="ikd78" style={{"width": "auto", "height": "100vh", "padding": "0", "margin": "0", "position": "static", "textAlign": "left", "zIndex": 0, "--chart-color-palette": "default"}}>
      <main id="iofwf" style={{"width": "auto", "height": "auto", "padding": "40px", "margin": "0", "position": "static", "textAlign": "left", "zIndex": 0, "background": "#f5f5f5", "--chart-color-palette": "default"}}>
        <h1 id="ilmo7" style={{"width": "auto", "height": "auto", "padding": "0", "margin": "0 0 4px 0", "fontSize": "32px", "position": "static", "textAlign": "left", "zIndex": 0, "color": "#333", "--chart-color-palette": "default"}}>{"Book"}</h1>
        <p id="i8m1h" style={{"width": "auto", "height": "auto", "padding": "0", "margin": "0 0 24px 0", "position": "static", "textAlign": "left", "zIndex": 0, "color": "#666", "--chart-color-palette": "default"}}>{"Manage Book data"}</p>
        <TableBlock id="table-book-1" styles={{"width": "100%", "height": "auto", "padding": "0", "margin": "16px 0 0 0", "position": "static", "textAlign": "left", "zIndex": 0, "--chart-color-palette": "default"}} title="Book List" dataBinding={{"entity": "Book", "endpoint": "/book/"}} options={tableOptions_table_book_1} />
      </main>
    </div>    </div>
    </>
  );
};

export default Book;
