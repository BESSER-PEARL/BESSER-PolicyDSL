import React from "react";
import { TableBlock } from "../components/runtime/TableBlock";

const Author: React.FC = () => {
  return (
    <div id="page-author-2">
    <div id="ii3sg" style={{"width": "auto", "height": "100vh", "padding": "0", "margin": "0", "position": "static", "textAlign": "left", "zIndex": 0, "--chart-color-palette": "default"}}>
      <main id="icmpg" style={{"width": "auto", "height": "auto", "padding": "40px", "margin": "0", "position": "static", "textAlign": "left", "zIndex": 0, "backgroundColor": "#f5f5f5", "--chart-color-palette": "default"}}>
        <h1 id="ixp5e" style={{"width": "auto", "height": "auto", "padding": "0", "margin": "0 0 4px 0", "fontSize": "32px", "position": "static", "textAlign": "left", "zIndex": 0, "color": "#333", "--chart-color-palette": "default"}}>{"Author"}</h1>
        <p id="iq9jd" style={{"width": "auto", "height": "auto", "padding": "0", "margin": "0 0 24px 0", "position": "static", "textAlign": "left", "zIndex": 0, "color": "#666", "--chart-color-palette": "default"}}>{"Manage Author data"}</p>
        <TableBlock id="table-author-2" styles={{"width": "100%", "height": "auto", "padding": "0", "margin": "16px 0 0 0", "position": "static", "textAlign": "left", "zIndex": 0, "--chart-color-palette": "default"}} title="Author List" dataBinding={{"entity": "Author", "endpoint": "/author/"}} options={{"showHeader": true, "stripedRows": false, "showPagination": true, "rowsPerPage": 5, "actionButtons": true, "columns": [{"label": "Name", "column_type": "field", "field": "name", "type": "str", "required": false}, {"label": "Email", "column_type": "field", "field": "email", "type": "str", "required": false}, {"label": "Books", "column_type": "lookup", "path": "publishes", "entity": "", "field": "title", "type": "str", "required": false}], "formColumns": [{"column_type": "field", "field": "name", "label": "name", "type": "str", "required": true, "defaultValue": null}, {"column_type": "field", "field": "email", "label": "email", "type": "str", "required": true, "defaultValue": null}, {"column_type": "lookup", "path": "publishes", "field": "publishes", "lookup_field": "title", "entity": "Book", "type": "list", "required": false}]}} />
      </main>
    </div>    </div>
  );
};

export default Author;
