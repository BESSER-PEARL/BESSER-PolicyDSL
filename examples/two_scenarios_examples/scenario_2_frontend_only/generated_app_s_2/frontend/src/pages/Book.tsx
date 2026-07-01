import React, { useEffect, useMemo } from "react";
import { TableBlock } from "../components/runtime/TableBlock";
import { NavLink } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";
import { useGUIPolicy } from "../contexts/GUIPolicyContext";

const maskValue = (value: any): string => {
  if (value === null || value === undefined) return "";
  const str = String(value);
  if (str.length <= 2) return "*".repeat(str.length);
  return str[0] + "*".repeat(str.length - 2) + str[str.length - 1];
};

const Book: React.FC = () => {
  const { userRole } = useAuth();

  const { shouldHide, isEnabled, shouldMask } = useGUIPolicy();

  const guiAllColumns_table_book_1 = useMemo(() => [{"label": "Title", "column_type": "field", "field": "title", "type": "str", "required": false}, {"label": "Pages", "column_type": "field", "field": "pages", "type": "str", "required": false}, {"label": "Release", "column_type": "field", "field": "release", "type": "str", "required": false}, {"label": "Library", "column_type": "lookup", "path": "locatedIn", "entity": "", "field": "name", "type": "str", "required": false}, {"label": "Authors", "column_type": "lookup", "path": "writedBy", "entity": "", "field": "name", "type": "str", "required": false}], []);
  const guiAllFormColumns_table_book_1 = useMemo(() => [{"column_type": "field", "field": "title", "label": "title", "type": "str", "required": true, "defaultValue": null}, {"column_type": "field", "field": "pages", "label": "pages", "type": "int", "required": true, "defaultValue": null}, {"column_type": "field", "field": "release", "label": "release", "type": "date", "required": true, "defaultValue": null}, {"column_type": "lookup", "path": "locatedIn", "field": "locatedIn", "lookup_field": "address", "entity": "Library", "type": "str", "required": true}, {"column_type": "lookup", "path": "writedBy", "field": "writedBy", "lookup_field": "name", "entity": "Author", "type": "list", "required": true}], []);
  const guiFilteredColumns_table_book_1 = useMemo(() => {
    return guiAllColumns_table_book_1.filter((col: any) => {
      const fieldName = col.field || col.path;
      if (fieldName === "pages" && shouldHide("Book_pages", userRole)) return false;
      if (fieldName === "release" && shouldHide("Book_release", userRole)) return false;
      if (fieldName === "title" && shouldHide("Book_title", userRole)) return false;
      return true;
    }).map((col: any) => {
      if ((col.field || col.path) === "pages" && shouldMask("Book_pages", userRole)) {
        return { ...col, mask: true };
      }
      if ((col.field || col.path) === "release" && shouldMask("Book_release", userRole)) {
        return { ...col, mask: true };
      }
      if ((col.field || col.path) === "title" && shouldMask("Book_title", userRole)) {
        return { ...col, mask: true };
      }
      return col;
    });
  }, [guiAllColumns_table_book_1, shouldHide, shouldMask, userRole]);
  const guiFilteredFormColumns_table_book_1 = useMemo(() => {
    return guiAllFormColumns_table_book_1.filter((col: any) => {
      const fieldName = col.field || col.path;
      if (fieldName === "pages" && shouldHide("Book_pages", userRole)) return false;
      if (fieldName === "release" && shouldHide("Book_release", userRole)) return false;
      if (fieldName === "title" && shouldHide("Book_title", userRole)) return false;
      return true;
    });
  }, [guiAllFormColumns_table_book_1, shouldHide, userRole]);
  const guiCanCreate_table_book_1 = useMemo(() => isEnabled("bookAddingButton", userRole), [isEnabled, userRole]);
  const guiCanEdit_table_book_1 = useMemo(() => isEnabled("bookEditButton", userRole), [isEnabled, userRole]);
  const guiCanDelete_table_book_1 = useMemo(() => isEnabled("bookdeleteButton", userRole), [isEnabled, userRole]);
  const guiTableOptions_table_book_1 = useMemo(() => ({
    ...{"showHeader": true, "stripedRows": false, "showPagination": true, "rowsPerPage": 5, "actionButtons": true},
    actionButtons: true,
    canCreate: guiCanCreate_table_book_1,
    canEdit: guiCanEdit_table_book_1,
    canDelete: guiCanDelete_table_book_1,
    columns: guiFilteredColumns_table_book_1,
    formColumns: guiFilteredFormColumns_table_book_1,
  }), [guiCanCreate_table_book_1, guiCanEdit_table_book_1, guiCanDelete_table_book_1, guiFilteredColumns_table_book_1, guiFilteredFormColumns_table_book_1]);

  const screenHidden = useMemo(() => shouldHide("Book", userRole), [shouldHide, userRole]);
  if (screenHidden) {
    return (
      <div style={{ padding: "40px", textAlign: "center" }}>
        <h1>Access Denied</h1>
        <p>You do not have permission to view this page with the role <strong>{userRole}</strong>.</p>
      </div>
    );
  }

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
        <TableBlock id="table-book-1" styles={{"width": "100%", "height": "auto", "padding": "0", "margin": "16px 0 0 0", "position": "static", "textAlign": "left", "zIndex": 0, "--chart-color-palette": "default"}} title="Book List" dataBinding={{"entity": "Book", "endpoint": "/book/"}} options={guiTableOptions_table_book_1} />
      </main>
    </div>    </div>
    </>
  );
};

export default Book;
