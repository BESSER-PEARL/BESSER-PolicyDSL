import React, { FunctionComponent, useEffect, useState } from 'react';
import { Text } from '../../../components/controls/text/text';
import { ClassPolicyRule, UMLClassifier } from './uml-classifier';
import { ThemedPath, ThemedRect } from '../../../components/theme/themedComponents';
import { settingsService } from '../../../services/settings/settings-service';
import { ClassElementType } from '../../uml-class-diagram';

const ACTION_KEYS: (keyof Omit<ClassPolicyRule, 'fields'>)[] = ['view', 'create', 'edit', 'delete'];

/** Build a short human-readable access summary from a class's policy matrix. */
const summarizeAccess = (element: UMLClassifier): { role: string; allowed: string; fields: string }[] => {
  const rules = element.policies?.rules || {};
  return Object.keys(rules)
    .sort()
    .map((role) => {
      const rule = rules[role];
      const allowedActions = ACTION_KEYS.filter((a) => rule[a] === 'allow').map((a) => a.toUpperCase());
      const deniedActions = ACTION_KEYS.filter((a) => rule[a] === 'deny').map((a) => a.toLowerCase());
      const allowed =
        (allowedActions.length ? allowedActions.join(', ') : 'none') +
        (deniedActions.length ? ` (no ${deniedActions.join('/')})` : '');
      const fields = rule.view === 'allow' ? (rule.fields && rule.fields.length ? rule.fields.join(', ') : 'all') : '—';
      return { role, allowed, fields };
    });
};

// Classifier types that map to ER entities and can thus be rendered with
// ER flavor (no methods compartment). Enumerations and interfaces have no
// ER equivalent — interfaces in particular define an operation contract,
// which is the exact opposite of an entity.
const ER_CAPABLE_CLASSIFIER_TYPES: ReadonlyArray<string> = [
  ClassElementType.Class,
  ClassElementType.AbstractClass,
];

export const UMLClassifierComponent: FunctionComponent<Props> = ({ element, children, fillColor }) => {
  const clipId = `clip-${element.id}`;
  const isERClassifier =
    settingsService.getClassNotation() === 'ER' &&
    ER_CAPABLE_CLASSIFIER_TYPES.includes(element.type);
  const [accessOpen, setAccessOpen] = useState(false);
  // Shield icon is shown only when the per-element enabled flag is true AND the element has rules.
  const hasPolicies =
    (element.policies?.enabled ?? false) &&
    !!element.policies &&
    Object.keys(element.policies.rules || {}).length > 0;
  const headerH = element.stereotype ? 50 : 40;
  const badgeX = element.bounds.width - 20;
  const summary = hasPolicies ? summarizeAccess(element) : [];
  return (
    <g>
      {/* Clip all content to the element's bounding box so text doesn't overflow */}
      <defs>
        <clipPath id={clipId}>
          <rect width={element.bounds.width} height={element.bounds.height} />
        </clipPath>
      </defs>
      <g clipPath={`url(#${clipId})`}>
        <ThemedRect
          fillColor={fillColor || element.fillColor}
          strokeColor="none"
          width="100%"
          height={element.stereotype ? 50 : 40}
        />
        <ThemedRect
          y={element.stereotype ? 50 : 40}
          width="100%"
          height={element.bounds.height - (element.stereotype ? 50 : 40)}
          strokeColor="none"
        />
        {element.stereotype ? (
          <svg height={50}>
            <Text fill={element.textColor}>
              <tspan x="50%" dy={-8} textAnchor="middle" fontSize="85%">
                {`«${element.stereotype}»`}
              </tspan>
              <tspan
                x="50%"
                dy={18}
                textAnchor="middle"
                fontStyle={element.italic ? 'italic' : undefined}
                textDecoration={element.underline ? 'underline' : undefined}
              >
                {element.name}
              </tspan>
            </Text>
          </svg>
        ) : (
          <svg height={40}>
            <Text
              fill={element.textColor}
              fontStyle={element.italic ? 'italic' : undefined}
              textDecoration={element.underline ? 'underline' : undefined}
            >
              {element.name}
            </Text>
          </svg>
        )}
        {children}
      </g>
      {/* Border and dividers drawn OUTSIDE the clip so they're always visible */}
      <ThemedRect width="100%" height="100%" strokeColor={element.strokeColor} fillColor="none" pointerEvents="none" />
      {element.hasAttributes && (
        <ThemedPath d={`M 0 ${element.headerHeight} H ${element.bounds.width}`} strokeColor={element.strokeColor} />
      )}
      {element.hasMethods && element.stereotype !== 'enumeration' && !isERClassifier && (
        <ThemedPath d={`M 0 ${element.deviderPosition} H ${element.bounds.width}`} strokeColor={element.strokeColor} />
      )}
      {/* Access-policy badge: click to toggle the read-only "who has access" panel. */}
      {hasPolicies && (
        <g
          transform={`translate(${badgeX}, ${headerH / 2 - 8})`}
          pointerEvents="all"
          style={{ cursor: 'pointer' }}
          onClick={(e) => {
            e.stopPropagation();
            setAccessOpen((o) => !o);
          }}
        >
          <title>Access policies — click to view</title>
          <rect x={-2} y={-2} width={20} height={20} fill="transparent" />
          {/* simple shield/lock glyph */}
          <path
            d="M8 0 L15 3 V8 C15 12 12 15 8 16 C4 15 1 12 1 8 V3 Z"
            fill={element.textColor || '#1e40af'}
            opacity={0.85}
          />
          <rect x={5} y={7} width={6} height={5} rx={1} fill="#fff" />
          <path d="M6 7 V5.5 A2 2 0 0 1 10 5.5 V7" stroke="#fff" strokeWidth={1} fill="none" />
        </g>
      )}
      {hasPolicies && accessOpen && (
        <foreignObject x={0} y={element.bounds.height + 4} width={Math.max(element.bounds.width, 240)} height={180}>
          <div
            style={{
              font: '11px sans-serif',
              background: '#ffffff',
              color: '#111',
              border: '1px solid #cbd5e1',
              borderRadius: 6,
              boxShadow: '0 2px 8px rgba(0,0,0,0.15)',
              padding: 8,
              boxSizing: 'border-box',
              maxHeight: 180,
              overflow: 'auto',
            }}
          >
            <div style={{ fontWeight: 600, marginBottom: 4 }}>Who has access — {element.name}</div>
            <table style={{ width: '100%', borderCollapse: 'collapse' }}>
              <thead>
                <tr style={{ textAlign: 'left', opacity: 0.6 }}>
                  <th>Role</th>
                  <th>Allowed</th>
                  <th>Fields</th>
                </tr>
              </thead>
              <tbody>
                {summary.map((row) => (
                  <tr key={row.role}>
                    <td style={{ paddingRight: 6 }}>{row.role}</td>
                    <td style={{ paddingRight: 6 }}>{row.allowed}</td>
                    <td>{row.fields}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </foreignObject>
      )}
    </g>
  );
};

interface Props {
  element: UMLClassifier;
  fillColor?: string;
  children?: React.ReactNode;
}
