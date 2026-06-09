import React from "react";
import { TableBlock } from "../components/runtime/TableBlock";

const Library: React.FC = () => {
  return (
    <div id="page-library-0">
    <div id="iq5mj" style={{"width": "auto", "height": "100vh", "padding": "0", "margin": "0", "position": "static", "textAlign": "left", "zIndex": 0, "--chart-color-palette": "default"}}>
      <main id="ivp6j" style={{"width": "auto", "height": "auto", "padding": "40px", "margin": "0", "position": "static", "textAlign": "left", "zIndex": 0, "backgroundColor": "#f5f5f5", "--chart-color-palette": "default"}}>
        <h1 id="i1hoz" style={{"width": "auto", "height": "auto", "padding": "0", "margin": "0 0 4px 0", "fontSize": "32px", "position": "static", "textAlign": "left", "zIndex": 0, "color": "#333", "--chart-color-palette": "default"}}>{"Library"}</h1>
        <p id="idvjp" style={{"width": "auto", "height": "auto", "padding": "0", "margin": "0 0 24px 0", "position": "static", "textAlign": "left", "zIndex": 0, "color": "#666", "--chart-color-palette": "default"}}>{"Manage Library data"}</p>
        <TableBlock id="table-library-0" styles={{"width": "100%", "height": "auto", "padding": "0", "margin": "16px 0 0 0", "position": "static", "textAlign": "left", "zIndex": 0, "--chart-color-palette": "default"}} title="Library List" dataBinding={{"entity": "Library", "endpoint": "/library/"}} options={{"showHeader": true, "stripedRows": false, "showPagination": true, "rowsPerPage": 5, "actionButtons": true, "columns": [{"label": "Name", "column_type": "field", "field": "name", "type": "str", "required": false}, {"label": "Address", "column_type": "field", "field": "address", "type": "str", "required": false}, {"label": "Books", "column_type": "lookup", "path": "has", "entity": "", "field": "title", "type": "str", "required": false}], "formColumns": [{"column_type": "field", "field": "address", "label": "address", "type": "str", "required": true, "defaultValue": null}, {"column_type": "field", "field": "name", "label": "name", "type": "str", "required": true, "defaultValue": null}, {"column_type": "lookup", "path": "has", "field": "has", "lookup_field": "title", "entity": "Book", "type": "list", "required": false}]}} />
      </main>
    </div>    </div>
  );
};

export default Library;
