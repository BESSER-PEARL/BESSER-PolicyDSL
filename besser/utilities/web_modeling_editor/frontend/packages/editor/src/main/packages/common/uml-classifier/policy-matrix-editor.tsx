import React, { FunctionComponent, useRef, useMemo, useState } from 'react';
import styled from 'styled-components';
import { Button } from '../../../components/controls/button/button';
import { Textfield } from '../../../components/controls/textfield/textfield';
import { TrashIcon } from '../../../components/controls/icon/trash';
import { ModelState } from '../../../components/store/model-state';
import { ClassElementType } from '../../uml-class-diagram';
import {
  ClassPolicies,
  ClassPolicyRule,
  PolicyEffect,
  UMLClassifier,
} from './uml-classifier';
import { diagramBridge } from '../../../services/diagram-bridge';

/**
 * Per-class backend access-control matrix editor.
 *
 * Roles are shared across the diagram: the available role list is the union of
 * every class element's ``policies.rules`` keys (plus any added here), so a
 * role added on one class shows up as an editable row on every class. Writes go
 * through the injected ``update(elementId, { policies })`` thunk.
 */

const ACTIONS: { key: keyof Omit<ClassPolicyRule, 'fields'>; label: string }[] = [
  { key: 'view', label: 'View' },
  { key: 'create', label: 'Create' },
  { key: 'edit', label: 'Edit' },
  { key: 'delete', label: 'Delete' },
];

const Table = styled.table`
  width: 100%;
  border-collapse: collapse;
  font-size: 12px;
  th,
  td {
    padding: 2px 4px;
    text-align: center;
  }
  th:first-child,
  td:first-child {
    text-align: left;
  }
`;

const Cell = styled.button<{ effect?: PolicyEffect }>`
  border: 1px solid currentColor;
  border-radius: 4px;
  padding: 2px 6px;
  min-width: 48px;
  cursor: pointer;
  font-size: 11px;
  opacity: ${(p) => (p.effect ? 1 : 0.4)};
  background: ${(p) => (p.effect === 'allow' ? '#d1fae5' : p.effect === 'deny' ? '#fee2e2' : 'transparent')};
  color: ${(p) => (p.effect === 'allow' ? '#065f46' : p.effect === 'deny' ? '#991b1b' : 'inherit')};
`;

const FieldsRow = styled.div`
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  padding: 2px 0 8px 4px;
  font-size: 11px;
`;

const AddRow = styled.div`
  display: flex;
  gap: 4px;
  margin-top: 6px;
`;

const nextEffect = (current?: PolicyEffect): PolicyEffect | undefined =>
  current === undefined ? 'allow' : current === 'allow' ? 'deny' : undefined;

interface Props {
  element: UMLClassifier;
  elements: ModelState['elements'];
  update: (id: string, values: Partial<UMLClassifier>) => void;
}

