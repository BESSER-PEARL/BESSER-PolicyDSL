import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { UMLModel } from '@besser/wme';
import { useAppDispatch, useAppSelector } from '../../../app/store/hooks';
import {
  selectActiveDiagramIndex,
  selectActiveDiagramType,
  selectActiveClassDiagramUserRoleModel,
  selectUserDiagrams,
  updateUserRoleModelThunk,
} from '../../../app/store/workspaceSlice';
import { RoleDefinition, UserDefinition, UserRoleModelData } from '../../../shared/types/project';

interface Props {
  onClose: () => void;
}

const generateId = () =>
  typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
    ? crypto.randomUUID()
    : Math.random().toString(36).slice(2);

/** Prefix for IDs of users sourced from a UserDiagram element. */
const UD_PREFIX = 'ud_';

export const UserRolesPanel: React.FC<Props> = ({ onClose }) => {
  const dispatch = useAppDispatch();
  const diagramType = useAppSelector(selectActiveDiagramType);
  const diagramIndex = useAppSelector(selectActiveDiagramIndex);
  const savedModel = useAppSelector(selectActiveClassDiagramUserRoleModel);
  const userDiagrams = useAppSelector(selectUserDiagrams);

  const [roles, setRoles] = useState<RoleDefinition[]>(savedModel?.roles ?? []);
  const [users, setUsers] = useState<UserDefinition[]>(savedModel?.users ?? []);
  const [newRoleName, setNewRoleName] = useState('');
  const [newUserName, setNewUserName] = useState('');
  const [newUserEmail, setNewUserEmail] = useState('');
  const [roleInputFocused, setRoleInputFocused] = useState(false);
  const roleInputRef = useRef<HTMLInputElement>(null);

  // Track whether we've done the initial sync to avoid overwriting saved role assignments
  const initialSyncDone = useRef(false);

  const save = useCallback(
    (nextRoles: RoleDefinition[], nextUsers: UserDefinition[]) => {
      const model: UserRoleModelData = { roles: nextRoles, users: nextUsers };
      dispatch(updateUserRoleModelThunk({ diagramType, diagramIndex, userRoleModel: model }));
    },
    [dispatch, diagramType, diagramIndex],
  );

  // Derive the list of users from all UserDiagram elements (type === 'UserModelName').
  // Each element's editor ID is prefixed with UD_PREFIX to avoid collisions with manual users.
  const diagramDerivedUsers = useMemo((): UserDefinition[] => {
    const result: UserDefinition[] = [];
    for (const diagram of userDiagrams) {
      const model = diagram.model as UMLModel | undefined;
      if (!model?.elements) continue;
      for (const [elemId, element] of Object.entries(model.elements)) {
        if ((element as any).type === 'UserModelName' && ((element as any).name || (element as any).className)) {
          // Match the diagram render priority: displayLabel > className > name
          const displayName: string =
            (element as any).displayLabel || (element as any).className || (element as any).name || '';
          result.push({
            id: `${UD_PREFIX}${elemId}`,
            name: displayName,
            fromUserDiagram: true,
            roleIds: [],
          });
        }
      }
    }
    return result;
  }, [userDiagrams]);

  // Sync UserDiagram-sourced users into the local users list.
  // - Diagram users not yet in list → added with empty roleIds.
  // - Diagram users already in list → preserved with their existing roleIds.
  // - Diagram users removed from diagram → dropped from list.
  // - Manually added users are never touched.
  useEffect(() => {
    setUsers((prev) => {
      const manualUsers = prev.filter((u) => !u.fromUserDiagram);
      const syncedDiagramUsers = diagramDerivedUsers.map((du) => {
        const existing = prev.find((u) => u.id === du.id);
        return existing ? { ...existing } : du;
      });
      const merged = [...manualUsers, ...syncedDiagramUsers];

      // Skip save on first mount if nothing changed (avoids a redundant write)
      const changed = JSON.stringify(merged) !== JSON.stringify(prev);
      if (changed || !initialSyncDone.current) {
        initialSyncDone.current = true;
        if (changed) {
          // Persist the sync result so role assignments are preserved on reload
          const currentRoles = roles;
          dispatch(
            updateUserRoleModelThunk({
              diagramType,
              diagramIndex,
              userRoleModel: { roles: currentRoles, users: merged },
            }),
          );
        }
      }
      return merged;
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [diagramDerivedUsers]);

  // ── Role handlers ──────────────────────────────────────────────────────────

  const handleAddRole = () => {
    const name = newRoleName.trim();
    if (!name || roles.some((r) => r.name === name)) return;
    const next = [...roles, { id: generateId(), name }];
    setRoles(next);
    setNewRoleName('');
    save(next, users);
  };

  const handleRemoveRole = (id: string) => {
    const next = roles.filter((r) => r.id !== id);
    const nextUsers = users.map((u) => ({ ...u, roleIds: u.roleIds.filter((rid) => rid !== id) }));
    setRoles(next);
    setUsers(nextUsers);
    save(next, nextUsers);
  };

  // ── Manual-user handlers ───────────────────────────────────────────────────

  const handleAddUser = () => {
    const name = newUserName.trim();
    if (!name) return;
    const next = [
      ...users,
      { id: generateId(), name, email: newUserEmail.trim() || undefined, roleIds: [] },
    ];
    setUsers(next);
    setNewUserName('');
    setNewUserEmail('');
    save(roles, next);
  };

  const handleRemoveUser = (id: string) => {
    const next = users.filter((u) => u.id !== id);
    setUsers(next);
    save(roles, next);
  };

  const handleToggleRole = (userId: string, roleId: string) => {
    const next = users.map((u) => {
      if (u.id !== userId) return u;
      const has = u.roleIds.includes(roleId);
      return { ...u, roleIds: has ? u.roleIds.filter((r) => r !== roleId) : [...u.roleIds, roleId] };
    });
    setUsers(next);
    save(roles, next);
  };

  // ── Derived display lists ──────────────────────────────────────────────────

  const linkedUsers = users.filter((u) => u.fromUserDiagram);
  const manualUsers = users.filter((u) => !u.fromUserDiagram);

  // Suggestions for the role-name input: all user names not already used as a role,
  // filtered by whatever has been typed so far.
  const roleSuggestions = useMemo(() => {
    const existingRoleNames = new Set(roles.map((r) => r.name.toLowerCase()));
    const query = newRoleName.trim().toLowerCase();
    return users
      .map((u) => u.name)
      .filter((name) => name && !existingRoleNames.has(name.toLowerCase()))
      .filter((name) => !query || name.toLowerCase().includes(query));
  }, [users, roles, newRoleName]);

  // ── Render ─────────────────────────────────────────────────────────────────

  return (
    <div
      className="flex flex-col bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-700 rounded-lg shadow-xl"
      style={{ width: 480, maxHeight: '80vh', overflow: 'hidden', display: 'flex', flexDirection: 'column' }}
    >
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-gray-200 dark:border-gray-700">
        <div>
          <h2 className="text-sm font-semibold text-gray-900 dark:text-gray-100">Users &amp; Roles</h2>
          <p className="text-xs text-gray-500 dark:text-gray-400 mt-0.5">
            Define roles and assign users. Roles appear in the access-control panel.
          </p>
        </div>
        <button
          onClick={onClose}
          className="text-gray-400 hover:text-gray-600 dark:hover:text-gray-300 text-lg leading-none px-1"
          aria-label="Close"
        >
          ✕
        </button>
      </div>

      <div className="overflow-y-auto flex-1 px-4 py-3 space-y-5">

        {/* ── Roles ─────────────────────────────────────────────────────── */}
        <section>
          <h3 className="text-xs font-semibold uppercase tracking-wide text-gray-500 dark:text-gray-400 mb-2">
            Roles
          </h3>

          {roles.length === 0 && (
            <p className="text-xs text-gray-400 dark:text-gray-500 mb-2">No roles defined yet.</p>
          )}

          <ul className="space-y-1 mb-2">
            {roles.map((role) => (
              <li
                key={role.id}
                className="flex items-center justify-between bg-blue-50 dark:bg-blue-900/20 rounded px-3 py-1.5"
              >
                <span className="text-sm font-medium text-blue-800 dark:text-blue-300">{role.name}</span>
                <button
                  onClick={() => handleRemoveRole(role.id)}
                  className="text-xs text-red-400 hover:text-red-600 dark:hover:text-red-300 ml-2"
                  title="Remove role"
                >
                  ✕
                </button>
              </li>
            ))}
          </ul>

          <div className="flex gap-2">
            <div className="relative flex-1">
              <input
                ref={roleInputRef}
                type="text"
                value={newRoleName}
                onChange={(e) => setNewRoleName(e.target.value)}
                onFocus={() => setRoleInputFocused(true)}
                onBlur={() => setTimeout(() => setRoleInputFocused(false), 150)}
                onKeyDown={(e) => e.key === 'Enter' && handleAddRole()}
                placeholder="Role name or select a user…"
                className="w-full text-xs border border-gray-300 dark:border-gray-600 rounded px-2 py-1.5 bg-white dark:bg-gray-800 text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-1 focus:ring-blue-500"
              />
              {roleInputFocused && roleSuggestions.length > 0 && (
                <ul className="absolute z-50 left-0 right-0 top-full mt-0.5 bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-600 rounded shadow-lg max-h-40 overflow-y-auto">
                  {roleSuggestions.map((name) => (
                    <li
                      key={name}
                      onMouseDown={() => {
                        setNewRoleName(name);
                        roleInputRef.current?.focus();
                      }}
                      className="flex items-center gap-1.5 px-3 py-1.5 text-xs text-gray-800 dark:text-gray-200 hover:bg-blue-50 dark:hover:bg-blue-900/30 cursor-pointer"
                    >
                      <span className="text-indigo-400">👤</span>
                      {name}
                    </li>
                  ))}
                </ul>
              )}
            </div>
            <button
              onClick={handleAddRole}
              disabled={!newRoleName.trim()}
              className="text-xs bg-blue-600 hover:bg-blue-700 disabled:opacity-40 text-white rounded px-3 py-1.5 font-medium"
            >
              Add Role
            </button>
          </div>
        </section>

        {/* ── Users from User Diagram ───────────────────────────────────── */}
        {linkedUsers.length > 0 && (
          <section>
            <h3 className="text-xs font-semibold uppercase tracking-wide text-gray-500 dark:text-gray-400 mb-1">
              Users from User Diagram
            </h3>
            <p className="text-xs text-gray-400 dark:text-gray-500 mb-2">
              These users are read from your User Diagram. Assign roles by clicking the role badges.
            </p>

            <div className="space-y-2">
              {linkedUsers.map((user) => (
                <div
                  key={user.id}
                  className="border border-indigo-200 dark:border-indigo-700 rounded p-2 bg-indigo-50 dark:bg-indigo-900/20"
                >
                  <div className="flex items-center gap-1.5">
                    <span className="text-xs text-indigo-500 dark:text-indigo-400" title="Linked from User Diagram">
                      🔗
                    </span>
                    <span className="text-sm font-medium text-gray-800 dark:text-gray-200">{user.name}</span>
                  </div>

                  {roles.length > 0 && (
                    <div className="flex flex-wrap gap-1 mt-1.5">
                      {roles.map((role) => {
                        const assigned = user.roleIds.includes(role.id);
                        return (
                          <button
                            key={role.id}
                            onClick={() => handleToggleRole(user.id, role.id)}
                            className={`text-xs rounded-full px-2 py-0.5 border transition-colors ${
                              assigned
                                ? 'bg-blue-600 border-blue-600 text-white'
                                : 'bg-white dark:bg-gray-700 border-gray-300 dark:border-gray-600 text-gray-600 dark:text-gray-300 hover:border-blue-400'
                            }`}
                            title={assigned ? `Remove ${role.name}` : `Assign ${role.name}`}
                          >
                            {role.name}
                          </button>
                        );
                      })}
                    </div>
                  )}

                  {roles.length === 0 && (
                    <p className="text-xs text-gray-400 dark:text-gray-500 mt-1">
                      Add roles above to assign them here.
                    </p>
                  )}
                </div>
              ))}
            </div>
          </section>
        )}

        {/* ── Users added manually ──────────────────────────────────────── */}
        <section>
          <h3 className="text-xs font-semibold uppercase tracking-wide text-gray-500 dark:text-gray-400 mb-2">
            {linkedUsers.length > 0 ? 'Users Added Manually' : 'Users'}
          </h3>

          {manualUsers.length === 0 && (
            <p className="text-xs text-gray-400 dark:text-gray-500 mb-2">
              {linkedUsers.length > 0
                ? 'No manually added users. Add one below or model them in a User Diagram.'
                : 'No users defined yet. Add one below or create a User Diagram to link users automatically.'}
            </p>
          )}

          <div className="space-y-2 mb-2">
            {manualUsers.map((user) => (
              <div
                key={user.id}
                className="border border-gray-200 dark:border-gray-700 rounded p-2 bg-gray-50 dark:bg-gray-800/50"
              >
                <div className="flex items-start justify-between">
                  <div>
                    <span className="text-sm font-medium text-gray-800 dark:text-gray-200">{user.name}</span>
                    {user.email && (
                      <span className="text-xs text-gray-500 dark:text-gray-400 ml-2">{user.email}</span>
                    )}
                  </div>
                  <button
                    onClick={() => handleRemoveUser(user.id)}
                    className="text-xs text-red-400 hover:text-red-600 dark:hover:text-red-300"
                    title="Remove user"
                  >
                    ✕
                  </button>
                </div>

                {roles.length > 0 && (
                  <div className="flex flex-wrap gap-1 mt-1.5">
                    {roles.map((role) => {
                      const assigned = user.roleIds.includes(role.id);
                      return (
                        <button
                          key={role.id}
                          onClick={() => handleToggleRole(user.id, role.id)}
                          className={`text-xs rounded-full px-2 py-0.5 border transition-colors ${
                            assigned
                              ? 'bg-blue-600 border-blue-600 text-white'
                              : 'bg-white dark:bg-gray-700 border-gray-300 dark:border-gray-600 text-gray-600 dark:text-gray-300 hover:border-blue-400'
                          }`}
                          title={assigned ? `Remove ${role.name}` : `Assign ${role.name}`}
                        >
                          {role.name}
                        </button>
                      );
                    })}
                  </div>
                )}
              </div>
            ))}
          </div>

          <div className="flex gap-2">
            <input
              type="text"
              value={newUserName}
              onChange={(e) => setNewUserName(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleAddUser()}
              placeholder="Username"
              className="flex-1 text-xs border border-gray-300 dark:border-gray-600 rounded px-2 py-1.5 bg-white dark:bg-gray-800 text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-1 focus:ring-blue-500"
            />
            <input
              type="email"
              value={newUserEmail}
              onChange={(e) => setNewUserEmail(e.target.value)}
              placeholder="Email (optional)"
              className="flex-1 text-xs border border-gray-300 dark:border-gray-600 rounded px-2 py-1.5 bg-white dark:bg-gray-800 text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-1 focus:ring-blue-500"
            />
            <button
              onClick={handleAddUser}
              disabled={!newUserName.trim()}
              className="text-xs bg-green-600 hover:bg-green-700 disabled:opacity-40 text-white rounded px-3 py-1.5 font-medium"
            >
              Add User
            </button>
          </div>
        </section>
      </div>

      <div className="px-4 py-2 border-t border-gray-200 dark:border-gray-700 text-xs text-gray-500 dark:text-gray-400 bg-gray-50 dark:bg-gray-800/50 rounded-b-lg">
        {roles.length} role{roles.length !== 1 ? 's' : ''} · {users.length} user{users.length !== 1 ? 's' : ''}
        {linkedUsers.length > 0 && (
          <span className="ml-1">({linkedUsers.length} 🔗 from User Diagram)</span>
        )}
        {' '}· Changes save automatically
      </div>
    </div>
  );
};
