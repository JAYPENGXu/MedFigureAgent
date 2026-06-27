<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import type {
  FigureAsset,
  FigureProject,
  FigureVersionSummary,
} from "@medfigure/shared";
import { api } from "./api";

const projects = ref<FigureProject[]>([]);
const selectedId = ref("");
const newName = ref("");
const requirement = ref("");
const serverStatus = ref<"checking" | "online" | "offline">("checking");
const busy = ref(false);
const error = ref("");
const trace = ref<string[]>([]);
const revision = ref("");
const selectedElementId = ref("");
const versions = ref<FigureVersionSummary[]>([]);
const assetElementId = ref("");
const assetQuery = ref("");
const assetCandidates = ref<FigureAsset[]>([]);
const assetBusy = ref(false);
const biorenderConnected = ref(false);
const biorenderConnecting = ref(false);

const selected = computed(
  () => projects.value.find((project) => project.id === selectedId.value) ?? null,
);

function elementById(id: string) {
  return selected.value?.blueprint?.elements.find((element) => element.id === id);
}

function connectionColor(style: string): string {
  if (style === "inhibition") return "#B85C57";
  if (style === "transport") return "#4679A8";
  if (style === "association") return "#7A6A9D";
  return "#43866E";
}

async function loadVersions(): Promise<void> {
  versions.value = selectedId.value
    ? await api.listVersions(selectedId.value)
    : [];
}

async function load(): Promise<void> {
  try {
    const health = await api.health();
    serverStatus.value = health.status === "ok" ? "online" : "offline";
    const integration = await api.biorenderStatus();
    biorenderConnected.value = integration.connected;
    projects.value = await api.listProjects();
    if (!selectedId.value && projects.value.length) {
      selectedId.value = projects.value[0].id;
      requirement.value = projects.value[0].requirement;
    }
    if (selectedId.value) await loadVersions();
  } catch (cause) {
    serverStatus.value = "offline";
    error.value = cause instanceof Error ? cause.message : "无法连接本地服务";
  }
}

async function connectBiorender(): Promise<void> {
  biorenderConnecting.value = true;
  error.value = "";
  try {
    const result = await api.connectBiorender();
    window.open(result.authorizationUrl, "_blank", "noopener");
    for (let attempt = 0; attempt < 90; attempt += 1) {
      await new Promise((resolve) => window.setTimeout(resolve, 2000));
      const status = await api.biorenderStatus();
      if (status.connected) {
        biorenderConnected.value = true;
        return;
      }
      if (status.error && !status.authenticating) {
        throw new Error(status.error);
      }
    }
    throw new Error("BioRender 授权等待超时，请重试");
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : "BioRender 连接失败";
  } finally {
    biorenderConnecting.value = false;
  }
}

async function disconnectBiorender(): Promise<void> {
  await api.disconnectBiorender();
  biorenderConnected.value = false;
}

async function createProject(): Promise<void> {
  const name = newName.value.trim();
  if (!name) return;
  error.value = "";
  try {
    const project = await api.createProject(name);
    projects.value.unshift(project);
    selectedId.value = project.id;
    requirement.value = "";
    trace.value = [];
    versions.value = [];
    newName.value = "";
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : "新建项目失败";
  }
}

async function selectProject(project: FigureProject): Promise<void> {
  selectedId.value = project.id;
  requirement.value = project.requirement;
  trace.value = [];
  selectedElementId.value = "";
  assetCandidates.value = [];
  await loadVersions();
}

async function generate(): Promise<void> {
  if (!selected.value || !requirement.value.trim()) return;
  busy.value = true;
  error.value = "";
  try {
    const response = await api.generateBlueprint(
      selected.value.id,
      requirement.value.trim(),
    );
    trace.value = response.agentTrace;
    await load();
    selectedId.value = selected.value?.id ?? selectedId.value;
    await loadVersions();
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : "生成蓝图失败";
  } finally {
    busy.value = false;
  }
}

async function revise(): Promise<void> {
  if (!selected.value?.blueprint || !revision.value.trim()) return;
  busy.value = true;
  error.value = "";
  try {
    const response = await api.reviseBlueprint(
      selected.value.id,
      revision.value.trim(),
      selectedElementId.value ? [selectedElementId.value] : [],
    );
    trace.value = response.agentTrace;
    revision.value = "";
    await load();
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : "修改蓝图失败";
  } finally {
    busy.value = false;
  }
}

async function searchAssets(elementId: string, query?: string): Promise<void> {
  if (!selected.value) return;
  assetBusy.value = true;
  error.value = "";
  assetElementId.value = elementId;
  assetQuery.value = query ?? "";
  try {
    const result = await api.searchAssets(
      selected.value.id,
      elementId,
      assetQuery.value || undefined,
    );
    assetQuery.value = result.query;
    assetCandidates.value = result.candidates;
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : "资产搜索失败";
  } finally {
    assetBusy.value = false;
  }
}

