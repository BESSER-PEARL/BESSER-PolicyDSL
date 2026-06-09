import React, { useMemo } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";
import { usePolicy } from "../contexts/PolicyContext";

const Home: React.FC = () => {
  const navigate = useNavigate();
  const { user, userRole, logout, setUserRole } = useAuth();
  const { canPerformAction } = usePolicy();

  const canView_book = useMemo(() => canPerformAction("book_list_view", "VIEW", userRole), [canPerformAction, userRole]);
  const canView_author = useMemo(() => canPerformAction("author_list_view", "VIEW", userRole), [canPerformAction, userRole]);
  const canView_library = useMemo(() => canPerformAction("library_list_view", "VIEW", userRole), [canPerformAction, userRole]);
  return (
    <>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", padding: "12px 20px", marginBottom: "20px", background: "linear-gradient(135deg, #667eea 0%, #764ba2 100%)", borderRadius: "10px", color: "#fff" }}>
        <div style={{ display: "flex", alignItems: "center", gap: "12px" }}>
          <div style={{ width: "36px", height: "36px", borderRadius: "50%", background: "rgba(255,255,255,0.2)", display: "flex", alignItems: "center", justifyContent: "center", fontWeight: 700, fontSize: "16px" }}>
            {user?.displayName?.charAt(0) || "?"}
          </div>
          <div>
            <div style={{ fontWeight: 600, fontSize: "15px" }}>{user?.displayName || "Guest"}</div>
            <div style={{ fontSize: "12px", opacity: 0.85 }}>Role: {userRole}</div>
          </div>
        </div>
        <button
          onClick={() => { logout(); window.location.href = "/login"; }}
          style={{ padding: "6px 16px", background: "rgba(255,255,255,0.2)", color: "#fff", border: "1px solid rgba(255,255,255,0.3)", borderRadius: "6px", cursor: "pointer", fontSize: "13px", fontWeight: 500 }}
        >
          Sign Out
        </button>
      </div>
    <div id="home-1774619096890">
    {canView_book && <button id="imu73" className="action-button-component" style={{"width": "auto", "height": "auto", "padding": "10px", "margin": "10px", "fontSize": "13px", "position": "static", "textAlign": "left", "zIndex": 0, "backgroundImage": "linear-gradient(90deg, #2563eb 0%, #1e40af 100%)", "color": "#fff", "--chart-color-palette": "default", "display": "grid", "flexDirection": "column", "justifyContent": "center", "alignItems": "center", "flexWrap": "wrap", "gap": "16px"}} onClick={() => navigate("/book")} {...{"type": "button", "data-action-type": "navigate", "data-confirmation": "false", "data-confirmation-message": "Are you sure?", "button-label": "BookButton", "data-target-screen": "page-book-1", "target-screen": "page:page-book-1"}}>{"BookButton"}</button>}
    {canView_author && <button id="il23m" className="action-button-component" style={{"width": "auto", "height": "auto", "padding": "10px", "margin": "10px", "fontSize": "13px", "position": "static", "textAlign": "left", "zIndex": 0, "backgroundImage": "linear-gradient(90deg, #2563eb 0%, #1e40af 100%)", "color": "#fff", "--chart-color-palette": "default", "display": "grid", "flexDirection": "column", "justifyContent": "center", "alignItems": "center", "flexWrap": "wrap", "gap": "16px"}} onClick={() => navigate("/author")} {...{"type": "button", "data-action-type": "navigate", "data-confirmation": "false", "data-confirmation-message": "Are you sure?", "button-label": "AuthorButton", "data-target-screen": "page-author-2", "target-screen": "page:page-author-2"}}>{"AuthorButton"}</button>}
    {canView_library && <button id="ieil8" className="action-button-component" style={{"width": "auto", "height": "auto", "padding": "10px", "margin": "10px", "fontSize": "13px", "position": "static", "textAlign": "left", "zIndex": 0, "backgroundImage": "linear-gradient(90deg, #2563eb 0%, #1e40af 100%)", "color": "#fff", "--chart-color-palette": "default", "display": "grid", "flexDirection": "column", "justifyContent": "center", "alignItems": "center", "flexWrap": "wrap", "gap": "16px"}} onClick={() => navigate("/library")} {...{"type": "button", "data-action-type": "navigate", "data-confirmation": "false", "data-confirmation-message": "Are you sure?", "button-label": "LibraryButton", "data-target-screen": "page-library-0", "target-screen": "page:page-library-0"}}>{"LibraryButton"}</button>}    </div>
    </>
  );
};

export default Home;
