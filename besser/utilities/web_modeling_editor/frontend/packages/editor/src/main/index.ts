/**
 * Main entry point for the BESSER Web Modeling Editor package.
 * 
 * This file serves as a "barrel export" that creates a clean, well-organized public API
 * by selectively re-exporting functionality from various internal modules. The goal is to:
 * 
 * - Provide a single, convenient entry point for package consumers
 * - Expose only the necessary public API while keeping internal implementation details private
 * - Maintain type safety through TypeScript type exports
 * - Support backward compatibility through compatibility exports
 * - Allow internal refactoring without breaking the public interface
 */

// Export all type definitions and interfaces used throughout the package
// Provides TypeScript users with access to all data structures and type contracts
export * from './typings';

// Export the main editor component and its related functionality
// This is the primary entry point for users who want to embed the UML editor
export * from './apollon-editor';

// Export compatibility helper functions
// These utilities help with backward compatibility and cross-version support
export * from './compat/helpers';

// Export the diagram bridge service
// Handles communication between different parts of the editor and external integrations
export * from './services/diagram-bridge';

// Export the settings service
// Provides configuration management for standalone applications
export * from './services/settings/settings-service';

// Export the multiplicity helpers used by the ER-notation rendering
// (parseMultiplicity / toERCardinality). Pure functions, safe to import
// from tests and from consumer webapps.
export * from './packages/common/uml-association/multiplicity';

// Export the agent-model normalizer (flat → canonical nested transition shape).
// Pure function, used by the webapp to normalize models that bypass the editor
// (e.g. agentBaseModels snapshots written straight to localStorage).
export { normalizeAgentModel } from './packages/agent-state-diagram/normalize-agent-model';

// Export only the Patch type (not the implementation) for type safety
// Used when working with patching operations in TypeScript
export type { Patch } from './services/patcher';

// Export only the UMLModelCompat type for compatibility purposes
// Provides type definitions for compatibility with different UML model versions
export type { UMLModelCompat } from './compat';

// Export component-diagram token helpers (used by webapp's project.ts for agentic stereotype resolution)
export * from './packages/uml-component-diagram/component-tokens';

// i18n loader for non-English UI labels
export { loadLocale, I18nProvider } from './components/i18n/i18n-provider';

// Locale enum for language selection
export { Locale } from './services/editor/editor-types';

// Port direction enum
export { Direction } from './services/uml-element/uml-element-port';

// Agent state diagram types and helpers
export { AgentElementType, AgentRelationshipType, AgentComponentType } from './packages/agent-state-diagram';
export { normalizeAgentComponents } from './packages/agent-state-diagram/normalize-agent-model';
export { NEW_TRANSITION_PREDEFINED_TYPE } from './packages/agent-state-diagram/agent-state-transition/agent-state-transition';
export {
  AGENT_LLM_PROVIDERS, LEGACY_AGENT_LLM_PROVIDER_ALIASES, ACCEPTED_AGENT_LLM_PROVIDERS,
  NON_CHAT_AGENT_LLM_PROVIDERS, isAcceptedAgentLLMProvider, canonicalizeAgentLLMProvider,
} from './packages/agent-state-diagram/agent-llm/agent-llm';
export type { AgentLLMProviderType, LegacyAgentLLMProviderType } from './packages/agent-state-diagram/agent-llm/agent-llm';

// BPMN types including isSupervisorRole / migrateLegacyRole
export * from './packages/bpmn/bpmn-flow/bpmn-flow-semantics';
export * from './packages/bpmn/bpmn-flow/bpmn-flow-validator';
export * from './packages/bpmn/common/types';
export * from './packages/bpmn/common/governance-dsl';

// User-modeling hidden attributes and personalization spec
export { HIDDEN_USER_MODEL_ATTRIBUTES, isHiddenUserModelAttribute } from './packages/user-modeling/hidden-attributes';
export { HIDDEN_USER_MODEL_CONTAINERS, isHiddenUserModelContainer } from './packages/user-modeling/hidden-containers';
export type {
  UserPersonalizationSpec, UserPresentationSpec, UserModalitySpec, UserContentSpec,
  UserGuiPresentationSpec, UserGuiPersonalizationSpec,
} from './packages/user-modeling/personalization-spec';
export { isUserPersonalizationSpec, isPersonalizationSpecEmpty, PERSONALIZATION_OPTIONS, cleanPersonalizationSpec } from './packages/user-modeling/personalization-spec';

// headless ELK layout helper
export { layoutModel } from './services/layouter/model-layout';

// SVG sanitizer
export { sanitizeSvg } from './utils/sanitize-svg';

// Type-only exports for host-side interface implementations
export type { AgentDiagramLinker } from './components/agent-diagram-linker/AgentDiagramLinkerContext';
export type { ElementPickerProvider, PickableElement } from './components/element-picker/ElementPickerContext';
export type { LineageProvider, ResolvedSource } from './components/lineage/LineageContext';
export type { TraceabilityProvider } from './components/traceability/TraceabilityContext';