export const PolicyMatrixEditor: FunctionComponent<Props> = ({ element, elements, update }) => {
  const [newRole, setNewRole] = useState('');
  const [roleInputFocused, setRoleInputFocused] = useState(false);
  const roleInputRef = useRef<HTMLInputElement>(null);

  const policies: ClassPolicies = element.policies || { rules: {} };

  // Attribute names of this class (for field-visibility checkboxes).
  const attributeNames = useMemo(
    () =>
      element.ownedElements
        .map((id) => elements[id])
        .filter((el) => el && el.type === ClassElementType.ClassAttribute)
        .map((el) => el.name)
        .filter(Boolean),
    [element.ownedElements, elements],
  );

  // Roles shared across all class elements in the diagram, plus any predefined
  // roles from the user-role model (passed via diagramBridge from the webapp).
  const roleNames = useMemo(() => {
    const names = new Set<string>();
    // Predefined roles from the user-role model take precedence (shown first).
    diagramBridge.getPredefinedRoles().forEach((r) => names.add(r));
    Object.values(elements).forEach((el) => {
      const p = (el as UMLClassifier).policies;
      if (p && p.rules) {
        Object.keys(p.rules).forEach((r) => names.add(r));
      }
    });
    Object.keys(policies.rules).forEach((r) => names.add(r));
    return Array.from(names).sort();
  }, [elements, policies.rules]);

  // Roles that originate from the user-role model — shown with a lock badge
  // and cannot be removed via the trash icon (they must be removed in the
  // Users & Roles panel instead).
  const predefinedRoleNames = useMemo(
    () => new Set(diagramBridge.getPredefinedRoles()),
    // Re-derive whenever roleNames changes (which happens when the bridge updates).
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [roleNames],
  );

  const commit = (rules: { [role: string]: ClassPolicyRule }) => {
    // Spread existing policies to preserve the `enabled` flag set by the toggle.
    update(element.id, { policies: { ...policies, rules } } as Partial<UMLClassifier>);
  };

  const cycleAction = (role: string, action: keyof Omit<ClassPolicyRule, 'fields'>) => () => {
    const rule = policies.rules[role] || {};
    const updated: ClassPolicyRule = { ...rule, [action]: nextEffect(rule[action]) };
    if (updated[action] === undefined) delete updated[action];
    commit({ ...policies.rules, [role]: updated });
  };

  const toggleField = (role: string, field: string) => () => {
    const rule = policies.rules[role] || {};
    const current = rule.fields && rule.fields.length ? rule.fields : attributeNames;
    const has = current.includes(field);
    const nextFields = has ? current.filter((f) => f !== field) : [...current, field];
    commit({ ...policies.rules, [role]: { ...rule, fields: nextFields } });
  };

  const addRole = () => {
    const name = newRole.trim();
    if (!name || policies.rules[name]) {
      setNewRole('');
      return;
    }
    commit({ ...policies.rules, [name]: {} });
    setNewRole('');
  };

  // Read users fresh every render so additions in the User Diagram are reflected
  // immediately without needing a memo invalidation.
  const existingRoleSet = new Set(roleNames.map((r) => r.toLowerCase()));
  const userQuery = newRole.trim().toLowerCase();
  const userSuggestions = diagramBridge
    .getPredefinedUsers()
    .filter((name) => name && !existingRoleSet.has(name.toLowerCase()))
    .filter((name) => !userQuery || name.toLowerCase().includes(userQuery));

  const removeRole = (role: string) => () => {
    const { [role]: _removed, ...rest } = policies.rules;
    commit(rest);
  };

  return (
    // Stop pointer events from bubbling to the document-level deselect handler,
    // which would otherwise clear the selection and close the properties popup
    // when interacting with these controls (the popup's own fields do the same).
    <div onPointerDown={(e) => e.stopPropagation()} onMouseDown={(e) => e.stopPropagation()}>
      <Table>
        <thead>
          <tr>
            <th>Role</th>
            {ACTIONS.map((a) => (
              <th key={a.key}>{a.label}</th>
            ))}
            <th />
          </tr>
        </thead>
        <tbody>
          {roleNames.length === 0 && (
            <tr>
              <td colSpan={ACTIONS.length + 2} style={{ opacity: 0.6 }}>
                No roles yet — add one below.
              </td>
            </tr>
          )}
          {roleNames.map((role) => {
            const rule = policies.rules[role] || {};
            const definedHere = role in policies.rules;
            const isPredefined = predefinedRoleNames.has(role);
            return (
              <React.Fragment key={role}>
                <tr>
                  <td>
                    {role}
                    {isPredefined && (
                      <span
                        title="Defined in Users & Roles panel"
                        style={{ marginLeft: 4, fontSize: 10, opacity: 0.5, verticalAlign: 'middle' }}
                      >
                        🔒
                      </span>
                    )}
                  </td>
                  {ACTIONS.map((a) => (
                    <td key={a.key}>
                      <Cell effect={rule[a.key]} onClick={cycleAction(role, a.key)} type="button">
                        {rule[a.key] ?? '—'}
                      </Cell>
                    </td>
                  ))}
                  <td>
                    {definedHere && !isPredefined && (
                      <Button
                        type="button"
                        color="link"
                        tabIndex={-1}
                        onClick={removeRole(role)}
                        title="Remove role from this class"
                      >
                        <TrashIcon />
                      </Button>
                    )}
                  </td>
                </tr>
                {definedHere && (rule.view === 'allow') && attributeNames.length > 0 && (
                  <tr>
                    <td colSpan={ACTIONS.length + 2}>
                      <FieldsRow>
                        <span style={{ opacity: 0.6 }}>Viewable fields:</span>
                        {attributeNames.map((field) => {
                          const selected =
                            !rule.fields || rule.fields.length === 0 ? true : rule.fields.includes(field);
                          return (
                            <label key={field} style={{ display: 'inline-flex', gap: 2, alignItems: 'center' }}>
                              <input type="checkbox" checked={selected} onChange={toggleField(role, field)} />
                              {field}
                            </label>
                          );
                        })}
                      </FieldsRow>
                    </td>
                  </tr>
                )}
              </React.Fragment>
            );
          })}
        </tbody>
      </Table>
      <AddRow>
        <div style={{ flex: 1, position: 'relative' }}>
          <input
            ref={roleInputRef}
            value={newRole}
            placeholder="+ role (e.g. Librarian)"
            onChange={(e) => setNewRole(e.target.value)}
            onFocus={() => setRoleInputFocused(true)}
            onBlur={() => setTimeout(() => setRoleInputFocused(false), 150)}
            onKeyDown={(e) => { if (e.key === 'Enter') addRole(); }}
            style={{
              width: '100%',
              boxSizing: 'border-box',
              fontSize: 12,
              padding: '3px 6px',
              border: '1px solid #ccc',
              borderRadius: 4,
            }}
          />
          {roleInputFocused && userSuggestions.length > 0 && (
            <ul
              style={{
                position: 'absolute',
                zIndex: 999,
                left: 0,
                right: 0,
                top: '100%',
                marginTop: 2,
                background: '#fff',
                border: '1px solid #ccc',
                borderRadius: 4,
                boxShadow: '0 2px 8px rgba(0,0,0,0.15)',
                listStyle: 'none',
                padding: 0,
                maxHeight: 140,
                overflowY: 'auto',
              }}
            >
              {userSuggestions.map((name) => (
                <li
                  key={name}
                  onMouseDown={() => {
                    setNewRole(name);
                    roleInputRef.current?.focus();
                  }}
                  style={{
                    padding: '4px 8px',
                    fontSize: 12,
                    cursor: 'pointer',
                    display: 'flex',
                    alignItems: 'center',
                    gap: 6,
                  }}
                  onMouseEnter={(e) => { (e.currentTarget as HTMLLIElement).style.background = '#e8f0fe'; }}
                  onMouseLeave={(e) => { (e.currentTarget as HTMLLIElement).style.background = ''; }}
                >
                  <span style={{ opacity: 0.6 }}>👤</span>
                  {name}
                </li>
              ))}
            </ul>
          )}
        </div>
        <Button type="button" color="primary" onClick={addRole}>
          Add role
        </Button>
      </AddRow>
      <p style={{ fontSize: 11, opacity: 0.6, marginTop: 4 }}>
        Click a cell to cycle Allow → Deny → unset. Fields default to all when none selected.
      </p>
    </div>
  );
};
