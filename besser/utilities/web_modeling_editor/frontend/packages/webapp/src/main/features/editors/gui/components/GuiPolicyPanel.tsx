import React, { useCallback, useEffect, useMemo, useState } from 'react';
import type { Editor } from 'grapesjs';
import { ProjectStorageRepository } from '../../../../shared/services/storage/ProjectStorageRepository';
import {
  getActiveDiagram,
  getReferencedDiagram,
  GuiPolicyData,
  GuiPolicyRuleData,
} from '../../../../shared/types/project';
import { getClassMetadata } from '../diagram-helpers';

interface Props {
  editor: Editor;
  onClose: () => void;
}

type ElementType = 'screen' | 'button' | 'field' | 'widget';

interface GuiElement {
  name: string;
  type: ElementType;
}

// Permission options per element type (value = encoded as effect+permission)
const SCREEN_OPTIONS = [
  { label: 'Allow (default)', value: '' },
  { label: 'Deny (hide)', value: 'DENY|VIEW' },
];

const BUTTON_OPTIONS = [
  { label: 'Enabled (default)', value: '' },
  { label: 'Disabled', value: 'DENY|ENABLE' },
  { label: 'Hidden', value: 'DENY|VIEW' },
];

const FIELD_OPTIONS = [
  { label: 'Visible (default)', value: '' },
  { label: 'Masked', value: 'ALLOW|MASK' },
  { label: 'Hidden', value: 'DENY|VIEW' },
];

const WIDGET_OPTIONS = [
  { label: 'Visible (default)', value: '' },
  { label: 'Hidden', value: 'DENY|VIEW' },
];

function optionsFor(type: ElementType) {
  if (type === 'screen') return SCREEN_OPTIONS;
  if (type === 'button') return BUTTON_OPTIONS;
  if (type === 'widget') return WIDGET_OPTIONS;
  return FIELD_OPTIONS;
}

const FIELD_TYPES = new Set(['enhanced-input', 'enhanced-select', 'enhanced-textarea']);
const FIELD_TAGNAMES = new Set(['input', 'select', 'textarea']);

// Widget types (charts, tables, maps, metric cards registered in the WME)
const WIDGET_TYPES = new Set([
  'table',
  'line-chart', 'bar-chart', 'pie-chart', 'radar-chart', 'radial-bar-chart',
  'map',
  'metric-card',
]);

const WIDGET_LABELS: Record<string, string> = {
  'table': 'Table',
  'line-chart': 'Line Chart',
  'bar-chart': 'Bar Chart',
  'pie-chart': 'Pie Chart',
  'radar-chart': 'Radar Chart',
  'radial-bar-chart': 'Radial Bar Chart',
  'map': 'Map',
  'metric-card': 'Metric Card',
};

/**
 * Read a property from a live GrapesJS Component model.
 * Tries comp.get(key) first (live model), then falls back to comp[key] (plain object).
 */
function getProp(comp: any, key: string): any {
  return typeof comp.get === 'function' ? comp.get(key) : comp[key];
}

/**
 * Recursively walk a live GrapesJS Component model tree using the GrapesJS
 * API (`.get()` / `.each()`) — avoids Backbone Collection iteration issues.
 *
 * `widgetCount` tracks how many widgets of each type appear on a page so
 * duplicate widget types get a numeric suffix (e.g. "Bar Chart 2").
 */
