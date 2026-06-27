import type {
  AgentResponse,
  FigureBlueprint,
  FigureProject,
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
};
