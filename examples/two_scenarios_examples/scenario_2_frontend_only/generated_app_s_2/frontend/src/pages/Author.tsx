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

const Author: React.FC = () => {
  const { userRole } = useAuth();

  const { shouldHide, isEnabled, shouldMask } = useGUIPolicy();

  const guiAllColumns_table_author_2 = useMemo(() => [{"label": "Name", "column_type": "field", "field": "name", "type": "str", "required": false}, {"label": "Email", "column_type": "field", "field": "email", "type": "str", "required": false}, {"label": "Books", "column_type": "lookup", "path": "publishes", "entity": "", "field": "title", "type": "str", "required": false}], []);
  const guiAllFormColumns_table_author_2 = useMemo(() => [{"column_type": "field", "field": "name", "label": "name", "type": "str", "required": true, "defaultValue": null}, {"column_type": "field", "field": "email", "label": "email", "type": "str", "required": true, "defaultValue": null}, {"column_type": "lookup", "path": "publishes", "field": "publishes", "lookup_field": "title", "entity": "Book", "type": "list", "required": false}], []);
  const guiFilteredColumns_table_author_2 = useMemo(() => {
    return guiAllColumns_table_author_2.filter((col: any) => {
      const fieldName = col.field || col.path;
      if (fieldName === "name" && shouldHide("Author_name", userRole)) return false;
      if (fieldName === "email" && shouldHide("Author_email", userRole)) return false;
      return true;
    }).map((col: any) => {
      if ((col.field || col.path) === "name" && shouldMask("Author_name", userRole)) {
        return { ...col, mask: true };
      }
      if ((col.field || col.path) === "email" && shouldMask("Author_email", userRole)) {
        return { ...col, mask: true };
      }
      return col;
    });
  }, [guiAllColumns_table_author_2, shouldHide, shouldMask, userRole]);
  const guiFilteredFormColumns_table_author_2 = useMemo(() => {
    return guiAllFormColumns_table_author_2.filter((col: any) => {
      const fieldName = col.field || col.path;
      if (fieldName === "name" && shouldHide("Author_name", userRole)) return false;
      if (fieldName === "email" && shouldHide("Author_email", userRole)) return false;
      return true;
    });
  }, [guiAllFormColumns_table_author_2, shouldHide, userRole]);
  const guiCanCreate_table_author_2 = true;
  const guiCanEdit_table_author_2 = true;
  const guiCanDelete_table_author_2 = true;
  const guiTableOptions_table_author_2 = useMemo(() => ({
    ...{"showHeader": true, "stripedRows": false, "showPagination": true, "rowsPerPage": 5, "actionButtons": true},
    actionButtons: true,
    canCreate: guiCanCreate_table_author_2,
    canEdit: guiCanEdit_table_author_2,
    canDelete: guiCanDelete_table_author_2,
    columns: guiFilteredColumns_table_author_2,
    formColumns: guiFilteredFormColumns_table_author_2,
  }), [guiCanCreate_table_author_2, guiCanEdit_table_author_2, guiCanDelete_table_author_2, guiFilteredColumns_table_author_2, guiFilteredFormColumns_table_author_2]);

  const screenHidden = useMemo(() => shouldHide("Author", userRole), [shouldHide, userRole]);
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
        <NavLink to="/book" style={({ isActive }) => ({ padding: "8px 14px", borderRadius: "999px", textDecoration: "none", fontWeight: 600, color: isActive ? "#ffffff" : "#1f2937", background: isActive ? "#111827" : "#f3f4f6", border: isActive ? "1px solid #111827" : "1px solid #d1d5db" })}>Book</NavLink>
        <NavLink to="/author" end style={({ isActive }) => ({ padding: "8px 14px", borderRadius: "999px", textDecoration: "none", fontWeight: 600, color: isActive ? "#ffffff" : "#1f2937", background: isActive ? "#111827" : "#f3f4f6", border: isActive ? "1px solid #111827" : "1px solid #d1d5db" })}>Author</NavLink>
      </div>
    <div id="page-author-2">
    <div id="ii3sg" style={{"width": "auto", "height": "100vh", "padding": "0", "margin": "0", "position": "static", "textAlign": "left", "zIndex": 0, "--chart-color-palette": "default"}}>
      <main id="icmpg" style={{"width": "auto", "height": "auto", "padding": "40px", "margin": "0", "position": "static", "textAlign": "left", "zIndex": 0, "background": "#f5f5f5", "--chart-color-palette": "default"}}>
        <h1 id="ixp5e" style={{"width": "auto", "height": "auto", "padding": "0", "margin": "0 0 4px 0", "fontSize": "32px", "position": "static", "textAlign": "left", "zIndex": 0, "color": "#333", "--chart-color-palette": "default"}}>{"Author"}</h1>
        <p id="iq9jd" style={{"width": "auto", "height": "auto", "padding": "0", "margin": "0 0 24px 0", "position": "static", "textAlign": "left", "zIndex": 0, "color": "#666", "--chart-color-palette": "default"}}>{"Manage Author data"}</p>
        <TableBlock id="table-author-2" styles={{"width": "100%", "height": "auto", "padding": "0", "margin": "16px 0 0 0", "position": "static", "textAlign": "left", "zIndex": 0, "--chart-color-palette": "default"}} title="Author List" dataBinding={{"entity": "Author", "endpoint": "/author/"}} options={guiTableOptions_table_author_2} />
      </main>
    </div>    </div>
    </>
  );
};

export default Author;
