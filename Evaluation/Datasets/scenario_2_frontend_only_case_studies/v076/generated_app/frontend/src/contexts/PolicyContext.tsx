import React, { createContext, useContext, useState, useEffect } from "react";

// ================= TYPES =================

export interface PolicyRule {
  rule_id: string;
  rule_name: string;
  effect: "ALLOW" | "DENY";
  subject_role: string;     // e.g. role_librarian
  resource_name?: string;   // e.g. book_edit_action (optional for attribute-level rules)
  permission: string;       // EDIT, VIEW, DISABLE, HIDE, CREATE, DELETE
  resource?: string[] | string; // for attribute-level policies, this can be a list of attributes or a single attribute
}

export interface Policy {
  policy_id: string;
  policy_name: string;
  rules: PolicyRule[];
}

interface PolicyContextValue {
  policies: Policy | null;
  loading: boolean;
  error: string | null;
  refreshPolicies: () => Promise<void>;

  // Basic check (true/false)
  canPerformAction: (
    resourceName: string,
    permission: string,
    userRole: string
  ) => boolean;

  // Advanced UI control
  getUIEffect: (
    resourceName: string,
    userRole: string
  ) => "enabled" | "disabled" | "hidden";

  // Attribute-level policies
  getViewableAttributes: (userRole: string) => string[];
}

// ================= CONTEXT =================

const PolicyContext = createContext<PolicyContextValue | undefined>(undefined);

// ================= PROVIDER =================

export const PolicyProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [policies, setPolicies] = useState<Policy | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // ---------- FETCH POLICIES ----------
  const fetchPolicies = async () => {
    try {
      setLoading(true);
      setError(null);

      const response = await fetch("http://localhost:8000/policies/");
      if (!response.ok) {
        throw new Error(`Failed to fetch policies: ${response.status}`);
      }

      const data = await response.json();
      setPolicies(data);

    } catch (err) {
      console.error("[PolicyContext] Error:", err);
      setError(err instanceof Error ? err.message : "Unknown error");
    } finally {
      setLoading(false);
    }
  };

  const refreshPolicies = async () => {
    await fetchPolicies();
  };

  // ================= CORE LOGIC =================

  const getRoleKey = (userRole: string) => {
    return `role_${userRole.toLowerCase()}`;
  };

  // ---------- BOOLEAN CHECK ----------
  const canPerformAction = (
    resourceName: string,
    permission: string,
    userRole: string
  ): boolean => {
    if (!policies) return false;

    const roleKey = getRoleKey(userRole);

    const relevantRules = policies.rules.filter((rule) =>
      rule.resource_name === resourceName &&
      rule.subject_role === roleKey &&
      rule.permission === permission
    );

    if (relevantRules.length === 0) return false;

    // DENY overrides everything
    if (relevantRules.some((rule) => rule.effect === "DENY")) {
      return false;
    }

    // ALLOW if any
    return relevantRules.some((rule) => rule.effect === "ALLOW");
  };

  // ---------- UI EFFECT (ADVANCED) ----------
  const getUIEffect = (
    resourceName: string,
    userRole: string
  ): "enabled" | "disabled" | "hidden" => {

    if (!policies) return "hidden";

    const roleKey = getRoleKey(userRole);

    const relevantRules = policies.rules.filter((rule) =>
      rule.resource_name === resourceName &&
      rule.subject_role === roleKey
    );

    if (relevantRules.length === 0) return "hidden";

    // Priority: HIDE > DISABLE > ALLOW
    if (relevantRules.some((rule) => rule.permission === "HIDE" && rule.effect === "DENY")) {
      return "hidden";
    }

    if (relevantRules.some((rule) => rule.permission === "DISABLE" && rule.effect === "DENY")) {
      return "disabled";
    }

    if (relevantRules.some((rule) => rule.permission === "EDIT" && rule.effect === "ALLOW")) {
      return "enabled";
    }

    return "hidden";
  };

  // ---------- ATTRIBUTE-LEVEL VIEW ----------
  const getViewableAttributes = (userRole: string): string[] => {
    if (!policies) return [];

    const roleKey = getRoleKey(userRole);

    // Get ALL attribute-based VIEW rules
    const attributeRules = policies.rules.filter((rule) =>
      rule.subject_role === roleKey &&
      rule.permission === "VIEW" &&
      Array.isArray(rule.resource)
    );

    if (attributeRules.length === 0) {
      return []; // No ABAC -> show all
    }

    // Merge all allowed attributes
    let allowedAttributes: string[] = [];

    attributeRules.forEach((rule) => {
      if (rule.effect === "ALLOW") {
        allowedAttributes.push(...(rule.resource as string[]));
      }
    });

    // Remove duplicates
    allowedAttributes = allowedAttributes.filter(
      (value, index, self) => self.indexOf(value) === index
    );

    return allowedAttributes;
  };

  // ================= INIT =================
  useEffect(() => {
    fetchPolicies();
  }, []);

  return (
    <PolicyContext.Provider
      value={{
        policies,
        loading,
        error,
        refreshPolicies,
        canPerformAction,
        getUIEffect,
        getViewableAttributes,
      }}
    >
      {children}
    </PolicyContext.Provider>
  );
};

// ================= HOOK =================

export const usePolicy = () => {
  const context = useContext(PolicyContext);
  if (!context) {
    throw new Error("usePolicy must be used within a PolicyProvider");
  }
  return context;
};