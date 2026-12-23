export const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

const TOKEN_KEY = "creatoros_access_token";

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token: string | null): void {
  if (typeof window === "undefined") return;
  try {
    if (token) window.localStorage.setItem(TOKEN_KEY, token);
    else window.localStorage.removeItem(TOKEN_KEY);
  } catch {
    // storage can be blocked; the app then falls back to cookie auth
  }
}

type TokenResponse = { access_token: string; token_type: string };

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getStoredToken();
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(init?.headers || {}),
    },
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || res.statusText);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export const api = {
  login: async (email: string, password: string) => {
    const r = await request<TokenResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    setStoredToken(r.access_token);
    return r;
  },
  // Sign in the desktop app without a form. Backend allows this from this computer only.
  localLogin: async () => {
    const r = await request<TokenResponse>("/auth/local", { method: "POST" });
    setStoredToken(r.access_token);
    return r;
  },
  setup: async (body: { email: string; password: string; full_name?: string }) => {
    const r = await request<TokenResponse>("/auth/setup", {
      method: "POST",
      body: JSON.stringify(body),
    });
    setStoredToken(r.access_token);
    return r;
  },
  setupStatus: () => request<{ needs_setup: boolean }>("/auth/setup/status"),
  me: () => request<{ id: string; email: string; full_name?: string; role: string; is_active: boolean }>("/auth/me"),
  logout: async () => {
    setStoredToken(null);
    return request<{ message: string }>("/auth/logout", { method: "POST" }).catch(() => ({ message: "logged out" }));
  },
  dashboard: () => request<any>("/dashboard/overview"),
  health: () => request<any>("/dashboard/health"),
  projects: {
    list: (params?: { q?: string; status?: string; page?: number; page_size?: number }) => {
      const qs = new URLSearchParams();
      if (params?.q) qs.set("q", params.q);
      if (params?.status) qs.set("status", params.status);
      if (params?.page) qs.set("page", String(params.page));
      if (params?.page_size) qs.set("page_size", String(params.page_size));
      return request<any>(`/projects?${qs.toString()}`);
    },
    create: (body: any) => request<any>("/projects", { method: "POST", body: JSON.stringify(body) }),
    get: (id: string) => request<any>(`/projects/${id}`),
    update: (id: string, body: any) => request<any>(`/projects/${id}`, { method: "PATCH", body: JSON.stringify(body) }),
    delete: (id: string) => request<any>(`/projects/${id}`, { method: "DELETE" }),
  },
  agents: {
    list: () => request<any[]>("/agents"),
    get: (id: string) => request<any>(`/agents/${id}`),
    activate: (id: string) => request<any>(`/agents/${id}/activate`, { method: "POST" }),
    deactivate: (id: string) => request<any>(`/agents/${id}/deactivate`, { method: "POST" }),
    pauseAll: () => request<any>("/agents/pause-all", { method: "POST" }),
    resumeAll: () => request<any>("/agents/resume-all", { method: "POST" }),
    activity: (id: string) => request<any>(`/agents/${id}/activity`),
  },
  tasks: {
    list: (params?: any) => {
      const qs = new URLSearchParams();
      if (params) Object.entries(params).forEach(([k, v]) => { if (v !== undefined && v !== null && v !== "") qs.set(k, String(v)); });
      return request<any>(`/tasks?${qs.toString()}`);
    },
    create: (body: any) => request<any>("/tasks", { method: "POST", body: JSON.stringify(body) }),
    get: (id: string) => request<any>(`/tasks/${id}`),
    cancel: (id: string) => request<any>(`/tasks/${id}/cancel`, { method: "POST" }),
    retry: (id: string) => request<any>(`/tasks/${id}/retry`, { method: "POST" }),
  },
  approvals: {
    list: (status?: string) => request<any>(`/approvals${status ? `?status=${status}` : ""}`),
    create: (body: any) => request<any>("/approvals", { method: "POST", body: JSON.stringify(body) }),
    approve: (id: string) => request<any>(`/approvals/${id}/approve`, { method: "POST" }),
    reject: (id: string) => request<any>(`/approvals/${id}/reject`, { method: "POST" }),
  },
  notifications: {
    list: (params?: any) => {
      const qs = new URLSearchParams();
      if (params) Object.entries(params).forEach(([k, v]) => { if (v !== undefined && v !== null && v !== "") qs.set(k, String(v)); });
      return request<any>(`/notifications?${qs.toString()}`);
    },
    markRead: (id: string) => request<any>(`/notifications/${id}/read`, { method: "POST" }),
    markAllRead: () => request<any>("/notifications/read-all", { method: "POST" }),
  },
  audit: {
    list: (params?: any) => {
      const qs = new URLSearchParams();
      if (params) Object.entries(params).forEach(([k, v]) => { if (v !== undefined && v !== null && v !== "") qs.set(k, String(v)); });
      return request<any>(`/audit-logs?${qs.toString()}`);
    },
  },
  integrations: {
    list: () => request<any[]>("/integrations"),
    create: (body: any) => request<any>("/integrations", { method: "POST", body: JSON.stringify(body) }),
    enable: (id: string) => request<any>(`/integrations/${id}/enable`, { method: "POST" }),
    disable: (id: string) => request<any>(`/integrations/${id}/disable`, { method: "POST" }),
  },
  budget: {
    policies: () => request<any[]>("/budget/policies"),
    createPolicy: (body: any) => request<any>("/budget/policies", { method: "POST", body: JSON.stringify(body) }),
    costs: () => request<any[]>("/budget/costs"),
    addCost: (body: any) => request<any>("/budget/costs", { method: "POST", body: JSON.stringify(body) }),
  },
  settings: {
    list: () => request<any[]>("/settings"),
    upsert: (body: any) => request<any>("/settings", { method: "POST", body: JSON.stringify(body) }),
  },
  manager: {
    instruct: (instruction: string, project_id?: string) =>
      request<any>("/manager/instructions", { method: "POST", body: JSON.stringify({ instruction, project_id }) }),
    research: (topic: string, days?: number) =>
      request<any>("/manager/research", { method: "POST", body: JSON.stringify({ topic, days }) }),
  },
  research: {
    runs: () => request<any>("/research/runs"),
    createRun: (body: any) => request<any>("/research/runs", { method: "POST", body: JSON.stringify(body) }),
    getRun: (id: string) => request<any>(`/research/runs/${id}`),
    githubSearch: (q: string, days?: number) => request<any>(`/research/github/search?q=${encodeURIComponent(q)}&days=${days || 30}`),
    modelsSearch: (q: string) => request<any>(`/research/models/search?q=${encodeURIComponent(q)}`),
    papersSearch: (q: string) => request<any>(`/research/papers/search?q=${encodeURIComponent(q)}`),
    findings: () => request<any>("/research/findings"),
    reports: () => request<any>("/research/reports"),
    sources: () => request<any>("/research/sources"),
    testSource: (id: string) => request<any>(`/research/sources/${id}/test`, { method: "POST" }),
  },
  creator: {
    listProjects: () => request<any>("/creator/projects"),
    createProject: (body: any) => request<any>("/creator/projects", { method: "POST", body: JSON.stringify(body) }),
    getProject: (id: string) => request<any>(`/creator/projects/${id}`),
    createBrief: (id: string, body?: any) => request<any>(`/creator/projects/${id}/brief`, { method: "POST", body: JSON.stringify(body || {}) }),
    getBrief: (id: string) => request<any>(`/creator/projects/${id}/brief`),
    approveBrief: (id: string) => request<any>(`/creator/projects/${id}/brief/approve`, { method: "POST" }),
    generateScript: (id: string, body?: any) => request<any>(`/creator/projects/${id}/scripts/generate`, { method: "POST", body: JSON.stringify(body || {}) }),
    listScripts: (id: string) => request<any>(`/creator/projects/${id}/scripts`),
    generateStoryboard: (id: string) => request<any>(`/creator/projects/${id}/storyboards/generate`, { method: "POST" }),
    listStoryboards: (id: string) => request<any>(`/creator/projects/${id}/storyboards`),
    listModels: () => request<any>("/creator/models"),
    generateScene: (sceneId: string) => request<any>(`/creator/scenes/${sceneId}/generate`, { method: "POST" }),
    listJobs: () => request<any>("/creator/generation-jobs"),
    generateVoiceover: (body: any) => request<any>("/creator/voiceovers/generate", { method: "POST", body: JSON.stringify(body) }),
    music: () => request<any>("/creator/music/generate", { method: "POST" }),
    sfx: () => request<any>("/creator/sound-effects/generate", { method: "POST" }),
    package: (id: string) => request<any>(`/creator/projects/${id}/package`),
  },
  assembly: {
    assemble: (pid: string) => request<any>(`/production/${pid}/assemble-timeline`, { method: "POST" }),
    status: (pid: string) => request<any>(`/production/${pid}/assembly-status`),
    mappings: (pid: string) => request<any>(`/production/${pid}/timeline-mappings`),
    exportProfiles: () => request<any>("/export-profiles"),
    render: (body: any) => request<any>("/render/jobs", { method: "POST", body: JSON.stringify(body) }),
    qa: (jid: string) => request<any>(`/render/${jid}/qa`, { method: "POST" }),
    delivery: (pid: string) => request<any>(`/production/${pid}/delivery-package`, { method: "POST" }),
    variants: (pid: string) => request<any>(`/production/${pid}/variants`),
  },
  provenance: {
    capabilities: () => request<any>("/c2pa/capabilities"),
    signers: () => request<any>("/signers"),
    passport: (id: string) => request<any>(`/passports/${id}`),
    versions: (id: string) => request<any>(`/passports/${id}/versions`),
    lineage: (id: string) => request<any>(`/passports/${id}/lineage`),
    exportPassport: (id: string) => request<any>(`/passports/${id}/export`),
    hash: (id: string, ref: string) => request<any>(`/integrity/assets/${id}/hash`, { method: "POST", body: JSON.stringify({ storage_reference: ref }) }),
    verifyHash: (id: string, ref: string) => request<any>(`/integrity/assets/${id}/verify`, { method: "POST", body: JSON.stringify({ storage_reference: ref }) }),
    inspect: (id: string, ref: string) => request<any>(`/c2pa/assets/${id}/inspect`, { method: "POST", body: JSON.stringify({ storage_reference: ref }) }),
    sign: (id: string, ref: string) => request<any>(`/c2pa/assets/${id}/sign`, { method: "POST", body: JSON.stringify({ storage_reference: ref }) }),
    verify: (id: string, ref: string) => request<any>(`/c2pa/assets/${id}/verify`, { method: "POST", body: JSON.stringify({ storage_reference: ref }) }),
    events: (id: string) => request<any>(`/provenance/assets/${id}/events`),
    verifyChain: (id: string) => request<any>(`/provenance/assets/${id}/verify-chain`),
  },
  production: {
    projects: () => request<any>("/production/projects"),
    createProject: (body: any) => request<any>("/production/projects", { method: "POST", body: JSON.stringify(body) }),
    getProject: (id: string) => request<any>(`/production/projects/${id}`),
    plan: (id: string, body: any) => request<any>(`/production/projects/${id}/plan`, { method: "POST", body: JSON.stringify(body) }),
    scenes: (id: string) => request<any>(`/production/projects/${id}/scenes`),
    compile: (sid: string) => request<any>(`/production/scenes/${sid}/compile`, { method: "POST" }),
    generate: (sid: string, body: any) => request<any>(`/production/scenes/${sid}/generate`, { method: "POST", body: JSON.stringify(body) }),
    voice: (sid: string, body: any) => request<any>(`/production/voice/generate?sid=${sid}`, { method: "POST", body: JSON.stringify(body) }),
    reviews: () => request<any>("/production/reviews"),
    handover: (id: string) => request<any>(`/production/projects/${id}/handover`, { method: "POST" }),
  },
  scripts: {
    createBrief: (body: any) => request<any>("/scripts/briefs", { method: "POST", body: JSON.stringify(body) }),
    listBriefs: () => request<any>("/scripts/briefs"),
    getBrief: (id: string) => request<any>(`/scripts/briefs/${id}`),
    createSource: (body: any) => request<any>("/scripts/sources", { method: "POST", body: JSON.stringify(body) }),
    createClaim: (body: any) => request<any>("/scripts/claims", { method: "POST", body: JSON.stringify(body) }),
    listClaims: (sid: string) => request<any>(`/scripts/${sid}/claims`),
    generate: (sid: string, body: any) => request<any>(`/scripts/${sid}/generate`, { method: "POST", body: JSON.stringify(body) }),
    versions: (sid: string) => request<any>(`/scripts/${sid}/versions`),
    handover: (sid: string) => request<any>(`/scripts/${sid}/storyboard-handover`, { method: "POST" }),
    readiness: (sid: string) => request<any>(`/scripts/${sid}/readiness`),
    factCheck: (sid: string, body: any) => request<any>(`/scripts/${sid}/fact-check`, { method: "POST", body: JSON.stringify(body) }),
    getFactCheck: (sid: string) => request<any>(`/scripts/${sid}/fact-check`),
  },
  ai: {
    dashboard: () => request<any>("/ai/dashboard"),
    models: () => request<any>("/ai/models"),
    createModel: (body: any) => request<any>("/ai/models", { method: "POST", body: JSON.stringify(body) }),
    providers: () => request<any>("/ai/providers"),
    createProvider: (body: any) => request<any>("/ai/providers", { method: "POST", body: JSON.stringify(body) }),
    health: (id: string) => request<any>(`/ai/providers/${id}/health`, { method: "POST" }),
    testConnection: (id: string) => request<any>(`/ai/providers/${id}/test-connection`, { method: "POST" }),
    benchmarks: () => request<any>("/ai/benchmarks"),
    createBenchmark: (body: any) => request<any>("/ai/benchmarks", { method: "POST", body: JSON.stringify(body) }),
    routingProfiles: () => request<any>("/ai/routing/profiles"),
    createRoutingProfile: (body: any) => request<any>("/ai/routing/profiles", { method: "POST", body: JSON.stringify(body) }),
    resolveRouting: (body: any) => request<any>("/ai/routing/resolve", { method: "POST", body: JSON.stringify(body) }),
    routingDecisions: () => request<any>("/ai/routing/decisions"),
    jobs: (body: any) => request<any>("/ai/jobs", { method: "POST", body: JSON.stringify(body) }),
    getJob: (id: string) => request<any>(`/ai/jobs/${id}`),
    usage: () => request<any>("/ai/usage"),
    recordUsage: (body: any) => request<any>("/ai/usage", { method: "POST", body: JSON.stringify(body) }),
    hardware: () => request<any>("/ai/hardware"),
    detectHardware: () => request<any>("/ai/hardware/detect", { method: "POST" }),
    datasets: () => request<any>("/ai/datasets"),
    createDataset: (body: any) => request<any>("/ai/datasets", { method: "POST", body: JSON.stringify(body) }),
  },
  workflows: {
    list: () => request<any[]>("/workflows"),
    get: (id: string) => request<any>(`/workflows/${id}`),
    create: (instruction: string, project_id?: string) =>
      request<any>("/workflows", { method: "POST", body: JSON.stringify({ instruction, project_id }) }),
    resume: (id: string) => request<any>(`/workflows/${id}/resume`, { method: "POST" }),
    cancel: (id: string) => request<any>(`/workflows/${id}/cancel`, { method: "POST" }),
    capabilities: () => request<any>("/workflows/capabilities"),
  },
  publishing: {
    calendar: (year: number, month: number, filters?: { platform?: string; account_id?: string }) => {
      const qs = new URLSearchParams({ year: String(year), month: String(month) });
      if (filters?.platform) qs.set("platform", filters.platform);
      if (filters?.account_id) qs.set("account_id", filters.account_id);
      return request<any>(`/publishing/calendar?${qs.toString()}`);
    },
    platforms: () => request<any>("/publishing/platforms"),
    accounts: () => request<any>("/publishing/accounts"),
    connect: (body: any) => request<any>("/publishing/accounts/connect", { method: "POST", body: JSON.stringify(body) }),
    disconnect: (id: string) => request<any>(`/publishing/accounts/${id}/disconnect`, { method: "POST" }),
    accountHealth: (id: string) => request<any>(`/publishing/accounts/${id}/health`),
    campaigns: () => request<any>("/publishing/campaigns"),
    campaign: (id: string) => request<any>(`/publishing/campaigns/${id}`),
    createCampaign: (body: any) => request<any>("/publishing/campaigns", { method: "POST", body: JSON.stringify(body) }),
    approveCampaign: (id: string) => request<any>(`/publishing/campaigns/${id}/approve`, { method: "POST" }),
    submitCampaign: (id: string) => request<any>(`/publishing/campaigns/${id}/submit`, { method: "POST" }),
    jobs: () => request<any>("/publishing/jobs"),
    job: (id: string) => request<any>(`/publishing/jobs/${id}`),
    retry: (id: string) => request<any>(`/publishing/jobs/${id}/retry`, { method: "POST" }),
    cancel: (id: string) => request<any>(`/publishing/jobs/${id}/cancel`, { method: "POST" }),
    verify: (id: string) => request<any>(`/publishing/jobs/${id}/verify`, { method: "POST" }),
    schedules: () => request<any>("/publishing/schedules"),
    runScheduler: () => request<any>("/publishing/scheduler/run", { method: "POST" }),
    publications: () => request<any>("/publishing/publications"),
    dashboard: () => request<any>("/publishing/dashboard"),
  },
  analytics: {
    overview: () => request<any>("/analytics/overview"),
    platforms: () => request<any>("/analytics/platforms"),
    videos: () => request<any>("/analytics/videos"),
    video: (id: string) => request<any>(`/analytics/videos/${id}`),
    insights: () => request<any>("/analytics/insights"),
    analyze: () => request<any>("/analytics/insights/analyze", { method: "POST" }),
    recommendations: () => request<any>("/analytics/recommendations"),
    approveRecommendation: (id: string) => request<any>(`/analytics/recommendations/${id}/approve`, { method: "POST", body: JSON.stringify({ approve: true }) }),
    rejectRecommendation: (id: string) => request<any>(`/analytics/recommendations/${id}/reject`, { method: "POST", body: JSON.stringify({ approve: false }) }),
    experiments: () => request<any>("/analytics/experiments"),
    createExperiment: (body: any) => request<any>("/analytics/experiments", { method: "POST", body: JSON.stringify(body) }),
    startExperiment: (id: string) => request<any>(`/analytics/experiments/${id}/start`, { method: "POST" }),
    completeExperiment: (id: string) => request<any>(`/analytics/experiments/${id}/complete`, { method: "POST" }),
    results: (id: string) => request<any>(`/analytics/experiments/${id}/results`),
    forecasts: () => request<any>("/analytics/forecasts"),
    createForecast: (body: any) => request<any>("/analytics/forecasts", { method: "POST", body: JSON.stringify(body) }),
    reports: () => request<any>("/analytics/reports"),
    generateReport: (type: string) => request<any>("/analytics/reports/generate", { method: "POST", body: JSON.stringify({ report_type: type }) }),
    alerts: () => request<any>("/analytics/alerts"),
    detectAlerts: () => request<any>("/analytics/alerts/detect", { method: "POST" }),
    collections: () => request<any>("/analytics/collections"),
    capabilities: () => request<any>("/analytics/sources/capabilities"),
    learning: () => request<any>("/analytics/learning"),
  },
  releases: {
    dashboard: () => request<any>("/releases/dashboard"),
    list: () => request<any>("/releases/clearance"),
    get: (id: string) => request<any>(`/releases/clearance/${id}`),
    evaluate: (body: any) => request<any>("/releases/clearance/evaluate", { method: "POST", body: JSON.stringify(body) }),
    approve: (id: string, body: any) => request<any>(`/releases/clearance/${id}/approve`, { method: "POST", body: JSON.stringify(body) }),
    reject: (id: string, body: any) => request<any>(`/releases/clearance/${id}/reject`, { method: "POST", body: JSON.stringify(body) }),
    revoke: (id: string, body: any) => request<any>(`/releases/clearance/${id}/revoke`, { method: "POST", body: JSON.stringify(body) }),
    revalidate: (id: string) => request<any>(`/releases/clearance/${id}/revalidate`, { method: "POST", body: JSON.stringify({}) }),
    evidence: (id: string) => request<any>(`/releases/clearance/${id}/evidence`),
    authorize: (body: any) => request<any>("/releases/authorization/check", { method: "POST", body: JSON.stringify(body) }),
    destinations: () => request<any>("/releases/destinations"),
    policies: () => request<any>("/releases/policies"),
    audit: () => request<any>("/releases/audit"),
  },
  moderation: {
    dashboard: () => request<any>("/moderation/dashboard"),
    runs: () => request<any>("/moderation/runs"),
    run: (id: string) => request<any>(`/moderation/runs/${id}`),
    findings: () => request<any>("/moderation/findings"),
    analyzeText: (body: any) => request<any>("/moderation/analyze-text", { method: "POST", body: JSON.stringify(body) }),
    review: (body: any) => request<any>("/moderation/reviews", { method: "POST", body: JSON.stringify(body) }),
    appeal: (body: any) => request<any>("/moderation/appeals", { method: "POST", body: JSON.stringify(body) }),
    remediation: (body: any) => request<any>("/moderation/remediation", { method: "POST", body: JSON.stringify(body) }),
    policies: () => request<any>("/moderation/policies"),
    platformPolicies: () => request<any>("/moderation/platform-policies"),
    verifyPlatform: (body: any) => request<any>("/moderation/platform-policies/verify", { method: "POST", body: JSON.stringify(body) }),
    gate: (body: any) => request<any>("/moderation/gate/check", { method: "POST", body: JSON.stringify(body) }),
    audit: () => request<any>("/moderation/audit"),
  },
  safety: {
    dashboard: () => request<any>("/safety/dashboard"),
    createAssessment: (body: any) => request<any>("/safety/assessments", { method: "POST", body: JSON.stringify(body) }),
    getAssessment: (id: string) => request<any>(`/safety/assessments/${id}`),
    projectAssessments: (pid: string) => request<any>(`/safety/projects/${pid}/assessments`),
    findings: () => request<any>("/safety/findings"),
    stop: (pid: string, body: any) => request<any>(`/safety/projects/${pid}/stop`, { method: "POST", body: JSON.stringify(body) }),
    resume: (pid: string) => request<any>(`/safety/projects/${pid}/resume`, { method: "POST", body: JSON.stringify({}) }),
    gateStatus: (pid: string) => request<any>(`/safety/projects/${pid}/gate-status`),
    reviews: () => request<any>("/safety/reviews"),
    reviewDecision: (body: any) => request<any>(`/safety/reviews/${body.assessment_id}/decision`, { method: "POST", body: JSON.stringify(body) }),
    quarantine: () => request<any>("/safety/quarantine"),
    policies: () => request<any>("/safety/policies"),
    publishingClearance: (body: any) => request<any>("/safety/publishing/clearance", { method: "POST", body: JSON.stringify(body) }),
  },
  compliance: {
    dashboard: () => request<any>("/compliance/dashboard"),
    rights: () => request<any>("/compliance/rights"),
    createRights: (body: any) => request<any>("/compliance/rights", { method: "POST", body: JSON.stringify(body) }),
    consent: () => request<any>("/compliance/consent"),
    createConsent: (body: any) => request<any>("/compliance/consent", { method: "POST", body: JSON.stringify(body) }),
    policies: () => request<any>("/compliance/policies"),
    reviews: () => request<any>("/compliance/reviews"),
    createReview: (body: any) => request<any>("/compliance/reviews", { method: "POST", body: JSON.stringify(body) }),
    passports: (id: string) => request<any>(`/compliance/passports/${id}`),
    generatePassport: (body: any) => request<any>("/compliance/passports/generate", { method: "POST", body: JSON.stringify(body) }),
    assessDisclosure: (body: any) => request<any>("/compliance/disclosure/assess", { method: "POST", body: JSON.stringify(body) }),
    originality: (body: any) => request<any>("/compliance/originality/assess", { method: "POST", body: JSON.stringify(body) }),
    preflight: (pid: string, body: any) => request<any>(`/compliance/projects/${pid}/preflight`, { method: "POST", body: JSON.stringify(body) }),
    readiness: (pid: string) => request<any>(`/compliance/projects/${pid}/readiness`),
  },
  editor: {
    listProjects: () => request<any>("/editor/projects"),
    createProject: (body: any) => request<any>("/editor/projects", { method: "POST", body: JSON.stringify(body) }),
    getProject: (id: string) => request<any>(`/editor/projects/${id}`),
    createTimeline: (id: string, body?: any) => request<any>(`/editor/projects/${id}/timelines`, { method: "POST", body: JSON.stringify(body || {}) }),
    getTimeline: (id: string) => request<any>(`/editor/timelines/${id}`),
    patchTimeline: (id: string, body: any) => request<any>(`/editor/timelines/${id}`, { method: "PATCH", body: JSON.stringify(body) }),
    addTrack: (tid: string, body: any) => request<any>(`/editor/timelines/${tid}/tracks`, { method: "POST", body: JSON.stringify(body) }),
    addClip: (trackId: string, body: any) => request<any>(`/editor/tracks/${trackId}/clips`, { method: "POST", body: JSON.stringify(body) }),
    splitClip: (body: any) => request<any>("/editor/clips/" + body.clip_id + "/split", { method: "POST", body: JSON.stringify({ at: body.at }) }),
    render: (tid: string, preset?: string) => request<any>(`/editor/timelines/${tid}/render`, { method: "POST", body: JSON.stringify({ timeline_id: tid, preset }) }),
    listJobs: () => request<any>("/editor/render-jobs"),
    getJob: (id: string) => request<any>(`/editor/render-jobs/${id}`),
    presets: () => request<any>("/editor/presets"),
  },
  videoAi: {
    status: () => request<any>("/video-ai/status"),
    engines: () => request<any[]>("/video-ai/engines"),
    providers: () => request<any>("/video-ai/providers"),
    hardware: () => request<any>("/video-ai/hardware"),
    characters: () => request<any[]>("/video-ai/characters"),
    createCharacter: (body: any) => request<any>("/video-ai/characters", { method: "POST", body: JSON.stringify(body) }),
    scenes: () => request<any[]>("/video-ai/scenes"),
    createScene: (body: any) => request<any>("/video-ai/scenes", { method: "POST", body: JSON.stringify(body) }),
    projects: () => request<any[]>("/video-ai/projects"),
    createProject: (body: any) => request<any>("/video-ai/projects", { method: "POST", body: JSON.stringify(body) }),
    getProject: (id: string) => request<any>(`/video-ai/projects/${id}`),
    generateScript: (id: string) => request<any>(`/video-ai/projects/${id}/script`, { method: "POST" }),
    generateStoryboard: (id: string) => request<any>(`/video-ai/projects/${id}/storyboard`, { method: "POST" }),
    generate: (id: string, engine?: string) => request<any>(`/video-ai/projects/${id}/generate`, { method: "POST", body: JSON.stringify({ engine }) }),
    regenerate: (shotId: string, engine?: string) => request<any>(`/video-ai/shots/${shotId}/regenerate`, { method: "POST", body: JSON.stringify({ engine }) }),
    timeline: (id: string) => request<any>(`/video-ai/projects/${id}/timeline`, { method: "POST" }),
    render: (id: string, timeline_id: string) => request<any>(`/video-ai/projects/${id}/render`, { method: "POST", body: JSON.stringify({ timeline_id }) }),
  },
  videoProduction: {
    status: () => request<any>("/video-production/status"),
    providerHealth: () => request<any>("/video-production/providers/health"),
    probe: (path: string) => request<any>("/video-production/probe", { method: "POST", body: JSON.stringify({ path }) }),
    detectScenes: (body: any) => request<any>("/video-production/scenes/detect", { method: "POST", body: JSON.stringify(body) }),
    render: (body: any) => request<any>("/video-production/render", { method: "POST", body: JSON.stringify(body) }),
    verify: (output_path: string) => request<any>("/video-production/verify", { method: "POST", body: JSON.stringify({ output_path }) }),
    exportOtio: (timeline: any) => request<any>("/video-production/timeline/export-otio", { method: "POST", body: JSON.stringify({ timeline }) }),
    importOtio: (otio: any) => request<any>("/video-production/timeline/import-otio", { method: "POST", body: JSON.stringify({ otio }) }),
    speechCapabilities: () => request<any>("/video-production/speech/capabilities"),
    transcribe: (input_path: string, language?: string) => request<any>("/video-production/speech/transcribe", { method: "POST", body: JSON.stringify({ input_path, language }) }),
    pipelineRun: (body: any) => request<any>("/video-production/pipeline/run", { method: "POST", body: JSON.stringify(body) }),
    pipelineRuns: () => request<any[]>("/video-production/pipeline/runs"),
    pipelineRunGet: (id: string) => request<any>(`/video-production/pipeline/runs/${id}`),
    renderJobs: () => request<any>("/video-production/render-jobs"),
    cancelRenderJob: (id: string) => request<any>(`/video-production/render-jobs/${id}/cancel`, { method: "POST" }),
    retryRenderJob: (id: string) => request<any>(`/video-production/render-jobs/${id}/retry`, { method: "POST" }),
  },
  videoEngine: {
    status: () => request<any>("/video-engine/status"),
    providers: () => request<any[]>("/video-engine/providers"),
    providerHealth: (name: string) => request<any>(`/video-engine/providers/${name}/health`),
    estimate: (body: any) => request<any>("/video-engine/estimate", { method: "POST", body: JSON.stringify(body) }),
    assets: () => request<any[]>("/video-engine/assets"),
    uploadAsset: async (kind: "image" | "audio", file: File) => {
      const fd = new FormData();
      fd.append("kind", kind);
      fd.append("file", file);
      const token = getStoredToken();
      const res = await fetch(`${API_BASE}/video-engine/assets/upload`, {
        method: "POST", body: fd, credentials: "include",
        headers: token ? { Authorization: `Bearer ${token}` } : undefined,
      });
      if (!res.ok) throw new Error(await res.text());
      return res.json();
    },
    createJob: (body: any) => request<any>("/video-engine/jobs", { method: "POST", body: JSON.stringify(body) }),
    jobs: () => request<any[]>("/video-engine/jobs"),
    job: (id: string) => request<any>(`/video-engine/jobs/${id}`),
    runJob: (id: string) => request<any>(`/video-engine/jobs/${id}/run`, { method: "POST" }),
    enqueueJob: (id: string) => request<any>(`/video-engine/jobs/${id}/enqueue`, { method: "POST" }),
    cancelJob: (id: string) => request<any>(`/video-engine/jobs/${id}/cancel`, { method: "POST" }),
    retryJob: (id: string, runNow = true) => request<any>(`/video-engine/jobs/${id}/retry?run_now=${runNow}`, { method: "POST" }),
    editJob: (id: string, body: any) => request<any>(`/video-engine/jobs/${id}`, { method: "PATCH", body: JSON.stringify(body) }),
    approval: (id: string, body: any) => request<any>(`/video-engine/jobs/${id}/approval`, { method: "POST", body: JSON.stringify(body) }),
    processQueue: () => request<any>("/video-engine/jobs/process-queue", { method: "POST" }),
    outputUrl: (id: string) => `${API_BASE}/video-engine/jobs/${id}/output?token=${encodeURIComponent(getStoredToken() || "")}`,
    thumbnailUrl: (id: string) => `${API_BASE}/video-engine/jobs/${id}/thumbnail?token=${encodeURIComponent(getStoredToken() || "")}`,
  },
  automation: {
    status: () => request<any>("/automation/status"),
    policies: () => request<any[]>("/automation/policies"),
    createPolicy: (body: any) => request<any>("/automation/policies", { method: "POST", body: JSON.stringify(body) }),
    updatePolicy: (id: string, body: any) => request<any>(`/automation/policies/${id}`, { method: "PATCH", body: JSON.stringify(body) }),
    pause: (id: string, body: any) => request<any>(`/automation/policies/${id}/pause`, { method: "POST", body: JSON.stringify(body) }),
    resume: (id: string, body: any) => request<any>(`/automation/policies/${id}/resume`, { method: "POST", body: JSON.stringify(body) }),
    runCycle: (body: any) => request<any>("/automation/cycles/run", { method: "POST", body: JSON.stringify(body) }),
    cycles: () => request<any[]>("/automation/cycles"),
    cycle: (id: string) => request<any>(`/automation/cycles/${id}`),
    tick: () => request<any>("/automation/scheduler/tick", { method: "POST" }),
    reports: () => request<any[]>("/automation/reports"),
    report: (id: string) => request<any>(`/automation/reports/${id}`),
    memory: (memory_type?: string) => request<any[]>(`/automation/memory${memory_type ? `?memory_type=${memory_type}` : ""}`),
    addMemory: (body: any) => request<any>("/automation/memory", { method: "POST", body: JSON.stringify(body) }),
    deleteMemory: (id: string) => request<any>(`/automation/memory/${id}`, { method: "DELETE" }),
    calendar: () => request<any[]>("/automation/calendar"),
  },
  media: {
    contentUrl: (id: string) => `${API_BASE}/media/${id}/content?token=${encodeURIComponent(getStoredToken() || "")}`,
    list: (project_id?: string) => request<any>(`/media${project_id ? `?project_id=${project_id}` : ""}`),
    get: (id: string) => request<any>(`/media/${id}`),
    upload: async (file: File, project_id?: string) => {
      const fd = new FormData();
      fd.append("file", file);
      if (project_id) fd.append("project_id", project_id);
      const token = getStoredToken();
      const res = await fetch(`${API_BASE}/media/upload`, {
        method: "POST",
        body: fd,
        credentials: "include",
        headers: token ? { Authorization: `Bearer ${token}` } : undefined,
      });
      if (!res.ok) throw new Error(await res.text());
      return res.json();
    },
    process: (id: string, body?: any) => request<any>(`/media/${id}/process`, { method: "POST", body: JSON.stringify(body || {}) }),
    processing: (id: string) => request<any>(`/media/${id}/processing`),
    metadata: (id: string) => request<any>(`/media/${id}/metadata`),
    transcript: (id: string) => request<any>(`/media/${id}/transcript`),
    exportTranscript: (id: string, format: string) => `${API_BASE}/media/${id}/transcript/export?format=${format}`,
    frames: (id: string) => request<any>(`/media/${id}/frames`),
    extractFrames: (id: string, body?: any) => request<any>(`/media/${id}/frames/extract`, { method: "POST", body: JSON.stringify(body || {}) }),
    scenes: (id: string) => request<any>(`/media/${id}/scenes`),
    analysis: (id: string) => request<any>(`/media/${id}/analysis`),
    analyze: (id: string, body?: any) => request<any>(`/media/${id}/analyze`, { method: "POST", body: JSON.stringify(body || {}) }),
    rights: (id: string) => request<any>(`/media/${id}/rights`),
  },
};