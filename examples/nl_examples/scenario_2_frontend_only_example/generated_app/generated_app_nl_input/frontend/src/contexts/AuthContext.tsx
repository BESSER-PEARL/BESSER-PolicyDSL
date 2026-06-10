import React, { createContext, useContext, useEffect, useState } from "react";
import axios from "axios";

export type UserRole = "Librarian" | "Faculty" | "Student";

export interface UserInfo {
  username: string;
  displayName: string;
  role: UserRole;
}

export const DEMO_USERS: Record<string, { password: string; displayName: string; role: UserRole }> = {
  "librarian": { password: "librarian", displayName: "Librarian", role: "Librarian" },
  "faculty": { password: "faculty", displayName: "Faculty", role: "Faculty" },
  "student": { password: "student", displayName: "Student", role: "Student" },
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

const normalizeRole = (role: string | null | undefined): UserRole | null => {
  if (!role) return null;
  const trimmed = role.trim();
  if (!trimmed) return null;
  const withoutPrefix = trimmed.toLowerCase().startsWith("role_") ? trimmed.slice(5) : trimmed;
  const normalized = withoutPrefix.charAt(0).toUpperCase() + withoutPrefix.slice(1).toLowerCase();
  return normalized as UserRole;
};

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<UserInfo | null>(() => {
    const saved = localStorage.getItem("authUser");
    try {
      if (!saved) return null;
      const parsed = JSON.parse(saved) as UserInfo;
      const normalizedRole = normalizeRole(parsed?.role as string | undefined);
      return normalizedRole ? { ...parsed, role: normalizedRole } : null;
    } catch {
      return null;
    }
  });

  const userRole: UserRole = (user?.role as UserRole) || ("Librarian" as UserRole);

  useEffect(() => {
    if (user) {
      localStorage.setItem("authUser", JSON.stringify(user));
      axios.defaults.headers.common["x-role"] = String(user.role).toUpperCase();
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
    setUser({ username: username.toLowerCase(), displayName: account.displayName, role: normalizeRole(account.role as string) ?? account.role });
    return { success: true };
  };

  const logout = () => setUser(null);

  const setUserRole = (role: UserRole) => {
    const normalizedRole = normalizeRole(role as string) ?? role;
    const entry = Object.entries(DEMO_USERS).find(([, v]) => v.role === normalizedRole);
    if (entry) {
      setUser({ username: entry[0], displayName: entry[1].displayName, role: normalizedRole });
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