function walkGrapesComponent(
  comp: any,
  into: GuiElement[],
  widgetCount: Record<string, number> = {},
) {
  if (!comp) return;
  const type: string = getProp(comp, 'type') || '';
  const tagName: string = (getProp(comp, 'tagName') || '').toLowerCase();
  const attrs: Record<string, any> = getProp(comp, 'attributes') || {};

  // --- Buttons (WME custom action-button type) ---
  if (type === 'action-button') {
    const label: string =
      getProp(comp, 'button-label') ||
      attrs['data-label'] ||
      attrs.id ||
      'Button';
    into.push({ name: label, type: 'button' });
  }
  // --- Tables: emit one widget entry for the whole table PLUS one field entry per column ---
  else if (type === 'table') {
    widgetCount['table'] = (widgetCount['table'] || 0) + 1;
    const tableTitle: string = attrs['chart-title'] || `Table ${widgetCount['table']}`;
    into.push({ name: tableTitle, type: 'widget' });

    // Resolve columns: from the 'columns' attribute or auto-derive from data-source metadata
    let columns: Array<{ field: string; label?: string }> = [];
    const colsAttr = attrs['columns'];
    if (Array.isArray(colsAttr) && colsAttr.length > 0) {
      columns = colsAttr;
    } else if (typeof colsAttr === 'string' && colsAttr.trim().startsWith('[')) {
      try { columns = JSON.parse(colsAttr); } catch (_) { /* ignore */ }
    }
    if (columns.length === 0) {
      const classId: string = attrs['data-source'] || '';
      if (classId) {
        try {
          const meta = getClassMetadata(classId);
          if (meta?.attributes?.length) {
            columns = meta.attributes.map((a: any) => ({ field: a.name, label: a.name }));
          }
        } catch (_) { /* ignore */ }
      }
    }

    for (const col of columns) {
      const colLabel = col.label || col.field;
      // Prefix with table title so fields from different tables don't collide
      into.push({ name: `${tableTitle}: ${colLabel}`, type: 'field' });
    }
  }
  // --- Other widgets: charts, maps, metric cards ---
  else if (WIDGET_TYPES.has(type)) {
    const baseLabel = WIDGET_LABELS[type] || type;
    widgetCount[type] = (widgetCount[type] || 0) + 1;
    const label = widgetCount[type] === 1 ? baseLabel : `${baseLabel} ${widgetCount[type]}`;
    into.push({ name: label, type: 'widget' });
  }
  // --- Form fields: WME enhanced custom types ---
  else if (FIELD_TYPES.has(type)) {
    const fieldName: string =
      getProp(comp, 'field-name') ||
      attrs.name ||
      attrs.placeholder ||
      attrs.id ||
      type;
    into.push({ name: fieldName, type: 'field' });
  }
  // --- Fallback: plain HTML input / select / textarea tags ---
  else if (FIELD_TAGNAMES.has(tagName)) {
    const name: string = attrs.name || attrs.placeholder || attrs.id || tagName;
    into.push({ name, type: 'field' });
  }

  // Recurse — use .each() (Backbone Collection) or .models, never for...of
  const children = typeof comp.get === 'function' ? comp.get('components') : null;
  if (children && typeof children.each === 'function') {
    children.each((child: any) => walkGrapesComponent(child, into, widgetCount));
  } else if (children && Array.isArray(children.models)) {
    children.models.forEach((child: any) => walkGrapesComponent(child, into, widgetCount));
  }
}

/** Extract all GUI elements (screens, buttons, fields) from the live GrapesJS editor. */
function extractElements(editor: Editor): GuiElement[] {
  const elements: GuiElement[] = [];
  try {
    const pagesManager = editor.Pages;
    if (!pagesManager) return elements;

    const pages = pagesManager.getAll();
    if (!pages) return elements;

    // GrapesJS Pages collection — use .each() since it's a Backbone Collection
    const iterFn = typeof (pages as any).each === 'function'
      ? (cb: (p: any) => void) => (pages as any).each(cb)
      : (cb: (p: any) => void) => (Array.isArray(pages) ? pages : Array.from(pages as any)).forEach(cb);

    iterFn((page: any) => {
      const name: string = (typeof page.get === 'function' ? page.get('name') : page.name) || page.id || 'Page';
      elements.push({ name, type: 'screen' });
      const rootComp = typeof page.getMainComponent === 'function' ? page.getMainComponent() : null;
      if (rootComp) {
        // Reset widget counter per page so "Bar Chart" on page 1 and page 2 are independent
        walkGrapesComponent(rootComp, elements, {});
      }
    });
  } catch (err) {
    console.warn('[GuiPolicyPanel] extractElements error:', err);
  }
  return elements;
}

