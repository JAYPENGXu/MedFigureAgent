export type ProjectStatus = "draft" | "blueprint_ready" | "archived";
export type ElementKind =
  | "cell"
  | "molecule"
  | "protein"
  | "organ"
  | "arrow"
  | "label"
  | "container"
  | "custom";

export interface FigureCanvas {
  width: number;
  height: number;
  backgroundColor: string;
  orientation: "landscape" | "portrait" | "square";
  gridEnabled: boolean;
}

export interface FigureAsset {
  id: string;
  name: string;
  source: "biorender" | "fallback";
  assetType: string;
  previewUrl?: string | null;
  externalUrl?: string | null;
  query: string;
}

export interface VisualElement {
  id: string;
  kind: ElementKind;
  label: string;
  description: string;
  x: number;
  y: number;
  width: number;
  height: number;
  style: Record<string, string | number | boolean>;
  assetQuery?: string;
  selectedAsset?: FigureAsset | null;
  children: string[];
}

export interface FigureBlueprint {
  id: string;
  title: string;
  summary: string;
  canvas: FigureCanvas;
  elements: VisualElement[];
  connections: Array<{
    sourceId: string;
    targetId: string;
    label?: string;
    style: "activation" | "inhibition" | "transport" | "association";
  }>;
  legend: string[];
  layoutNotes: string[];
  createdAt: string;
}

export interface FigureProject {
  id: string;
  name: string;
  requirement: string;
  status: ProjectStatus;
  blueprint: FigureBlueprint | null;
  createdAt: string;
  updatedAt: string;
}

export interface EditInstruction {
  projectId: string;
  instruction: string;
  targetElementIds: string[];
}

export interface AgentResponse<T = FigureBlueprint> {
  success: boolean;
  message: string;
  data: T | null;
  agentTrace: string[];
}

export interface CreateProjectRequest {
  name: string;
}

export interface GenerateBlueprintRequest {
  requirement: string;
}

export interface FigureVersionSummary {
  id: string;
  projectId: string;
  versionNumber: number;
  reason: string;
  createdAt: string;
}

export interface RevisionRequest {
  instruction: string;
  targetElementIds: string[];
}

export interface AssetSearchResponse {
  elementId: string;
  query: string;
  candidates: FigureAsset[];
}

export interface BioRenderAuthStatus {
  connected: boolean;
  authenticating: boolean;
  error?: string | null;
}
