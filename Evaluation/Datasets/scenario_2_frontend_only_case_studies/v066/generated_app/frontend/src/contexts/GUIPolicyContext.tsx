import React, { createContext, useContext, useState, useEffect } from "react";

// ================= TYPES =================

export interface GUIPolicyRule {
  rule_id: string;
  rule_name: string;
  effect: "ALLOW" | "DENY";
  subject_role: string;
  resource_name: string;
  resource_type: "screen" | "button" | "field" | "component";
  permission: string;
}

export interface GUIPolicy {
  policy_id: string;
  policy_name: string;
  roles: Array<{ id: string; name: string }>;
  rules: GUIPolicyRule[];
}

interface GUIPolicyContextValue {
  policy: GUIPolicy | null;
  loading: boolean;
  error: string | null;

  shouldHide: (resourceName: string, userRole: string) => boolean;
  isEnabled: (resourceName: string, userRole: string) => boolean;
  shouldMask: (resourceName: string, userRole: string) => boolean;
  canView: (resourceName: string, userRole: string) => boolean;
  getFieldEffect: (resourceName: string, userRole: string) => "view" | "mask" | "hide";
  getButtonEffect: (resourceName: string, userRole: string) => "enabled" | "disabled" | "hidden";
}

// ================= CONTEXT =================

const GUIPolicyContext = createContext<GUIPolicyContextValue | undefined>(undefined);

// ================= PROVIDER =================

export const GUIPolicyProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [policy, setPolicy] = useState<GUIPolicy | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch("/gui_policies.json")
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
      })
      .then((data) => {
        setPolicy(data);
        setLoading(false);
      })
      .catch((err) => {
        console.error("[GUIPolicyContext] Error loading gui_policies.json:", err);
        setError(err instanceof Error ? err.message : "Unknown error");
        setLoading(false);
      });
  }, []);

  // ---------- helpers ----------

  const getRoleKey = (userRole: string): string => `role_${userRole.toLowerCase()}`;

  const getRulesForResource = (resourceName: string, userRole: string): GUIPolicyRule[] => {
    if (!policy) return [];
    const roleKey = getRoleKey(userRole);
    return policy.rules.filter(
      (rule) => rule.resource_name === resourceName && rule.subject_role === roleKey
    );
  };

  // ---------- HIDE ----------
  const shouldHide = (resourceName: string, userRole: string): boolean => {
    const rules = getRulesForResource(resourceName, userRole);
    return rules.some((r) => r.permission === "HIDE" && r.effect === "DENY");
  };

  // ---------- ENABLE ----------
  const isEnabled = (resourceName: string, userRole: string): boolean => {
    if (shouldHide(resourceName, userRole)) return false;
    const rules = getRulesForResource(resourceName, userRole);
    if (rules.some((r) => r.permission === "DISABLE" && r.effect === "DENY")) return false;
    if (rules.some((r) => r.permission === "ENABLE" && r.effect === "ALLOW")) return true;
    return false;
  };

  // ---------- MASK ----------
  const shouldMask = (resourceName: string, userRole: string): boolean => {
    if (shouldHide(resourceName, userRole)) return false;
    const rules = getRulesForResource(resourceName, userRole);
    return rules.some((r) => r.permission === "MASK" && r.effect === "ALLOW");
  };

  // ---------- VIEW ----------
  const canView = (resourceName: string, userRole: string): boolean => {
    if (shouldHide(resourceName, userRole)) return false;
    const rules = getRulesForResource(resourceName, userRole);
    return rules.some((r) => r.permission === "VIEW" && r.effect === "ALLOW");
  };

  // ---------- FIELD EFFECT ----------
  const getFieldEffect = (resourceName: string, userRole: string): "view" | "mask" | "hide" => {
    if (shouldHide(resourceName, userRole)) return "hide";
    if (shouldMask(resourceName, userRole)) return "mask";
    if (canView(resourceName, userRole)) return "view";
    // No rules for this resource+role → show by default
    const rules = getRulesForResource(resourceName, userRole);
    return rules.length === 0 ? "view" : "hide";
  };

  // ---------- BUTTON EFFECT ----------
  const getButtonEffect = (resourceName: string, userRole: string): "enabled" | "disabled" | "hidden" => {
    if (shouldHide(resourceName, userRole)) return "hidden";
    const rules = getRulesForResource(resourceName, userRole);
    if (rules.some((r) => r.permission === "DISABLE" && r.effect === "DENY")) return "disabled";
    if (rules.some((r) => r.permission === "ENABLE" && r.effect === "ALLOW")) return "enabled";
    // No matching rules → enabled by default
    return rules.length === 0 ? "enabled" : "hidden";
  };

  return (
    <GUIPolicyContext.Provider
      value={{
        policy,
        loading,
        error,
        shouldHide,
        isEnabled,
        shouldMask,
        canView,
        getFieldEffect,
        getButtonEffect,
      }}
    >
      {children}
    </GUIPolicyContext.Provider>
  );
};

// ================= HOOK =================

export const useGUIPolicy = () => {
  const context = useContext(GUIPolicyContext);
  if (!context) {
    throw new Error("useGUIPolicy must be used within a GUIPolicyProvider");
  }
  return context;
};