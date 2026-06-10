import React, { useMemo } from "react";
import { useAuth } from "../contexts/AuthContext";

const LibraryScreen: React.FC = () => {
  const { user, userRole, logout, setUserRole } = useAuth();

  return (
    <>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "8px", padding: "12px 0", margin: "0 auto 16px auto", maxWidth: "960px" }}>
        <div>Role: <strong>{userRole}</strong></div>
        <div style={{ display: "flex", gap: "8px", alignItems: "center", flexWrap: "wrap" }}>
          <select value={userRole} onChange={(e) => setUserRole(e.target.value)} style={{ padding: "6px 10px", borderRadius: "8px" }} >
          <option value="Faculty">Faculty</option>
          <option value="Student">Student</option>
          </select>
          <button onClick={logout} style={{ padding: "6px 10px", borderRadius: "8px" }}>Sign out</button>
        </div>
      </div>
    <div id="Library" style={{"padding": "24px", "maxWidth": "960px", "margin": "0 auto"}}>
    <p id="library_text">{"Libraries"}</p>    </div>
    </>
  );
};

export default LibraryScreen;
