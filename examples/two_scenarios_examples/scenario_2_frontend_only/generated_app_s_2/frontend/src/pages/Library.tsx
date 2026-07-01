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

const Library: React.FC = () => {
  const { userRole } = useAuth();

  const { shouldHide, isEnabled, shouldMask } = useGUIPolicy();

  const guiAllColumns_table_library_0 = useMemo(() => [{"label": "Name", "column_type": "field", "field": "name", "type": "str", "required": false}, {"label": "Address", "column_type": "field", "field": "address", "type": "str", "required": false}, {"label": "Books", "column_type": "lookup", "path": "has", "entity": "", "field": "title", "type": "str", "required": false}], []);
  const guiAllFormColumns_table_library_0 = useMemo(() => [{"column_type": "field", "field": "address", "label": "address", "type": "str", "required": true, "defaultValue": null}, {"column_type": "field", "field": "name", "label": "name", "type": "str", "required": true, "defaultValue": null}, {"column_type": "lookup", "path": "has", "field": "has", "lookup_field": "title", "entity": "Book", "type": "list", "required": false}], []);
  const guiFilteredColumns_table_library_0 = useMemo(() => {
    return guiAllColumns_table_library_0.filter((col: any) => {
      const fieldName = col.field || col.path;
      if (fieldName === "address" && shouldHide("Library_address", userRole)) return false;
      if (fieldName === "name" && shouldHide("Library_name", userRole)) return false;
      return true;
    }).map((col: any) => {
      if ((col.field || col.path) === "address" && shouldMask("Library_address", userRole)) {
        return { ...col, mask: true };
      }
      if ((col.field || col.path) === "name" && shouldMask("Library_name", userRole)) {
        return { ...col, mask: true };
      }
      return col;
    });
  }, [guiAllColumns_table_library_0, shouldHide, shouldMask, userRole]);
  const guiFilteredFormColumns_table_library_0 = useMemo(() => {
    return guiAllFormColumns_table_library_0.filter((col: any) => {
      const fieldName = col.field || col.path;
      if (fieldName === "address" && shouldHide("Library_address", userRole)) return false;
      if (fieldName === "name" && shouldHide("Library_name", userRole)) return false;
      return true;
    });
  }, [guiAllFormColumns_table_library_0, shouldHide, userRole]);
  const guiCanCreate_table_library_0 = true;
  const guiCanEdit_table_library_0 = true;
  const guiCanDelete_table_library_0 = true;
  const guiTableOptions_table_library_0 = useMemo(() => ({
    ...{"showHeader": true, "stripedRows": false, "showPagination": true, "rowsPerPage": 5, "actionButtons": true},
    actionButtons: true,
    canCreate: guiCanCreate_table_library_0,
    canEdit: guiCanEdit_table_library_0,
    canDelete: guiCanDelete_table_library_0,
    columns: guiFilteredColumns_table_library_0,
    formColumns: guiFilteredFormColumns_table_library_0,
  }), [guiCanCreate_table_library_0, guiCanEdit_table_library_0, guiCanDelete_table_library_0, guiFilteredColumns_table_library_0, guiFilteredFormColumns_table_library_0]);

  const screenHidden = useMemo(() => shouldHide("Library", userRole), [shouldHide, userRole]);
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
        <NavLink to="/library" end style={({ isActive }) => ({ padding: "8px 14px", borderRadius: "999px", textDecoration: "none", fontWeight: 600, color: isActive ? "#ffffff" : "#1f2937", background: isActive ? "#111827" : "#f3f4f6", border: isActive ? "1px solid #111827" : "1px solid #d1d5db" })}>Library</NavLink>
        <NavLink to="/book" style={({ isActive }) => ({ padding: "8px 14px", borderRadius: "999px", textDecoration: "none", fontWeight: 600, color: isActive ? "#ffffff" : "#1f2937", background: isActive ? "#111827" : "#f3f4f6", border: isActive ? "1px solid #111827" : "1px solid #d1d5db" })}>Book</NavLink>
        <NavLink to="/author" style={({ isActive }) => ({ padding: "8px 14px", borderRadius: "999px", textDecoration: "none", fontWeight: 600, color: isActive ? "#ffffff" : "#1f2937", background: isActive ? "#111827" : "#f3f4f6", border: isActive ? "1px solid #111827" : "1px solid #d1d5db" })}>Author</NavLink>
      </div>
    <div id="page-library-0">
    <div id="iq5mj" style={{"width": "auto", "height": "100vh", "padding": "0", "margin": "0", "position": "static", "textAlign": "left", "zIndex": 0, "--chart-color-palette": "default"}}>
      <main id="ivp6j" style={{"width": "auto", "height": "auto", "padding": "40px", "margin": "0", "position": "static", "textAlign": "left", "zIndex": 0, "background": "#f5f5f5", "--chart-color-palette": "default"}}>
        <h1 id="i1hoz" style={{"width": "auto", "height": "auto", "padding": "0", "margin": "0 0 4px 0", "fontSize": "32px", "position": "static", "textAlign": "left", "zIndex": 0, "color": "#333", "--chart-color-palette": "default"}}>{"Library"}</h1>
        <p id="idvjp" style={{"width": "auto", "height": "auto", "padding": "0", "margin": "0 0 24px 0", "position": "static", "textAlign": "left", "zIndex": 0, "color": "#666", "--chart-color-palette": "default"}}>{"Manage Library data"}</p>
        <TableBlock id="table-library-0" styles={{"width": "100%", "height": "auto", "padding": "0", "margin": "16px 0 0 0", "position": "static", "textAlign": "left", "zIndex": 0, "--chart-color-palette": "default"}} title="Library List" dataBinding={{"entity": "Library", "endpoint": "/library/"}} options={guiTableOptions_table_library_0} />
      </main>
    </div>    </div>
    </>
  );
};

export default Library;
