import React, { useMemo } from "react";
import { useNavigate } from "react-router-dom";
import { NavLink } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";

const Home: React.FC = () => {
  const navigate = useNavigate();
  const { user, userRole, logout, setUserRole } = useAuth();

  return (
    <>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "8px", padding: "12px 0", margin: "0 auto 16px auto", maxWidth: "520px" }}>
        <div>Role: <strong>{userRole}</strong></div>
        <div style={{ display: "flex", gap: "8px", alignItems: "center", flexWrap: "wrap" }}>
          <select value={userRole} onChange={(e) => setUserRole(e.target.value)} style={{ padding: "6px 10px", borderRadius: "8px" }} >
          <option value="Librarian">Librarian</option>
          <option value="Faculty">Faculty</option>
          <option value="Student">Student</option>
          </select>
          <button onClick={logout} style={{ padding: "6px 10px", borderRadius: "8px" }}>Sign out</button>
        </div>
      </div>
      <div style={{ display: "flex", gap: "10px", flexWrap: "wrap", alignItems: "center", padding: "0 0 18px 0", margin: "0 auto 8px auto", maxWidth: "520px" }}>
        <NavLink to="/home" end style={({ isActive }) => ({ padding: "8px 14px", borderRadius: "999px", textDecoration: "none", fontWeight: 600, color: isActive ? "#ffffff" : "#1f2937", background: isActive ? "#111827" : "#f3f4f6", border: isActive ? "1px solid #111827" : "1px solid #d1d5db" })}>Home</NavLink>
        <NavLink to="/library" style={({ isActive }) => ({ padding: "8px 14px", borderRadius: "999px", textDecoration: "none", fontWeight: 600, color: isActive ? "#ffffff" : "#1f2937", background: isActive ? "#111827" : "#f3f4f6", border: isActive ? "1px solid #111827" : "1px solid #d1d5db" })}>Library</NavLink>
        <NavLink to="/book" style={({ isActive }) => ({ padding: "8px 14px", borderRadius: "999px", textDecoration: "none", fontWeight: 600, color: isActive ? "#ffffff" : "#1f2937", background: isActive ? "#111827" : "#f3f4f6", border: isActive ? "1px solid #111827" : "1px solid #d1d5db" })}>Book</NavLink>
        <NavLink to="/author" style={({ isActive }) => ({ padding: "8px 14px", borderRadius: "999px", textDecoration: "none", fontWeight: 600, color: isActive ? "#ffffff" : "#1f2937", background: isActive ? "#111827" : "#f3f4f6", border: isActive ? "1px solid #111827" : "1px solid #d1d5db" })}>Author</NavLink>
      </div>
    <div id="home-1774619096890" style={{"padding": "32px 24px", "maxWidth": "520px", "margin": "0 auto", "display": "flex", "flexDirection": "column", "gap": "14px", "alignItems": "center", "justifyContent": "center", "minHeight": "60vh"}}>
    <button id="imu73" className="action-button-component" style={{"width": "auto", "height": "auto", "padding": "10px 18px", "margin": "0", "fontSize": "15px", "position": "static", "textAlign": "center", "zIndex": 0, "background": "linear-gradient(90deg, #2563eb 0%, #1e40af 100%)", "color": "#fff", "--chart-color-palette": "default", "display": "grid", "alignItems": "center", "gap": "16px", "minWidth": "240px", "cursor": "pointer", "borderRadius": "10px"}} onClick={() => navigate("/book")} {...{"type": "button", "data-action-type": "navigate", "data-confirmation": "false", "data-confirmation-message": "Are you sure?", "button-label": "BookButton", "data-target-screen": "page-book-1", "target-screen": "page:page-book-1"}}>{"BookButton"}</button>
    <button id="il23m" className="action-button-component" style={{"width": "auto", "height": "auto", "padding": "10px 18px", "margin": "0", "fontSize": "15px", "position": "static", "textAlign": "center", "zIndex": 0, "background": "linear-gradient(90deg, #2563eb 0%, #1e40af 100%)", "color": "#fff", "--chart-color-palette": "default", "display": "grid", "alignItems": "center", "gap": "16px", "minWidth": "240px", "cursor": "pointer", "borderRadius": "10px"}} onClick={() => navigate("/author")} {...{"type": "button", "data-action-type": "navigate", "data-confirmation": "false", "data-confirmation-message": "Are you sure?", "button-label": "AuthorButton", "data-target-screen": "page-author-2", "target-screen": "page:page-author-2"}}>{"AuthorButton"}</button>
    <button id="ieil8" className="action-button-component" style={{"width": "auto", "height": "auto", "padding": "10px 18px", "margin": "0", "fontSize": "15px", "position": "static", "textAlign": "center", "zIndex": 0, "background": "linear-gradient(90deg, #2563eb 0%, #1e40af 100%)", "color": "#fff", "--chart-color-palette": "default", "display": "grid", "alignItems": "center", "gap": "16px", "minWidth": "240px", "cursor": "pointer", "borderRadius": "10px"}} onClick={() => navigate("/library")} {...{"type": "button", "data-action-type": "navigate", "data-confirmation": "false", "data-confirmation-message": "Are you sure?", "button-label": "LibraryButton", "data-target-screen": "page-library-0", "target-screen": "page:page-library-0"}}>{"LibraryButton"}</button>    </div>
    </>
  );
};

export default Home;