/** Read role names from the class diagram's policy matrix AND user-role model. */
function extractRolesFromClassDiagram(): string[] {
  const project = ProjectStorageRepository.getCurrentProject();
  if (!project) return [];

  const guiDiagram = getActiveDiagram(project, 'GUINoCodeDiagram');
  const classDiagram = getReferencedDiagram(project, guiDiagram, 'ClassDiagram');
  if (!classDiagram?.model) return [];

  const roleSet = new Set<string>();

  // 1. Roles from the user-role model (defined in the Users & Roles panel)
  const userRoleModel = classDiagram.userRoleModel;
  if (userRoleModel?.roles) {
    for (const role of userRoleModel.roles) {
      if (role.name) roleSet.add(role.name);
    }
  }

  // 2. Roles already assigned in the class diagram policy matrix
  const model: any = classDiagram.model;
  const elements: Record<string, any> = model.elements ?? {};
  for (const el of Object.values(elements)) {
    const rules = el?.policies?.rules ?? {};
    for (const roleName of Object.keys(rules)) {
      roleSet.add(roleName);
    }
  }

  return Array.from(roleSet);
}

/** Encode a GuiPolicyRuleData list into a lookup map: `${role}|${type}|${name}` → 'DENY|VIEW' etc. */
function buildRuleMap(rules: GuiPolicyRuleData[]): Map<string, string> {
  const map = new Map<string, string>();
  for (const r of rules) {
    const key = `${r.roleName}|${r.elementType}|${r.elementName}`;
    map.set(key, `${r.effect}|${r.permission}`);
  }
  return map;
}

