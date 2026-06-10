import React from "react";
import { Routes, Route, Navigate } from "react-router-dom";
import { TableProvider } from "./contexts/TableContext";
import { AuthProvider, useAuth } from "./contexts/AuthContext";
import { PolicyProvider } from "./contexts/PolicyContext";
import ProtectedRoute from "./components/ProtectedRoute";
import LoginPage from "./pages/LoginPage";
import AuthorManagementScreen from "./pages/AuthorManagementScreen";
import BookManagementScreen from "./pages/BookManagementScreen";
import LibraryManagementScreen from "./pages/LibraryManagementScreen";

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
      <div className="app-container">
        <main className="app-main">
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/Author" element={<RequireAuth><ProtectedRoute viewResource="author_list_view"><AuthorManagementScreen /></ProtectedRoute></RequireAuth>} />
            <Route path="/Book" element={<RequireAuth><ProtectedRoute viewResource="book_list_view"><BookManagementScreen /></ProtectedRoute></RequireAuth>} />
            <Route path="/Library" element={<RequireAuth><ProtectedRoute viewResource="library_list_view"><LibraryManagementScreen /></ProtectedRoute></RequireAuth>} />
            <Route path="/" element={<Navigate to="/Library" replace />} />
            <Route path="*" element={<Navigate to="/Library" replace />} />
          </Routes>
        </main>
      </div>
        </PolicyProvider>
      </AuthProvider>
    </TableProvider>
  );
}
export default App;
