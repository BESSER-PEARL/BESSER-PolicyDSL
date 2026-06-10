import React, { useEffect, useMemo } from "react";
import { TableBlock } from "../components/runtime/TableBlock";
import { NavLink } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";
import { usePolicy } from "../contexts/PolicyContext";

const BookManagementScreen: React.FC = () => {
  const { userRole } = useAuth();
  const { canPerformAction, policies, loading, error, getViewableAttributes } = usePolicy();

  const canEdit_book_table = useMemo(() => canPerformAction("book_edit_action", "EDIT", userRole), [canPerformAction, userRole]);
  const canDelete_book_table = useMemo(() => canPerformAction("book_delete_action", "DELETE", userRole), [canPerformAction, userRole]);
  const canCreate_book_table = useMemo(() => canPerformAction("book_create_action", "CREATE", userRole), [canPerformAction, userRole]);
  const allColumns_book_table = useMemo(() => [{"label": "Title", "column_type": "field", "field": "title", "type": "str", "required": true}, {"label": "Pages", "column_type": "field", "field": "pages", "type": "int", "required": true}, {"label": "Release", "column_type": "field", "field": "release", "type": "date", "required": true}, {"label": "Library", "column_type": "lookup", "path": "locatedIn", "entity": "Library", "field": "name", "type": "str", "required": true}, {"label": "Authors", "column_type": "lookup", "path": "writtenBy", "entity": "Author", "field": "name", "type": "list", "required": true}], []);
  const allFormColumns_book_table = useMemo(() => [{"column_type": "field", "field": "title", "label": "title", "type": "str", "required": true, "defaultValue": null}, {"column_type": "field", "field": "pages", "label": "pages", "type": "int", "required": true, "defaultValue": null}, {"column_type": "field", "field": "release", "label": "release", "type": "date", "required": true, "defaultValue": null}, {"column_type": "lookup", "path": "locatedIn", "field": "locatedIn", "lookup_field": "name", "entity": "Library", "type": "str", "required": true}, {"column_type": "lookup", "path": "writtenBy", "field": "writtenBy", "lookup_field": "name", "entity": "Author", "type": "list", "required": true}], []);
  const viewableAttributes_book_table = useMemo(() => getViewableAttributes(userRole), [getViewableAttributes, userRole]);
  const filteredColumns_book_table = useMemo(() => {
    if (viewableAttributes_book_table.length === 0) return allColumns_book_table;
    return allColumns_book_table.filter((col: any) => col?.column_type === "lookup" ? viewableAttributes_book_table.includes(col.path) : viewableAttributes_book_table.includes(col.field));
  }, [allColumns_book_table, viewableAttributes_book_table]);
  const filteredFormColumns_book_table = useMemo(() => {
    if (viewableAttributes_book_table.length === 0) return allFormColumns_book_table;
    return allFormColumns_book_table.filter((col: any) => col?.required ? true : col?.column_type === "lookup" ? viewableAttributes_book_table.includes(col.path) : viewableAttributes_book_table.includes(col.field));
  }, [allFormColumns_book_table, viewableAttributes_book_table]);
  const tableOptions_book_table = useMemo(() => ({
    ...{"showHeader": true, "stripedRows": false, "showPagination": true, "rowsPerPage": 5, "actionButtons": true},
    actionButtons: true,
    canEdit: canEdit_book_table,
    canDelete: canDelete_book_table,
    canCreate: canCreate_book_table,
    columns: filteredColumns_book_table,
    formColumns: filteredFormColumns_book_table,
  }), [canEdit_book_table, canDelete_book_table, canCreate_book_table, filteredColumns_book_table, filteredFormColumns_book_table]);

  useEffect(() => {
    if (error) {
      console.error("[BookManagementScreen] Policies:", policies);
      console.error("[BookManagementScreen] Loading:", loading);
      console.error("[BookManagementScreen] Error:", error);
    }
  }, [policies, loading, error]);

  return (
    <>
      <div style={{ display: "flex", gap: "10px", flexWrap: "wrap", alignItems: "center", padding: "0 0 18px 0", margin: "0 auto 8px auto", maxWidth: "960px" }}>
        <NavLink to="/Author" style={({ isActive }) => ({ padding: "8px 14px", borderRadius: "999px", textDecoration: "none", fontWeight: 600, color: isActive ? "#ffffff" : "#1f2937", background: isActive ? "#111827" : "#f3f4f6", border: isActive ? "1px solid #111827" : "1px solid #d1d5db" })}>Author management screen</NavLink>
        <NavLink to="/Book" end style={({ isActive }) => ({ padding: "8px 14px", borderRadius: "999px", textDecoration: "none", fontWeight: 600, color: isActive ? "#ffffff" : "#1f2937", background: isActive ? "#111827" : "#f3f4f6", border: isActive ? "1px solid #111827" : "1px solid #d1d5db" })}>Book management screen</NavLink>
        <NavLink to="/Library" style={({ isActive }) => ({ padding: "8px 14px", borderRadius: "999px", textDecoration: "none", fontWeight: 600, color: isActive ? "#ffffff" : "#1f2937", background: isActive ? "#111827" : "#f3f4f6", border: isActive ? "1px solid #111827" : "1px solid #d1d5db" })}>Library management screen</NavLink>
      </div>
    <div id="Book">
    <TableBlock id="book_table" title="Book List" dataBinding={{"entity": "Book", "endpoint": "/book/"}} options={tableOptions_book_table} />
    <p id="book_text">{"Books"}</p>    </div>
    </>
  );
};

export default BookManagementScreen;