export const GuiPolicyPanel: React.FC<Props> = ({ editor, onClose }) => {
  const [elements, setElements] = useState<GuiElement[]>([]);
  const [roles, setRoles] = useState<string[]>([]);
  const [customRole, setCustomRole] = useState('');
  const [customRoles, setCustomRoles] = useState<string[]>([]);
  // ruleMap: `${role}|${type}|${name}` → 'EFFECT|PERMISSION' | ''
  const [ruleMap, setRuleMap] = useState<Map<string, string>>(new Map());
  // Snapshot of all roles when the panel opened — used to detect deletions at save time
  const [initialAllRoles, setInitialAllRoles] = useState<string[]>([]);

  useEffect(() => {
    const elems = extractElements(editor);
    setElements(elems);

    const diagramRoles = extractRolesFromClassDiagram();

    const project = ProjectStorageRepository.getCurrentProject();
    const guiDiagram = project ? getActiveDiagram(project, 'GUINoCodeDiagram') : undefined;
    const existingPolicy: GuiPolicyData | undefined = guiDiagram?.guiPolicy;

    const savedCustomRoles: string[] = existingPolicy?.customRoles ?? [];
    setCustomRoles(savedCustomRoles);

    const allRoles = Array.from(new Set([...diagramRoles, ...savedCustomRoles]));
    setRoles(allRoles);
    setInitialAllRoles(allRoles);

    // Only restore rules whose role is still active; stale rules for deleted
    // diagram roles would otherwise leak into the next Save and pollute the
    // generated app with roles the user has already removed.
    const activeRules = (existingPolicy?.rules ?? []).filter(r => allRoles.includes(r.roleName));
    setRuleMap(buildRuleMap(activeRules));
  }, [editor]);

  const allRoles = useMemo(() => Array.from(new Set([...roles, ...customRoles])), [roles, customRoles]);

  const handleCellChange = useCallback((roleName: string, el: GuiElement, value: string) => {
    const key = `${roleName}|${el.type}|${el.name}`;
    setRuleMap(prev => {
      const next = new Map(prev);
      if (value === '') {
        next.delete(key);
      } else {
        next.set(key, value);
      }
      return next;
    });
  }, []);

  const handleAddCustomRole = useCallback(() => {
    const trimmed = customRole.trim();
    if (!trimmed || allRoles.includes(trimmed)) return;
    setCustomRoles(prev => [...prev, trimmed]);
    setRoles(prev => [...prev, trimmed]);
    setCustomRole('');
  }, [customRole, allRoles]);

  const handleDeleteRole = useCallback((roleToDelete: string) => {
    setCustomRoles(prev => prev.filter(r => r !== roleToDelete));
    setRoles(prev => prev.filter(r => r !== roleToDelete));
    setRuleMap(prev => {
      const next = new Map(prev);
      for (const key of Array.from(next.keys())) {
        if (key.startsWith(`${roleToDelete}|`)) next.delete(key);
      }
      return next;
    });
  }, []);

  const handleSave = useCallback(() => {
    const rules: GuiPolicyRuleData[] = [];
    for (const [key, value] of ruleMap.entries()) {
      if (!value) continue;
      const [roleName, elementType, ...nameParts] = key.split('|');
      const elementName = nameParts.join('|');
      const [effect, permission] = value.split('|') as ['ALLOW' | 'DENY', 'VIEW' | 'MASK' | 'ENABLE'];
      rules.push({
        elementName,
        elementType: elementType as ElementType,
        roleName,
        effect,
        permission,
      });
    }

    const project = ProjectStorageRepository.getCurrentProject();
    if (!project) { onClose(); return; }

    const guiDiagramIndex = project.currentDiagramIndices.GUINoCodeDiagram ?? 0;
    const guiDiagram = project.diagrams.GUINoCodeDiagram?.[guiDiagramIndex];
    if (!guiDiagram) { onClose(); return; }

    // Compute the full role list at save time so the generator can see all roles,
    // including class-diagram-derived roles that have no GUI rules set.
    const currentDiagramRoles = extractRolesFromClassDiagram();
    // Use the panel's current role list (roles state) as the source of truth, excluding deleted roles.
    const computedAllRoles = Array.from(new Set([...roles, ...customRoles]));

    const newPolicy: GuiPolicyData = { customRoles, allRoles: computedAllRoles, rules };

    // Sync role changes (additions and deletions) into the class diagram model.
    const classDiagram = getReferencedDiagram(project, guiDiagram, 'ClassDiagram');
    if (classDiagram) {
      const model: any = classDiagram.model;
      const classElements: Record<string, any> = model?.elements ?? {};
      const elementIds = Object.keys(classElements);

      // Roles the user explicitly removed from the panel since it opened.
      // Compare against the panel's current state (roles + customRoles state), NOT currentDiagramRoles,
      // because the class diagram still has the old role at this point in handleSave.
      const removedRoles = initialAllRoles.filter(r => !roles.includes(r) && !customRoles.includes(r));
      const newToClass = customRoles.filter(r => !currentDiagramRoles.includes(r));

      if ((newToClass.length > 0 || removedRoles.length > 0) && elementIds.length > 0) {
        const updatedElements = { ...classElements };

        // Add new custom roles to all elements
        for (const roleToAdd of newToClass) {
          for (const elementId of elementIds) {
            const el = updatedElements[elementId];
            if (!el) continue;
            const existingRules = el?.policies?.rules ?? {};
            if (!(roleToAdd in existingRules)) {
              updatedElements[elementId] = {
                ...el,
                policies: { ...(el.policies ?? {}), rules: { ...existingRules, [roleToAdd]: {} } },
              };
            }
          }
        }

        // Remove deleted roles from all elements
        for (const roleToRemove of removedRoles) {
          for (const elementId of elementIds) {
            const el = updatedElements[elementId];
            if (!el) continue;
            const existingRules = el?.policies?.rules ?? {};
            if (roleToRemove in existingRules) {
              const { [roleToRemove]: _removed, ...restRules } = existingRules;
              updatedElements[elementId] = {
                ...el,
                policies: { ...(el.policies ?? {}), rules: restRules },
              };
            }
          }
        }

        const classDiagramIndex =
          project.diagrams.ClassDiagram?.findIndex((d: any) => d.id === classDiagram.id) ?? 0;
        ProjectStorageRepository.updateDiagram(project.id, 'ClassDiagram', {
          ...classDiagram,
          model: { ...model, elements: updatedElements },
          lastUpdate: new Date().toISOString(),
        }, classDiagramIndex);
      }
    }

    ProjectStorageRepository.updateDiagram(project.id, 'GUINoCodeDiagram', {
      ...guiDiagram,
      guiPolicy: newPolicy,
      lastUpdate: new Date().toISOString(),
    }, guiDiagramIndex);

    onClose();
  }, [ruleMap, roles, customRoles, initialAllRoles, onClose]);

  const screens = elements.filter(e => e.type === 'screen');
  const buttons = elements.filter(e => e.type === 'button');
  const fields = elements.filter(e => e.type === 'field');
  const widgets = elements.filter(e => e.type === 'widget');

  const thStyle: React.CSSProperties = {
    padding: '6px 10px',
    fontWeight: 600,
    fontSize: 12,
    textAlign: 'left',
    whiteSpace: 'nowrap',
    background: '#f5f5f5',
    borderBottom: '1px solid #ddd',
    position: 'sticky',
    top: 0,
    zIndex: 1,
  };
  const tdStyle: React.CSSProperties = {
    padding: '4px 8px',
    fontSize: 12,
    borderBottom: '1px solid #eee',
    whiteSpace: 'nowrap',
  };
  const labelStyle: React.CSSProperties = { fontWeight: 500, fontSize: 11, color: '#555' };
  const badgeStyle = (type: ElementType): React.CSSProperties => ({
    fontSize: 10,
    padding: '1px 5px',
    borderRadius: 3,
    marginLeft: 4,
    background: type === 'screen' ? '#d0e8ff'
      : type === 'button' ? '#d4edda'
      : type === 'widget' ? '#e8d5f5'
      : '#fff3cd',
    color: type === 'screen' ? '#0056b3'
      : type === 'button' ? '#155724'
      : type === 'widget' ? '#6a0dad'
      : '#856404',
  });

  const renderSection = (sectionElements: GuiElement[], title: string) => {
    if (sectionElements.length === 0) return null;
    return (
      <div style={{ marginBottom: 16 }}>
        <div style={{ fontWeight: 600, fontSize: 12, color: '#333', marginBottom: 6, textTransform: 'uppercase', letterSpacing: '0.05em' }}>
          {title}
        </div>
        <div style={{ overflowX: 'auto' }}>
          <table style={{ borderCollapse: 'collapse', width: '100%', minWidth: 300 }}>
            <thead>
              <tr>
                <th style={{ ...thStyle, minWidth: 140 }}>Element</th>
                {allRoles.map(role => (
                  <th key={role} style={{ ...thStyle, minWidth: 120 }}>{role}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {sectionElements.map((el, i) => (
                <tr key={`${el.type}-${el.name}-${i}`} style={{ background: i % 2 === 0 ? '#fff' : '#fafafa' }}>
                  <td style={tdStyle}>
                    {el.name}
                    <span style={badgeStyle(el.type)}>{el.type}</span>
                  </td>
                  {allRoles.map(role => {
                    const key = `${role}|${el.type}|${el.name}`;
                    const val = ruleMap.get(key) ?? '';
                    const opts = optionsFor(el.type);
                    return (
                      <td key={role} style={tdStyle}>
                        <select
                          value={val}
                          onChange={e => handleCellChange(role, el, e.target.value)}
                          style={{
                            fontSize: 11,
                            padding: '2px 4px',
                            border: '1px solid #ccc',
                            borderRadius: 3,
                            background: val ? '#fff8e1' : 'white',
                            width: '100%',
                          }}
                        >
                          {opts.map(o => (
                            <option key={o.value} value={o.value}>{o.label}</option>
                          ))}
                        </select>
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  };

  return (
    <div
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 9999,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        background: 'rgba(0,0,0,0.45)',
      }}
      onClick={e => { if (e.target === e.currentTarget) onClose(); }}
    >
      <div
        style={{
          background: '#fff',
          borderRadius: 8,
          boxShadow: '0 8px 32px rgba(0,0,0,0.18)',
          width: 'min(92vw, 860px)',
          maxHeight: '85vh',
          display: 'flex',
          flexDirection: 'column',
          overflow: 'hidden',
        }}
      >
        {/* Header */}
        <div style={{
          padding: '14px 20px',
          borderBottom: '1px solid #e5e5e5',
          display: 'flex',
          alignItems: 'center',
          gap: 10,
          flexShrink: 0,
        }}>
          <svg viewBox="0 0 24 24" style={{ width: 20, height: 20, fill: '#4a90d9', flexShrink: 0 }}>
            <path d="M12 1L3 5v6c0 5.55 3.84 10.74 9 12 5.16-1.26 9-6.45 9-12V5l-9-4zm0 4l5 2.18V11c0 3.5-2.33 6.79-5 7.93C9.33 17.79 7 14.5 7 11V7.18L12 5zm-1 3v4h2V8h-2zm0 6v2h2v-2h-2z"/>
          </svg>
          <span style={{ fontWeight: 700, fontSize: 15 }}>GUI Access Control</span>
          <span style={{ fontSize: 12, color: '#888', marginLeft: 4 }}>
            — define per-role visibility for pages, buttons, and fields
          </span>
          <button
            onClick={onClose}
            style={{
              marginLeft: 'auto',
              background: 'none',
              border: 'none',
              cursor: 'pointer',
              fontSize: 18,
              color: '#666',
              lineHeight: 1,
              padding: '2px 6px',
            }}
            title="Close"
          >×</button>
        </div>

        {/* Role pills + add custom role */}
        <div style={{ padding: '10px 20px', borderBottom: '1px solid #eee', flexShrink: 0, background: '#fafafa' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
            <span style={labelStyle}>Roles:</span>
            {allRoles.length === 0 && (
              <span style={{ fontSize: 12, color: '#aaa' }}>No roles found — add a custom role below or define roles in the Class Diagram.</span>
            )}
            {allRoles.map(r => {
              const isCustom = customRoles.includes(r);
              return (
                <span key={r} style={{
                  background: isCustom ? '#e8f0fe' : '#f0f0f0',
                  color: isCustom ? '#1a73e8' : '#555',
                  fontSize: 11,
                  padding: '2px 8px', borderRadius: 12, fontWeight: 500,
                  display: 'inline-flex', alignItems: 'center', gap: 4,
                }}>
                  {r}
                  <button
                    onClick={() => handleDeleteRole(r)}
                    title={`Remove role "${r}"`}
                    style={{
                      background: 'none', border: 'none', cursor: 'pointer',
                      color: isCustom ? '#1a73e8' : '#888', fontSize: 12, lineHeight: 1,
                      padding: 0, marginLeft: 2,
                    }}
                  >×</button>
                </span>
              );
            })}
            <div style={{ display: 'flex', gap: 4, marginLeft: 8 }}>
              <input
                type="text"
                value={customRole}
                onChange={e => setCustomRole(e.target.value)}
                onKeyDown={e => e.key === 'Enter' && handleAddCustomRole()}
                placeholder="Add custom role…"
                style={{ fontSize: 11, padding: '3px 8px', border: '1px solid #ccc', borderRadius: 4, width: 140 }}
              />
              <button
                onClick={handleAddCustomRole}
                disabled={!customRole.trim()}
                style={{
                  fontSize: 11, padding: '3px 8px',
                  background: customRole.trim() ? '#1a73e8' : '#ccc',
                  color: '#fff', border: 'none', borderRadius: 4, cursor: customRole.trim() ? 'pointer' : 'default',
                }}
              >+ Add</button>
            </div>
          </div>
        </div>

        {/* Matrix body */}
        <div style={{ flex: 1, overflowY: 'auto', padding: '16px 20px' }}>
          {allRoles.length === 0 ? (
            <div style={{ textAlign: 'center', color: '#aaa', paddingTop: 40, fontSize: 13 }}>
              Add roles to start defining access rules.
            </div>
          ) : (
            <>
              {renderSection(screens, 'Pages / Screens')}
              {renderSection(buttons, 'Buttons')}
              {renderSection(fields, 'Form Fields')}
              {renderSection(widgets, 'Widgets (Charts / Tables / Maps)')}
              {elements.length === 0 && (
                <div style={{ textAlign: 'center', color: '#aaa', paddingTop: 20, fontSize: 13 }}>
                  No pages, buttons, or fields found in the GUI editor.<br />
                  Add some pages and components first.
                </div>
              )}
            </>
          )}
        </div>

        {/* Footer */}
        <div style={{
          padding: '12px 20px',
          borderTop: '1px solid #e5e5e5',
          display: 'flex',
          justifyContent: 'flex-end',
          gap: 8,
          flexShrink: 0,
        }}>
          <button
            onClick={onClose}
            style={{
              padding: '6px 16px', fontSize: 13,
              background: 'none', border: '1px solid #ccc', borderRadius: 4, cursor: 'pointer',
            }}
          >Cancel</button>
          <button
            onClick={handleSave}
            style={{
              padding: '6px 16px', fontSize: 13,
              background: '#1a73e8', color: '#fff', border: 'none', borderRadius: 4, cursor: 'pointer',
            }}
          >Save Policy</button>
        </div>
      </div>
    </div>
  );
};
