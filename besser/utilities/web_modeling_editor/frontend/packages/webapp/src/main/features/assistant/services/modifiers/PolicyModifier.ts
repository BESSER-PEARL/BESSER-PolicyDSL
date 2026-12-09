/**
 * PolicyModifier — handles access-control policy actions from the bot server.
 *
 * Supported actions:
 *   add_policy_rule      — set ALLOW/DENY permissions for a role on a class
 *   remove_policy_rule   — clear all permissions for a role on a class
 *   add_role             — add a new role to userRoleModel
 *   assign_user_to_role  — assign an existing user to an existing role
 */

import type { DiagramModifier, DiagramType, ModelModification } from './base';
import type { BESSERModel } from '../UMLModelingService';
import type { AppDispatch } from '../../../../app/store/store';
import { updateUserRoleModelThunk } from '../../../../app/store/workspaceSlice';
import type { UserRoleModelData } from '../../../../shared/types/project';

const POLICY_ACTIONS = new Set([
  'add_policy_rule',
  'remove_policy_rule',
  'add_role',
  'add_user',
  'assign_user_to_role',
]);

/** Mapping from bot-facing permission strings to the editor's ClassPolicyRule keys. */
const PERM_MAP: Record<string, 'view' | 'create' | 'edit' | 'delete'> = {
  READ: 'view',
  CREATE: 'create',
  UPDATE: 'edit',
  DELETE: 'delete',
};

export class PolicyModifier implements DiagramModifier {
  private dispatch: AppDispatch | null = null;
  private diagramType: string = 'ClassDiagram';
  private diagramIndex: number = 0;
  private userRoleModelGetter: (() => UserRoleModelData | undefined) | null = null;

  /**
   * In-memory accumulator for userRoleModel mutations within a single batch.
   * Multiple actions (add_user, add_role, assign_user_to_role) may arrive in
   * the same batch. Each reads this buffer (seeded from Redux on first use)
   * and writes back to it, so changes don't overwrite each other. A deferred
   * microtask flushes the final state to Redux once after all synchronous
   * modifications in the batch have run.
   */
  private _pendingUserRoleModel: UserRoleModelData | null = null;
  private _flushScheduled = false;

  getDiagramType(): DiagramType {
    return 'ClassDiagram';
  }

  /**
   * Wire up Redux dispatch and state access after construction.
   * Called by the registration site before any modification is applied.
   */
  configure(
    dispatch: AppDispatch,
    diagramType: string,
    diagramIndex: number,
    userRoleModelGetter: () => UserRoleModelData | undefined,
  ) {
    this.dispatch = dispatch;
    this.diagramType = diagramType;
    this.diagramIndex = diagramIndex;
    this.userRoleModelGetter = userRoleModelGetter;
  }

  canHandle(action: string): boolean {
    return POLICY_ACTIONS.has(action);
  }

  applyModification(model: BESSERModel, modification: ModelModification): BESSERModel {
    switch (modification.action) {
      case 'add_policy_rule':
        return this.addPolicyRule(model, modification);
      case 'remove_policy_rule':
        return this.removePolicyRule(model, modification);
      case 'add_role':
        this.addRole(modification);
        return model;
      case 'add_user':
        this.addUser(modification);
        return model;
      case 'assign_user_to_role':
        this.assignUserToRole(modification);
        return model;
      default:
        console.warn(`[PolicyModifier] Unknown action: ${modification.action}`);
        return model;
    }
  }

  // ------------------------------------------------------------------ //
  //  Diagram-model mutations (policies live on each UMLClassifier)      //
  // ------------------------------------------------------------------ //

  private addPolicyRule(model: BESSERModel, mod: ModelModification): BESSERModel {
    const { role, resourceClass, permissions, effect, fields } = mod.changes ?? {};
    if (!role || !resourceClass) {
      console.warn('[PolicyModifier] add_policy_rule: missing role or resourceClass', mod.changes);
      return model;
    }

    const normalizedEffect = (effect ?? 'ALLOW').toUpperCase();
    const permList: string[] = Array.isArray(permissions) ? permissions : [];
    const fieldList: string[] | undefined = Array.isArray(fields) && fields.length > 0 ? fields : undefined;

    // Find the target element by className (case-insensitive)
    const updatedElements = { ...model.elements };
    let found = false;

    for (const [id, el] of Object.entries(updatedElements)) {
      if (el.name?.toLowerCase() === resourceClass.toLowerCase()) {
        const existingPolicies = el.policies ?? { rules: {} };
        const existingRules = existingPolicies.rules ?? {};
        const existingRule = existingRules[role] ?? {};

        const newRule: Record<string, any> = { ...existingRule };
        const effectValue: 'allow' | 'deny' = normalizedEffect === 'DENY' ? 'deny' : 'allow';

        if (permList.length === 0) {
          // No permissions specified → apply effect to all CRUD actions
          newRule['view'] = effectValue;
          newRule['create'] = effectValue;
          newRule['edit'] = effectValue;
          newRule['delete'] = effectValue;
        } else {
          for (const perm of permList) {
            const key = PERM_MAP[perm.toUpperCase()];
            if (key) {
              newRule[key] = effectValue;
            }
          }
        }

        // Apply field-level restriction when the user named specific attributes
        if (fieldList) {
          newRule['fields'] = fieldList;
        }

        updatedElements[id] = {
          ...el,
          policies: {
            ...existingPolicies,
            rules: { ...existingRules, [role]: newRule },
          },
        };
        found = true;
        break;
      }
    }

    if (!found) {
      console.warn(`[PolicyModifier] add_policy_rule: class "${resourceClass}" not found in model`);
    }

    return { ...model, elements: updatedElements };
  }

