import React from "react";
import { Routes, Route, Navigate } from "react-router-dom";
import { TableProvider } from "./contexts/TableContext";
import { AuthProvider, useAuth } from "./contexts/AuthContext";
import { PolicyProvider } from "./contexts/PolicyContext";
import { GUIPolicyProvider } from "./contexts/GUIPolicyContext";
import ProtectedRoute from "./components/ProtectedRoute";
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
        <PolicyProvider>
        <GUIPolicyProvider>
      <div className="app-container">
        <main className="app-main">
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/home" element={<RequireAuth><Home /></RequireAuth>} />
            <Route path="/library" element={<RequireAuth><ProtectedRoute viewResource="library_list_view"><Library /></ProtectedRoute></RequireAuth>} />
            <Route path="/book" element={<RequireAuth><ProtectedRoute viewResource="book_list_view"><Book /></ProtectedRoute></RequireAuth>} />
            <Route path="/author" element={<RequireAuth><ProtectedRoute viewResource="author_list_view"><Author /></ProtectedRoute></RequireAuth>} />
            <Route path="/" element={<Navigate to="/home" replace />} />
            <Route path="*" element={<Navigate to="/home" replace />} />
          </Routes>
        </main>
      </div>
        </GUIPolicyProvider>
        </PolicyProvider>
      </AuthProvider>
    </TableProvider>
  );
}
export default App;
