import type {
  AgentResponse,
  AssetSearchResponse,
  BioRenderAuthStatus,
  FigureAsset,
  FigureBlueprint,
  FigureProject,
  FigureVersionSummary,
} from "@medfigure/shared";

const BASE_URL =
  import.meta.env.VITE_AGENT_SERVER_URL ?? "http://127.0.0.1:8000";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...init?.headers },
    ...init,
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `请求失败 (${response.status})`);
  }
  return response.json() as Promise<T>;
}

export const api = {
  health: () => request<{ status: string; service: string }>("/health"),
  listProjects: () => request<FigureProject[]>("/api/projects"),
  createProject: (name: string) =>
    request<FigureProject>("/api/projects", {
      method: "POST",
      body: JSON.stringify({ name }),
    }),
  generateBlueprint: (projectId: string, requirement: string) =>
    request<AgentResponse<FigureBlueprint>>(
      `/api/projects/${projectId}/blueprint`,
      {
        method: "POST",
        body: JSON.stringify({ requirement }),
      },
    ),
  reviseBlueprint: (
    projectId: string,
    instruction: string,
    targetElementIds: string[],
  ) =>
    request<AgentResponse<FigureBlueprint>>(
      `/api/projects/${projectId}/revisions`,
      {
        method: "POST",
        body: JSON.stringify({ instruction, targetElementIds }),
      },
    ),
  listVersions: (projectId: string) =>
    request<FigureVersionSummary[]>(`/api/projects/${projectId}/versions`),
  restoreVersion: (projectId: string, versionId: string) =>
    request<FigureProject>(
      `/api/projects/${projectId}/versions/${versionId}/restore`,
      { method: "POST" },
    ),
  searchAssets: (projectId: string, elementId: string, query?: string) =>
    request<AssetSearchResponse>(`/api/projects/${projectId}/assets/search`, {
      method: "POST",
      body: JSON.stringify({ elementId, query }),
    }),
  confirmAsset: (
    projectId: string,
    elementId: string,
    asset: FigureAsset,
  ) =>
    request<FigureProject>(`/api/projects/${projectId}/assets/confirm`, {
      method: "POST",
      body: JSON.stringify({ elementId, asset }),
    }),
  biorenderStatus: () =>
    request<BioRenderAuthStatus>("/api/integrations/biorender/status"),
  connectBiorender: () =>
    request<{ authorizationUrl: string }>(
      "/api/integrations/biorender/connect",
      { method: "POST" },
    ),
  disconnectBiorender: () =>
    request<{ connected: boolean }>("/api/integrations/biorender", {
      method: "DELETE",
    }),
};
