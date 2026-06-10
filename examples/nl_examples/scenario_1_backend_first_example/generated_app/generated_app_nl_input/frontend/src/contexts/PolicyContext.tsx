import React, { createContext, useContext, useEffect, useState } from "react";

export interface PolicyRule {
  id?: string;
  name?: string;
  rule_id?: string;
  rule_name?: string;
  effect: "ALLOW" | "DENY";
  subject?: string;
  subject_role?: string;
  resource_name?: string;
  permission: string;
  resource?: string[] | string;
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

  canPerformAction: (resourceName: string, permission: string, userRole: string) => boolean;
  getUIEffect: (resourceName: string, userRole: string) => "enabled" | "disabled" | "hidden";
  getViewableAttributes: (userRole: string) => string[];
}

const PolicyContext = createContext<PolicyContextValue | undefined>(undefined);

export const PolicyProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [policies, setPolicies] = useState<Policy | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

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

  const getRoleKey = (userRole: string) => {
    const normalized = userRole.trim().toLowerCase();
    return normalized.startsWith("role_") ? normalized : `role_${normalized}`;
  };
  const getRuleRole = (rule: PolicyRule): string => rule.subject_role ?? rule.subject ?? "";
  const getRuleResourceName = (rule: PolicyRule): string | undefined =>
    rule.resource_name ?? (typeof rule.resource === "string" ? rule.resource : undefined);

  const canPerformAction = (resourceName: string, permission: string, userRole: string): boolean => {
    if (!policies) return false;

    const roleKey = getRoleKey(userRole);
    const relevantRules = policies.rules.filter(
      (rule) =>
        getRuleResourceName(rule) === resourceName && getRuleRole(rule) === roleKey && rule.permission === permission
    );

    if (relevantRules.length === 0) return false;
    if (relevantRules.some((rule) => rule.effect === "DENY")) return false;
    return relevantRules.some((rule) => rule.effect === "ALLOW");
  };

  const getUIEffect = (resourceName: string, userRole: string): "enabled" | "disabled" | "hidden" => {
    if (!policies) return "hidden";

    const roleKey = getRoleKey(userRole);
    const relevantRules = policies.rules.filter(
      (rule) => getRuleResourceName(rule) === resourceName && getRuleRole(rule) === roleKey
    );

    if (relevantRules.length === 0) return "hidden";

    if (relevantRules.some((rule) => rule.permission === "HIDE" && rule.effect === "DENY")) return "hidden";
    if (relevantRules.some((rule) => rule.permission === "DISABLE" && rule.effect === "DENY")) return "disabled";
    if (relevantRules.some((rule) => rule.permission === "EDIT" && rule.effect === "ALLOW")) return "enabled";

    return "hidden";
  };

  const getViewableAttributes = (userRole: string): string[] => {
    if (!policies) return [];

    const roleKey = getRoleKey(userRole);
    const attributeRules = policies.rules.filter(
      (rule) => getRuleRole(rule) === roleKey && rule.permission === "VIEW" && Array.isArray(rule.resource)
    );

    if (attributeRules.length === 0) return [];

    let allowedAttributes: string[] = [];
    attributeRules.forEach((rule) => {
      if (rule.effect === "ALLOW") {
        allowedAttributes.push(...(rule.resource as string[]));
      }
    });

    return allowedAttributes.filter((value, index, self) => self.indexOf(value) === index);
  };

  useEffect(() => {
    fetchPolicies();
  }, []);

  return (
    <PolicyContext.Provider value={{ policies, loading, error, refreshPolicies, canPerformAction, getUIEffect, getViewableAttributes }}>
      {children}
    </PolicyContext.Provider>
  );
};

export const usePolicy = () => {
  const context = useContext(PolicyContext);
  if (!context) {
    throw new Error("usePolicy must be used within a PolicyProvider");
  }
  return context;
};