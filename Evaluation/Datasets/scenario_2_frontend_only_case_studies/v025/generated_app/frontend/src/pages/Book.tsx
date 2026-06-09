import React from "react";
import { TableBlock } from "../components/runtime/TableBlock";

const Book: React.FC = () => {
  return (
    <div id="page-book-1">
    <div id="ikd78" style={{"width": "auto", "height": "100vh", "padding": "0", "margin": "0", "position": "static", "textAlign": "left", "zIndex": 0, "--chart-color-palette": "default"}}>
      <main id="iofwf" style={{"width": "auto", "height": "auto", "padding": "40px", "margin": "0", "position": "static", "textAlign": "left", "zIndex": 0, "backgroundColor": "#f5f5f5", "--chart-color-palette": "default"}}>
        <h1 id="ilmo7" style={{"width": "auto", "height": "auto", "padding": "0", "margin": "0 0 4px 0", "fontSize": "32px", "position": "static", "textAlign": "left", "zIndex": 0, "color": "#333", "--chart-color-palette": "default"}}>{"Book"}</h1>
        <p id="i8m1h" style={{"width": "auto", "height": "auto", "padding": "0", "margin": "0 0 24px 0", "position": "static", "textAlign": "left", "zIndex": 0, "color": "#666", "--chart-color-palette": "default"}}>{"Manage Book data"}</p>
        <TableBlock id="table-book-1" styles={{"width": "100%", "height": "auto", "padding": "0", "margin": "16px 0 0 0", "position": "static", "textAlign": "left", "zIndex": 0, "--chart-color-palette": "default"}} title="Book List" dataBinding={{"entity": "Book", "endpoint": "/book/"}} options={{"showHeader": true, "stripedRows": false, "showPagination": true, "rowsPerPage": 5, "actionButtons": true, "columns": [{"label": "Title", "column_type": "field", "field": "title", "type": "str", "required": false}, {"label": "Pages", "column_type": "field", "field": "pages", "type": "str", "required": false}, {"label": "Release", "column_type": "field", "field": "release", "type": "str", "required": false}, {"label": "Library", "column_type": "lookup", "path": "locatedIn", "entity": "", "field": "name", "type": "str", "required": false}, {"label": "Authors", "column_type": "lookup", "path": "writedBy", "entity": "", "field": "name", "type": "str", "required": false}], "formColumns": [{"column_type": "field", "field": "title", "label": "title", "type": "str", "required": true, "defaultValue": null}, {"column_type": "field", "field": "pages", "label": "pages", "type": "int", "required": true, "defaultValue": null}, {"column_type": "field", "field": "release", "label": "release", "type": "date", "required": true, "defaultValue": null}, {"column_type": "lookup", "path": "locatedIn", "field": "locatedIn", "lookup_field": "address", "entity": "Library", "type": "str", "required": true}, {"column_type": "lookup", "path": "writedBy", "field": "writedBy", "lookup_field": "name", "entity": "Author", "type": "list", "required": true}]}} />
      </main>
    </div>    </div>
  );
};

export default Book;