  private removePolicyRule(model: BESSERModel, mod: ModelModification): BESSERModel {
    const { role, resourceClass } = mod.changes ?? {};
    if (!role || !resourceClass) {
      console.warn('[PolicyModifier] remove_policy_rule: missing role or resourceClass', mod.changes);
      return model;
    }

    const updatedElements = { ...model.elements };
    for (const [id, el] of Object.entries(updatedElements)) {
      if (el.name?.toLowerCase() === resourceClass.toLowerCase()) {
        const rules = { ...(el.policies?.rules ?? {}) };
        delete rules[role];
        updatedElements[id] = {
          ...el,
          policies: { ...el.policies, rules },
        };
        break;
      }
    }

    return { ...model, elements: updatedElements };
  }

  // ------------------------------------------------------------------ //
  //  Batch accumulator helpers                                          //
  // ------------------------------------------------------------------ //

  /**
   * Read the in-progress accumulated state (or seed it from Redux on first
   * call within a batch). All mutations in the same synchronous batch share
   * this buffer so they build on each other instead of racing.
   */
  private _getCurrent(): UserRoleModelData {
    if (!this._pendingUserRoleModel) {
      this._pendingUserRoleModel = this.userRoleModelGetter?.() ?? { roles: [], users: [] };
    }
    return this._pendingUserRoleModel;
  }

  /** Flush the accumulated state to Redux once, after all synchronous mutations. */
  private _scheduleFlush(): void {
    if (this._flushScheduled) return;
    this._flushScheduled = true;
    Promise.resolve().then(() => {
      this._flushScheduled = false;
      const pending = this._pendingUserRoleModel;
      this._pendingUserRoleModel = null;
      if (pending && this.dispatch) {
        this.dispatch(
          updateUserRoleModelThunk({
            diagramType: this.diagramType as any,
            diagramIndex: this.diagramIndex,
            userRoleModel: pending,
          }),
        );
      }
    });
  }

  // ------------------------------------------------------------------ //
  //  Redux mutations (roles / user assignments live in userRoleModel)   //
  // ------------------------------------------------------------------ //

  private addRole(mod: ModelModification): void {
    const { roleName } = mod.changes ?? {};
    if (!roleName) {
      console.warn('[PolicyModifier] add_role: missing roleName', mod.changes);
      return;
    }
    if (!this.dispatch || !this.userRoleModelGetter) return;

    const current = this._getCurrent();
    const alreadyExists = current.roles.some(
      (r) => r.name.toLowerCase() === roleName.toLowerCase(),
    );
    if (alreadyExists) return;

    const newRole = { id: `role-${Date.now()}-${Math.random().toString(36).slice(2)}`, name: roleName };
    this._pendingUserRoleModel = { ...current, roles: [...current.roles, newRole] };
    this._scheduleFlush();
  }

  private addUser(mod: ModelModification): void {
    const { username } = mod.changes ?? {};
    if (!username) {
      console.warn('[PolicyModifier] add_user: missing username', mod.changes);
      return;
    }
    if (!this.dispatch || !this.userRoleModelGetter) return;

    const current = this._getCurrent();
    const alreadyExists = current.users.some(
      (u) => u.name.toLowerCase() === username.toLowerCase(),
    );
    if (alreadyExists) return;

    const newUser = { id: `user-${Date.now()}-${Math.random().toString(36).slice(2)}`, name: username, roleIds: [] };
    this._pendingUserRoleModel = { ...current, users: [...current.users, newUser] };
    this._scheduleFlush();
  }

  private assignUserToRole(mod: ModelModification): void {
    const { username, role } = mod.changes ?? {};
    if (!username || !role) {
      console.warn('[PolicyModifier] assign_user_to_role: missing username or role', mod.changes);
      return;
    }
    if (!this.dispatch || !this.userRoleModelGetter) return;

    const current = this._getCurrent();
    const targetRole = current.roles.find((r) => r.name.toLowerCase() === role.toLowerCase());
    if (!targetRole) {
      console.warn(`[PolicyModifier] assign_user_to_role: role "${role}" not found in userRoleModel`);
      return;
    }

    const targetUser = current.users.find(
      (u) => u.name.toLowerCase() === username.toLowerCase(),
    );
    if (!targetUser) {
      console.warn(`[PolicyModifier] assign_user_to_role: user "${username}" not found in userRoleModel`);
      return;
    }

    const updatedUsers = current.users.map((u) => {
      if (u.id !== targetUser.id) return u;
      if (u.roleIds.includes(targetRole.id)) return u;
      return { ...u, roleIds: [...u.roleIds, targetRole.id] };
    });

    this._pendingUserRoleModel = { ...current, users: updatedUsers };
    this._scheduleFlush();
  }
}
