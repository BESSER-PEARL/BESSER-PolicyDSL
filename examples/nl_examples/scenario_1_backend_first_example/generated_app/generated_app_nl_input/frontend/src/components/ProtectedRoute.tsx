import React from "react";
import { useAuth } from "../contexts/AuthContext";
import { usePolicy } from "../contexts/PolicyContext";

interface ProtectedRouteProps {
  viewResource: string;
  children: React.ReactNode;
}

const ProtectedRoute: React.FC<ProtectedRouteProps> = ({ viewResource, children }) => {
  const { userRole } = useAuth();
  const { canPerformAction, loading } = usePolicy();

  if (loading) {
    return <div style={{ padding: "40px", textAlign: "center" }}>Loading...</div>;
  }

  const canView = canPerformAction(viewResource, "VIEW", userRole);

  if (!canView) {
    return (
      <div style={{ padding: "40px", textAlign: "center" }}>
        <h1>Access Denied</h1>
        <p>You do not have permission to view this page with the role <strong>{userRole}</strong>.</p>
      </div>
    );
  }

  return <>{children}</>;
};

export default ProtectedRoute;
