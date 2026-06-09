import React, { createContext, useContext, useState, useEffect } from "react";
import axios from "axios";

// ===== Types =====

export type UserRole = "Librarian" | "Faculty" | "Student" | "Admin" | "Guest" | "Manager" | "Auditor" | "Editor" | "Viewer" | "Analyst";

export interface UserInfo {
  username: string;
  displayName: string;
  role: UserRole;
}

// Pre-configured demo accounts (one per role)
export const DEMO_USERS: Record<string, { password: string; displayName: string; role: UserRole }> = {
  "librarian": { password: "librarian", displayName: "Librarian", role: "Librarian" },
  "faculty": { password: "faculty", displayName: "Faculty", role: "Faculty" },
  "student": { password: "student", displayName: "Student", role: "Student" },
  "admin": { password: "admin", displayName: "Admin", role: "Admin" },
  "guest": { password: "guest", displayName: "Guest", role: "Guest" },
  "manager": { password: "manager", displayName: "Manager", role: "Manager" },
  "auditor": { password: "auditor", displayName: "Auditor", role: "Auditor" },
  "editor": { password: "editor", displayName: "Editor", role: "Editor" },
  "viewer": { password: "viewer", displayName: "Viewer", role: "Viewer" },
  "analyst": { password: "analyst", displayName: "Analyst", role: "Analyst" },
};

interface AuthContextValue {
  user: UserInfo | null;
  userRole: UserRole;
  isAuthenticated: boolean;
  login: (username: string, password: string) => { success: boolean; error?: string };
  logout: () => void;
  setUserRole: (role: UserRole) => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<UserInfo | null>(() => {
    const saved = localStorage.getItem("authUser");
    try { return saved ? JSON.parse(saved) : null; } catch { return null; }
  });

  const userRole: UserRole = (user?.role as UserRole) || "Analyst";

  useEffect(() => {
    if (user) {
      localStorage.setItem("authUser", JSON.stringify(user));
      axios.defaults.headers.common["x-role"] = user.role.toUpperCase();
    } else {
      localStorage.removeItem("authUser");
      delete axios.defaults.headers.common["x-role"];
    }
  }, [user]);

  const login = (username: string, password: string): { success: boolean; error?: string } => {
    const account = DEMO_USERS[username.toLowerCase()];
    if (!account || account.password !== password) {
      return { success: false, error: "Invalid username or password" };
    }
    setUser({ username: username.toLowerCase(), displayName: account.displayName, role: account.role });
    return { success: true };
  };

  const logout = () => setUser(null);

  const setUserRole = (role: UserRole) => {
    const entry = Object.entries(DEMO_USERS).find(([, v]) => v.role === role);
    if (entry) {
      setUser({ username: entry[0], displayName: entry[1].displayName, role });
    }
  };

  return (
    <AuthContext.Provider value={{ user, userRole, isAuthenticated: !!user, login, logout, setUserRole }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
};