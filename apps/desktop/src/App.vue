<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import type { FigureProject } from "@medfigure/shared";
import { api } from "./api";

const projects = ref<FigureProject[]>([]);
const selectedId = ref("");
const newName = ref("");
const requirement = ref("");
const serverStatus = ref<"checking" | "online" | "offline">("checking");
const busy = ref(false);
const error = ref("");
const trace = ref<string[]>([]);

const selected = computed(
  () => projects.value.find((project) => project.id === selectedId.value) ?? null,
);

async function load(): Promise<void> {
  try {
    const health = await api.health();
    serverStatus.value = health.status === "ok" ? "online" : "offline";
    projects.value = await api.listProjects();
    if (!selectedId.value && projects.value.length) {
      selectedId.value = projects.value[0].id;
      requirement.value = projects.value[0].requirement;
    }
  } catch (cause) {
    serverStatus.value = "offline";
    error.value = cause instanceof Error ? cause.message : "无法连接本地服务";
  }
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
    newName.value = "";
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : "新建项目失败";
  }
}

function selectProject(project: FigureProject): void {
  selectedId.value = project.id;
  requirement.value = project.requirement;
  trace.value = [];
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
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : "生成蓝图失败";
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
            <div
              v-for="element in selected.blueprint.elements"
              :key="element.id"
              class="visual-node"
              :style="{
                left: `${element.x}%`,
                top: `${element.y}%`,
                width: `${element.width}%`,
                height: `${element.height}%`,
              }"
            >
              <b>{{ element.label }}</b>
              <small>{{ element.kind }}</small>
            </div>
          </div>

          <div class="blueprint-details">
            <div>
              <h3>视觉元素</h3>
              <article v-for="element in selected.blueprint.elements" :key="element.id">
                <span class="kind">{{ element.kind }}</span>
                <div>
                  <strong>{{ element.label }}</strong>
                  <p>{{ element.description }}</p>
                  <small v-if="element.assetQuery">Asset query: {{ element.assetQuery }}</small>
                </div>
              </article>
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
            </div>
          </div>
        </section>
      </template>
    </main>
  </div>
</template>