async function confirmAsset(asset: FigureAsset): Promise<void> {
  if (!selected.value || !assetElementId.value) return;
  assetBusy.value = true;
  try {
    await api.confirmAsset(selected.value.id, assetElementId.value, asset);
    assetCandidates.value = [];
    assetElementId.value = "";
    await load();
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : "确认资产失败";
  } finally {
    assetBusy.value = false;
  }
}

async function restoreVersion(version: FigureVersionSummary): Promise<void> {
  if (!selected.value) return;
  busy.value = true;
  error.value = "";
  try {
    await api.restoreVersion(selected.value.id, version.id);
    await load();
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : "恢复版本失败";
  } finally {
    busy.value = false;
  }
}

onMounted(load);
</script>

<template>
  <div class="app-shell">
    <aside class="sidebar">
      <div class="brand">
        <div class="brand-mark">M</div>
        <div>
          <strong>MedFigure</strong>
          <span>医学示意图 Agent</span>
        </div>
      </div>

      <form class="new-project" @submit.prevent="createProject">
        <input v-model="newName" aria-label="项目名称" placeholder="输入新项目名称" />
        <button type="submit" :disabled="!newName.trim()">新建</button>
      </form>

      <div class="project-label">FIGURE PROJECTS</div>
      <nav class="project-list">
        <button
          v-for="project in projects"
          :key="project.id"
          class="project-item"
          :class="{ active: project.id === selectedId }"
          @click="selectProject(project)"
        >
          <span class="project-dot"></span>
          <span>
            <strong>{{ project.name }}</strong>
            <small>{{ project.status === "blueprint_ready" ? "蓝图已生成" : "草稿" }}</small>
          </span>
        </button>
        <p v-if="!projects.length" class="empty-list">还没有项目，先新建一个。</p>
      </nav>

      <div class="server-state" :class="serverStatus">
        <span></span>
        Agent Server {{ serverStatus }}
      </div>
      <div class="integration-state">
        <div>
          <span :class="{ connected: biorenderConnected }"></span>
          BioRender {{ biorenderConnected ? "已连接" : "未连接" }}
        </div>
        <button
          v-if="!biorenderConnected"
          :disabled="biorenderConnecting || serverStatus !== 'online'"
          @click="connectBiorender"
        >
          {{ biorenderConnecting ? "等待授权…" : "连接" }}
        </button>
        <button v-else @click="disconnectBiorender">断开</button>
      </div>
    </aside>

    <main>
      <header>
        <div>
          <p class="eyebrow">FIGURE WORKSPACE</p>
          <h1>{{ selected?.name ?? "欢迎使用 MedFigure Agent" }}</h1>
        </div>
        <div v-if="selected" class="save-state">● 已保存至本地</div>
      </header>

      <section v-if="!selected" class="welcome card">
        <div class="welcome-icon">✦</div>
        <h2>从一个 Figure Project 开始</h2>
        <p>在左侧输入项目名称。我们会把医学图示需求整理为结构化 Figure Blueprint。</p>
      </section>

      <template v-else>
        <section class="prompt-card card">
          <label for="requirement">描述你的医学图示需求</label>
          <textarea
            id="requirement"
            v-model="requirement"
            rows="5"
            placeholder="例如：绘制肿瘤微环境中，肿瘤细胞通过 PD-L1 抑制 CD8+ T 细胞的机制示意图……"
          ></textarea>
          <div class="prompt-footer">
            <span>当前阶段生成可编辑的 mock 蓝图结构</span>
            <button :disabled="busy || !requirement.trim()" @click="generate">
              {{ busy ? "正在规划…" : "生成 Figure Blueprint" }}
            </button>
          </div>
        </section>

        <div v-if="error" class="error-banner">{{ error }}</div>

        <section v-if="selected.blueprint" class="blueprint card">
          <div class="section-heading">
            <div>
              <p class="eyebrow">MOCK BLUEPRINT</p>
              <h2>{{ selected.blueprint.title }}</h2>
            </div>
            <span>{{ selected.blueprint.canvas.width }} × {{ selected.blueprint.canvas.height }}</span>
          </div>
          <p class="summary">{{ selected.blueprint.summary }}</p>

          <div class="canvas-preview">
            <svg
              class="connection-layer"
              viewBox="0 0 100 100"
              preserveAspectRatio="none"
              aria-label="蓝图关系连线"
            >
              <defs>
                <marker
                  id="arrowhead"
                  markerWidth="5"
                  markerHeight="5"
                  refX="4"
                  refY="2.5"
                  orient="auto"
                >
                  <path d="M0,0 L5,2.5 L0,5 Z" fill="context-stroke" />
                </marker>
                <marker
                  id="inhibition"
                  markerWidth="5"
                  markerHeight="8"
                  refX="2"
                  refY="4"
                  orient="auto"
                >
                  <path d="M2,0 L2,8" stroke="context-stroke" stroke-width="1.5" />
                </marker>
              </defs>
              <g
                v-for="connection in selected.blueprint.connections"
                :key="`${connection.sourceId}-${connection.targetId}`"
              >
                <line
                  v-if="elementById(connection.sourceId) && elementById(connection.targetId)"
                  :x1="elementById(connection.sourceId)!.x"
                  :y1="elementById(connection.sourceId)!.y"
                  :x2="elementById(connection.targetId)!.x"
                  :y2="elementById(connection.targetId)!.y"
                  :stroke="connectionColor(connection.style)"
                  :marker-end="connection.style === 'inhibition' ? 'url(#inhibition)' : 'url(#arrowhead)'"
                  vector-effect="non-scaling-stroke"
                />
                <text
                  v-if="connection.label && elementById(connection.sourceId) && elementById(connection.targetId)"
                  :x="(elementById(connection.sourceId)!.x + elementById(connection.targetId)!.x) / 2"
                  :y="(elementById(connection.sourceId)!.y + elementById(connection.targetId)!.y) / 2 - 3"
                >
                  {{ connection.label }}
                </text>
              </g>
            </svg>
            <div
              v-for="element in selected.blueprint.elements"
              :key="element.id"
              class="visual-node"
              :class="{ selected: element.id === selectedElementId }"
              :style="{
                left: `${element.x}%`,
                top: `${element.y}%`,
                width: `${element.width}%`,
                height: `${element.height}%`,
                backgroundColor: String(element.style.fill ?? '#DAF0E6'),
                borderColor: String(element.style.stroke ?? '#89B9A6'),
              }"
              @click="selectedElementId = element.id"
            >
              <b>{{ element.label }}</b>
              <small>{{ element.kind }}</small>
            </div>
          </div>

          <section class="revision-panel">
            <div>
              <h3>自然语言局部修改</h3>
              <p>
                {{
                  selectedElementId
                    ? `已选中：${elementById(selectedElementId)?.label}`
                    : "未选择元素，将对整体蓝图应用指令"
                }}
              </p>
            </div>
            <div class="revision-form">
              <input
                v-model="revision"
                placeholder="例如：放大选中细胞并改为蓝色"
                @keyup.enter="revise"
              />
              <button :disabled="busy || !revision.trim()" @click="revise">
                {{ busy ? "修改中…" : "应用并保存版本" }}
              </button>
            </div>
          </section>

          <div class="blueprint-details">
            <div>
              <h3>视觉元素</h3>
              <article v-for="element in selected.blueprint.elements" :key="element.id">
                <span class="kind">{{ element.kind }}</span>
                <div>
                  <strong>{{ element.label }}</strong>
                  <p>{{ element.description }}</p>
                  <small v-if="element.assetQuery">Asset query: {{ element.assetQuery }}</small>
                  <small v-if="element.selectedAsset" class="selected-asset">
                    已确认：{{ element.selectedAsset.name }}
                  </small>
                  <button
                    class="asset-search-button"
                    :disabled="assetBusy"
                    @click="searchAssets(element.id, element.assetQuery)"
                  >
                    搜索 BioRender 资产
                  </button>
                </div>
              </article>
              <div v-if="assetCandidates.length" class="asset-candidates">
                <div class="asset-search-row">
                  <input v-model="assetQuery" @keyup.enter="searchAssets(assetElementId, assetQuery)" />
                  <button @click="searchAssets(assetElementId, assetQuery)">重新搜索</button>
                </div>
                <article v-for="asset in assetCandidates" :key="asset.id">
                  <div>
                    <strong>{{ asset.name }}</strong>
                    <small>
                      {{ asset.source === "biorender" ? "BioRender" : "离线候选" }}
                    </small>
                  </div>
                  <button @click="confirmAsset(asset)">确认使用</button>
                </article>
              </div>
            </div>
            <div>
              <h3>布局说明</h3>
              <ul>
                <li v-for="note in selected.blueprint.layoutNotes" :key="note">{{ note }}</li>
              </ul>
              <h3 v-if="trace.length">Agent Trace</h3>
              <ol v-if="trace.length" class="trace">
                <li v-for="item in trace" :key="item">{{ item }}</li>
              </ol>
              <h3 v-if="versions.length">版本历史</h3>
              <ol v-if="versions.length" class="version-list">
                <li v-for="version in versions" :key="version.id">
                  <strong>v{{ version.versionNumber }}</strong>
                  <span>{{ version.reason }}</span>
                  <button :disabled="busy" @click="restoreVersion(version)">恢复</button>
                </li>
              </ol>
            </div>
          </div>
        </section>
      </template>
    </main>
  </div>
</template>
