import React from "react";
import { Routes, Route, Navigate } from "react-router-dom";
import { TableProvider } from "./contexts/TableContext";
import { AuthProvider, useAuth } from "./contexts/AuthContext";
import { GUIPolicyProvider } from "./contexts/GUIPolicyContext";
import LoginPage from "./pages/LoginPage";
import Home from "./pages/Home";
import Library from "./pages/Library";
import Book from "./pages/Book";
import Author from "./pages/Author";

const RequireAuth: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { isAuthenticated } = useAuth();
  if (!isAuthenticated) return <Navigate to="/login" replace />;
  return <>{children}</>;
};

function App() {
  return (
    <TableProvider>
      <AuthProvider>
        <GUIPolicyProvider>
      <div className="app-container">
        <main className="app-main">
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/home" element={<RequireAuth><Home /></RequireAuth>} />
            <Route path="/library" element={<RequireAuth><Library /></RequireAuth>} />
            <Route path="/book" element={<RequireAuth><Book /></RequireAuth>} />
            <Route path="/author" element={<RequireAuth><Author /></RequireAuth>} />
            <Route path="/" element={<Navigate to="/home" replace />} />
            <Route path="*" element={<Navigate to="/home" replace />} />
          </Routes>
        </main>
      </div>
        </GUIPolicyProvider>
      </AuthProvider>
    </TableProvider>
  );
}
export default App;
