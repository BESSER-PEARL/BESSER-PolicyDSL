import React from 'react';

export interface AgentDiagramLinker {
  onAgentDiagramLink?: (classDiagramId: string, agentDiagramId: string) => void;
}

const AgentDiagramLinkerContext = React.createContext<AgentDiagramLinker | null>(null);
export default AgentDiagramLinkerContext;
