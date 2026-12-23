"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";

const RESOLUTIONS: Record<string, [number, number]> = {
  "16:9": [1280, 720], "9:16": [720, 1280], "1:1": [720, 720], "4:5": [720, 900],
};

export default function VideoStudioPage() {
  const [status, setStatus] = useState<any>(null);
  const [providers, setProviders] = useState<any[]>([]);
  const [jobs, setJobs] = useState<any[]>([]);
  const [assets, setAssets] = useState<any[]>([]);
  const [selected, setSelected] = useState<any>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const [notice, setNotice] = useState("");

  // Creation form
  const [workflow, setWorkflow] = useState("faceless");
  const [provider, setProvider] = useState("local_faceless");
  const [prompt, setPrompt] = useState("");
  const [script, setScript] = useState("");
  const [aspect, setAspect] = useState("9:16");
  const [resolution, setResolution] = useState("720x1280");
  const [duration, setDuration] = useState("12");
  const [sceneCount, setSceneCount] = useState("4");
  const [subtitlesOn, setSubtitlesOn] = useState(true);
  const [transition, setTransition] = useState("fade");
  const [motionPrompt, setMotionPrompt] = useState("");
  const [pickI2v, setPickI2v] = useState("");
  const [sceneImageIds, setSceneImageIds] = useState("");
  const [voiceAssetId, setVoiceAssetId] = useState("");
  const [musicAssetId, setMusicAssetId] = useState("");
  const [estimateResult, setEstimateResult] = useState<any>(null);
  const [costApproved, setCostApproved] = useState(false);
  const [imageFile, setImageFile] = useState<File | null>(null);
  const [audioFile, setAudioFile] = useState<File | null>(null);
  const [audioKind, setAudioKind] = useState<"voiceover" | "music">("voiceover");

  // Editor form
  const [editOrder, setEditOrder] = useState("");
  const [editTransition, setEditTransition] = useState("cut");
  const [editSubtitles, setEditSubtitles] = useState(true);
  const [editVoice, setEditVoice] = useState("");
  const [editMusic, setEditMusic] = useState("");
  const [editImages, setEditImages] = useState("");
  const [editTexts, setEditTexts] = useState("");
  const [approvalNote, setApprovalNote] = useState("");

  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const load = useCallback(async () => {
    try {
      const [st, prov, jb, ast] = await Promise.all([
        api.videoEngine.status(), api.videoEngine.providers(),
        api.videoEngine.jobs(), api.videoEngine.assets(),
      ]);
      setStatus(st);
      setProviders(prov);
      setJobs(jb);
      setAssets(ast);
      return jb as any[];
    } catch (e: any) {
      setError(String(e?.message || e));
      return [];
    }
  }, []);

  useEffect(() => { void load(); }, [load]);
  useEffect(() => () => { if (pollRef.current) clearInterval(pollRef.current); }, []);

  function startPolling() {
    if (pollRef.current) clearInterval(pollRef.current);
    let ticks = 0;
    pollRef.current = setInterval(async () => {
      ticks += 1;
      const jb = await load();
      const active = jb.some((j) => j.status === "RUNNING" || j.status === "QUEUED");
      if (!active || ticks > 120) {
        if (pollRef.current) clearInterval(pollRef.current);
        pollRef.current = null;
        if (selected?.id) {
          try { setSelected(await api.videoEngine.job(selected.id)); } catch { /* list is enough */ }
        }
      }
    }, 2500);
  }

  async function act(name: string, fn: () => Promise<any>, after?: (v: any) => void) {
    setBusy(name);
    setError("");
    setNotice("");
    try {
      const res = await fn();
      if (after) after(res);
      await load();
      return res;
    } catch (e: any) {
      let msg = String(e?.message || e);
      try {
        const parsed = JSON.parse(msg);
        msg = parsed?.detail?.message || parsed?.detail?.error || (typeof parsed?.detail === "string" ? parsed.detail : msg);
      } catch { /* plain text */ }
      setError(msg);
      return null;
    } finally {
      setBusy("");
    }
  }

  const workflowProviders = providers.filter((p) => (p.modes || []).includes(workflow));
  const selectedProvider = providers.find((p) => p.name === provider);

  function changeWorkflow(wf: string) {
    setWorkflow(wf);
    const first = providers.find((p) => (p.modes || []).includes(wf));
    setProvider(first ? first.name : "");
    setEstimateResult(null);
    setCostApproved(false);
  }

  async function doEstimate() {
    if (!provider) return;
    const est = await act("estimate", () => api.videoEngine.estimate({
      provider, workflow_type: workflow, duration_seconds: Number(duration) || 5,
    }));
    if (est) {
      setEstimateResult(est);
      if (!est.approval_required) setCostApproved(true);
    }
  }

  async function uploadImage() {
    if (!imageFile) { setError("Choose an image file first."); return; }
    const res = await act("uploadImage", () => api.videoEngine.uploadAsset("image", imageFile));
    if (res) {
      setNotice(`Uploaded image ${res.asset_id.slice(0, 8)} (${res.width}x${res.height})`);
      setSceneImageIds((prev) => (prev ? `${prev}, ${res.asset_id}` : res.asset_id));
      setPickI2v(res.asset_id);
      setImageFile(null);
    }
  }

  async function uploadAudio() {
    if (!audioFile) { setError("Choose an audio file first."); return; }
    const res = await act("uploadAudio", () => api.videoEngine.uploadAsset("audio", audioFile));
    if (res) {
      setNotice(`Uploaded audio ${res.asset_id.slice(0, 8)}`);
      if (audioKind === "voiceover") setVoiceAssetId(res.asset_id);
      else setMusicAssetId(res.asset_id);
      setAudioFile(null);
    }
  }

  async function createAndRun() {
    if (!provider) { setError("Select a provider."); return; }
    if (selectedProvider?.type === "cloud" && !costApproved) {
      setError("This cloud provider is paid. Run the estimate and approve the cost first.");
      return;
    }
    const dims = RESOLUTIONS[aspect] || [720, 1280];
    let w = dims[0], h = dims[1];
    const m = /^(\d+)x(\d+)$/.exec(resolution.trim());
    if (m) { w = Number(m[1]); h = Number(m[2]); }
    const images = sceneImageIds.split(",").map((s) => s.trim()).filter(Boolean);
    const inputAssets: any[] = [];
    if (workflow === "image_to_video") {
      if (!pickI2v) { setError("Pick or upload an image for image-to-video."); return; }
      inputAssets.push({ role: "image", asset_id: pickI2v });
    } else if (workflow === "faceless") {
      images.forEach((id) => inputAssets.push({ role: "image", asset_id: id }));
    }
    if (workflow === "faceless" && voiceAssetId.trim()) inputAssets.push({ role: "voiceover", asset_id: voiceAssetId.trim() });
    if (workflow === "faceless" && musicAssetId.trim()) inputAssets.push({ role: "music", asset_id: musicAssetId.trim() });

    const params: Record<string, any> = {
      aspect_ratio: aspect, resolution: `${w}x${h}`, width: w, height: h,
      duration: Number(duration) || 12, scene_count: Number(sceneCount) || 1,
    };
    if (workflow === "faceless") {
      params.script = script.trim() || undefined;
      params.scene_images = images;
      params.subtitles = subtitlesOn;
      params.transition = transition;
    }
    if (workflow === "image_to_video") {
      params.motion_prompt = motionPrompt || undefined;
      params.camera_motion = motionPrompt || undefined;
      params.duration = Number(duration) || 5;
      params.scene_count = 1;
    }
    if (workflow === "text_to_video") params.duration = Number(duration) || 5;

    const created = await act("create", () => api.videoEngine.createJob({
      workflow_type: workflow, provider, prompt: prompt.trim(),
      input_assets: inputAssets,
      image_asset_id: workflow === "image_to_video" ? pickI2v : undefined,
      parameters: params, approved_cost: costApproved,
    }));
    if (!created) return;
    setSelected(created);
    setNotice(`Job ${created.id.slice(0, 8)} queued. Starting now...`);
    startPolling();
    await act("enqueue", () => api.videoEngine.enqueueJob(created.id));
  }

  async function saveEditAndRerender() {
    if (!selected) return;
    const changes: Record<string, any> = {
      transition: editTransition, subtitles: editSubtitles,
    };
    if (editOrder.trim()) changes.scene_order = editOrder.split(",").map((s) => Number(s.trim())).filter((n) => !Number.isNaN(n));
    if (editTexts.trim()) changes.scene_texts = editTexts.split("|").map((s) => s.trim());
    if (editImages.trim()) changes.scene_images = editImages.split(",").map((s) => s.trim()).filter(Boolean);
    changes.voiceover_asset_id = editVoice.trim() || null;
    changes.music_asset_id = editMusic.trim() || null;
    const res = await act("edit", () => api.videoEngine.editJob(selected.id, changes));
    if (!res) return;
    setNotice("Saved edits. Re-rendering...");
    startPolling();
    await act("enqueue", () => api.videoEngine.enqueueJob(selected.id));
  }

  function openJob(j: any) {
    setSelected(j);
    setEditOrder(""); setEditTransition(j.parameters?.transition || "cut");
    setEditSubtitles(j.parameters?.subtitles !== false);
    const vo = (j.input_assets || []).find((a: any) => a.role === "voiceover");
    const mu = (j.input_assets || []).find((a: any) => a.role === "music");
    setEditVoice(vo?.asset_id || ""); setEditMusic(mu?.asset_id || "");
    setEditImages((j.parameters?.scene_images || []).join(", "));
    setEditTexts((j.parameters?.scene_texts || []).join(" | "));
  }

  return (
    <div className="space-y-6 p-6">
      <div>
        <h1 className="text-xl font-semibold">Video Studio</h1>
        <p className="text-sm text-slate-600">
          Text-to-video, image-to-video and free local faceless video. Jobs are persistent and checked with real FFmpeg QA.
        </p>
      </div>

      {error ? <div className="rounded border border-red-300 bg-red-50 p-3 text-sm text-red-700">{error}</div> : null}
      {notice ? <div className="rounded border border-emerald-300 bg-emerald-50 p-3 text-sm text-emerald-800">{notice}</div> : null}

      {/* Hardware + availability */}
      {status ? (
        <div className="rounded border p-4 text-xs">
          <div className="mb-1 font-semibold text-sm">Machine and workflow status</div>
          <div>Workflows: faceless = {status.workflows?.faceless?.available ? "available (free local)" : "unavailable"};
            {" · "}text-to-video = {status.workflows?.text_to_video?.available ? "provider configured" : "BLOCKED (no provider configured)"}
            {" · "}image-to-video = {status.workflows?.image_to_video?.available ? "provider configured" : "BLOCKED (no provider configured)"}
          </div>
          <div className="text-slate-600">
            RAM: {status.hardware?.memory_total_gb ?? "unknown"} GB · GPU VRAM: {status.hardware?.max_vram_gb ?? 0} GB ·
            Spending limit: ${status.spending_limit_usd} · Max concurrent jobs: {status.max_concurrent_jobs}
          </div>
          {(status.hardware?.notes || []).map((n: string, i: number) => (
            <div key={i} className="text-amber-700">{n}</div>
          ))}
        </div>
      ) : null}

      <div className="grid gap-4 lg:grid-cols-2">
        {/* Video creation */}
        <div className="rounded border p-4">
          <h2 className="mb-2 font-semibold">Video creation</h2>
          <div className="space-y-2 text-sm">
            <div className="flex gap-2">
              {[["faceless", "Faceless video (free local)"], ["text_to_video", "Text-to-video"], ["image_to_video", "Image-to-video"]].map(([wf, label]) => (
                <button key={wf} type="button" onClick={() => changeWorkflow(wf)}
                  className={`rounded border px-2 py-1 text-xs ${workflow === wf ? "bg-slate-900 text-white" : ""}`}>
                  {label}
                </button>
              ))}
            </div>
            <label className="block">Generation provider
              <select className="mt-1 w-full rounded border px-2 py-1" value={provider}
                onChange={(e) => { setProvider(e.target.value); setEstimateResult(null); setCostApproved(false); }}>
                {workflowProviders.map((p) => (
                  <option key={p.name} value={p.name}>
                    {p.name} ({p.type}) — {p.configured ? "configured" : "not configured / blocked"}
                  </option>
                ))}
              </select>
            </label>
            {selectedProvider && !selectedProvider.configured ? (
              <div className="rounded bg-amber-50 p-2 text-xs text-amber-800">
                {selectedProvider.name} is not configured for {workflow}: {selectedProvider.failure_reason}.
                {workflow !== "faceless" ? " You can still queue it to see the honest BLOCKED result, or switch to faceless video." : ""}
              </div>
            ) : null}
            <label className="block">{workflow === "image_to_video" ? "Motion prompt" : "Prompt / topic"}
              <textarea className="mt-1 w-full rounded border px-2 py-1" rows={2} value={prompt}
                onChange={(e) => setPrompt(e.target.value)}
                placeholder={workflow === "image_to_video" ? "Slow camera push in, gentle breeze" : "What should the video be about?"} />
            </label>
            {workflow === "faceless" ? (
              <label className="block">Script (optional — write narration, or leave empty to generate one)
                <textarea className="mt-1 w-full rounded border px-2 py-1" rows={3} value={script}
                  onChange={(e) => setScript(e.target.value)} />
              </label>
            ) : null}

            <div className="grid grid-cols-2 gap-2">
              <label className="block">Aspect ratio
                <select className="mt-1 w-full rounded border px-2 py-1" value={aspect}
                  onChange={(e) => { setAspect(e.target.value); const d = RESOLUTIONS[e.target.value]; if (d) setResolution(`${d[0]}x${d[1]}`); }}>
                  {Object.keys(RESOLUTIONS).map((a) => <option key={a} value={a}>{a}</option>)}
                </select>
              </label>
              <label className="block">Resolution
                <input className="mt-1 w-full rounded border px-2 py-1" value={resolution} onChange={(e) => setResolution(e.target.value)} />
              </label>
              <label className="block">Duration (seconds)
                <input className="mt-1 w-full rounded border px-2 py-1" value={duration} onChange={(e) => setDuration(e.target.value)} />
              </label>
              <label className="block">Scene count
                <input className="mt-1 w-full rounded border px-2 py-1" value={sceneCount} onChange={(e) => setSceneCount(e.target.value)} />
              </label>
            </div>

            {workflow === "faceless" ? (
              <>
                <div className="flex flex-wrap items-center gap-3 text-xs">
                  <label className="flex items-center gap-1">
                    <input type="checkbox" checked={subtitlesOn} onChange={(e) => setSubtitlesOn(e.target.checked)} /> Subtitles
                  </label>
                  <label className="flex items-center gap-1">Transition
                    <select className="rounded border px-1 py-0.5" value={transition} onChange={(e) => setTransition(e.target.value)}>
                      <option value="fade">fade</option><option value="cut">cut</option><option value="wipe">wipe</option>
                    </select>
                  </label>
                </div>
                <label className="block text-xs">Scene image asset IDs (optional, comma separated; leave empty for generated cards)
                  <input className="mt-1 w-full rounded border px-2 py-1" value={sceneImageIds} onChange={(e) => setSceneImageIds(e.target.value)} />
                </label>
                <div className="grid grid-cols-2 gap-2 text-xs">
                  <label className="block">Voiceover asset ID (optional)
                    <input className="mt-1 w-full rounded border px-2 py-1" value={voiceAssetId} onChange={(e) => setVoiceAssetId(e.target.value)} />
                  </label>
                  <label className="block">Music asset ID (optional)
                    <input className="mt-1 w-full rounded border px-2 py-1" value={musicAssetId} onChange={(e) => setMusicAssetId(e.target.value)} />
                  </label>
                </div>
              </>
            ) : null}

            {workflow === "image_to_video" ? (
              <div className="space-y-1 text-xs">
                <label className="block">Image asset for animation
                  <select className="mt-1 w-full rounded border px-2 py-1" value={pickI2v} onChange={(e) => setPickI2v(e.target.value)}>
                    <option value="">Select an uploaded image...</option>
                    {assets.filter((a) => a.media_type === "image").map((a) => (
                      <option key={a.asset_id} value={a.asset_id}>{a.filename} ({a.asset_id.slice(0, 8)})</option>
                    ))}
                  </select>
                </label>
                <label className="block">Camera / motion parameters
                  <input className="mt-1 w-full rounded border px-2 py-1" value={motionPrompt} onChange={(e) => setMotionPrompt(e.target.value)}
                    placeholder="e.g. slow pan left, subtle zoom in" />
                </label>
              </div>
            ) : null}

            {/* Cost estimate and approval */}
            <div className="rounded bg-slate-50 p-2 text-xs">
              <div className="flex flex-wrap items-center gap-2">
                <button className="rounded border px-2 py-1" type="button" disabled={!!busy} onClick={() => void doEstimate()}>
                  {busy === "estimate" ? "Estimating..." : "Show cost estimate"}
                </button>
                {selectedProvider?.type === "cloud" ? (
                  <label className="flex items-center gap-1">
                    <input type="checkbox" checked={costApproved} onChange={(e) => setCostApproved(e.target.checked)} />
                    I approve this paid generation cost
                  </label>
                ) : <span className="text-slate-600">Local provider: zero cost.</span>}
              </div>
              {estimateResult ? (
                <div className="mt-1 text-slate-700">
                  {estimateResult.known
                    ? <>Estimated cost: <b>{estimateResult.estimated_cost === 0 ? "free (local)" : `$${estimateResult.estimated_cost} ${estimateResult.currency}`}</b>. {estimateResult.note}</>
                    : <>Cost: <b>unknown</b>. {estimateResult.note}</>}
                  {estimateResult.approval_required && !estimateResult.within_spending_limit
                    ? <div className="text-red-700">Blocked by spending limit (${estimateResult.spending_limit_usd}) or unknown price.</div> : null}
                </div>
              ) : null}
            </div>

            <button className="btn btn-primary btn-sm" type="button" disabled={!!busy} onClick={() => void createAndRun()}>
              {busy === "create" || busy === "enqueue" ? "Starting..." : `Create ${workflow.replace("_", "-")} job`}
            </button>
          </div>
        </div>

        {/* Assets + providers */}
        <div className="space-y-4">
          <div className="rounded border p-4">
            <h2 className="mb-2 font-semibold">Asset library</h2>
            <div className="space-y-2 text-xs">
              <div className="flex flex-wrap items-center gap-2">
                <input type="file" accept="image/png,image/jpeg,image/webp" onChange={(e) => setImageFile(e.target.files?.[0] || null)} />
                <button className="rounded border px-2 py-1" type="button" disabled={!!busy} onClick={() => void uploadImage()}>
                  {busy === "uploadImage" ? "Uploading..." : "Upload image"}
                </button>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <select className="rounded border px-1 py-1" value={audioKind} onChange={(e) => setAudioKind(e.target.value as any)}>
                  <option value="voiceover">voiceover</option><option value="music">music</option>
                </select>
                <input type="file" accept="audio/*" onChange={(e) => setAudioFile(e.target.files?.[0] || null)} />
                <button className="rounded border px-2 py-1" type="button" disabled={!!busy} onClick={() => void uploadAudio()}>
                  {busy === "uploadAudio" ? "Uploading..." : "Upload audio"}
                </button>
              </div>
              <div className="max-h-40 overflow-auto">
                {assets.length === 0 ? <div className="text-slate-500">No assets yet.</div> : assets.map((a) => (
                  <div key={a.asset_id} className="flex items-center gap-2 border-b py-0.5">
                    <span className="chip">{a.media_type}</span>
                    <span className="truncate">{a.filename}</span>
                    <span className="ml-auto font-mono text-[10px] text-slate-500">{a.asset_id}</span>
                    <button className="rounded border px-1" type="button"
                      onClick={() => { if (a.media_type === "image") { setPickI2v(a.asset_id); setSceneImageIds(a.asset_id); } }}>
                      Use
                    </button>
                  </div>
                ))}
              </div>
            </div>
          </div>

          <div className="rounded border p-4">
            <h2 className="mb-2 font-semibold">Provider management</h2>
            <div className="space-y-1 text-xs">
              {providers.map((p) => (
                <div key={p.name} className="rounded border p-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-medium">{p.name}</span>
                    <span className="chip">{p.type}</span>
                    <span className={`chip ${p.configured ? "text-emerald-700" : "text-red-700"}`}>{p.configured ? "configured" : "blocked / not configured"}</span>
                    <button className="ml-auto rounded border px-1" type="button"
                      onClick={() => void act("health", () => api.videoEngine.providerHealth(p.name), (r) => setNotice(`Health ${p.name}: ${JSON.stringify(r.health)}`))}>
                      Check health
                    </button>
                  </div>
                  <div className="text-slate-600">Modes: {(p.modes || []).join(", ")} · Resolutions: {(p.resolutions || []).join(", ")} · Duration: {p.duration_limits?.min}-{p.duration_limits?.max}s</div>
                  <div className="text-slate-600">Cost: {p.type === "local" ? "free (local)" : "paid cloud, explicit approval required"}; license: {p.license}</div>
                  {!p.configured ? <div className="text-red-700">{p.failure_reason}</div> : null}
                  {p.env_vars?.length ? <div className="text-slate-400">Env: {p.env_vars.join(", ")}</div> : null}
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Jobs */}
      <div className="rounded border p-4">
        <div className="mb-2 flex flex-wrap items-center gap-2">
          <h2 className="font-semibold">Job queue and monitoring</h2>
          <button className="ml-auto rounded border px-2 py-1 text-xs" type="button" disabled={!!busy}
            onClick={() => void act("queue", () => api.videoEngine.processQueue(), () => startPolling())}>
            Process queued jobs
          </button>
          <button className="rounded border px-2 py-1 text-xs" type="button" onClick={() => void load()}>Refresh</button>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b">
                <th className="py-1 pr-2">Created</th><th className="py-1 pr-2">Workflow</th><th className="py-1 pr-2">Provider</th>
                <th className="py-1 pr-2">Status</th><th className="py-1 pr-2">Progress</th><th className="py-1 pr-2">Stage / error</th><th className="py-1" />
              </tr>
            </thead>
            <tbody>
              {jobs.map((j) => (
                <tr key={j.id} className="border-b align-top">
                  <td className="py-1 pr-2">{j.created_at?.replace("T", " ").slice(0, 19)}</td>
                  <td className="py-1 pr-2">{j.workflow_type.replace("_", "-")}</td>
                  <td className="py-1 pr-2">{j.provider}</td>
                  <td className="py-1 pr-2">
                    <span className="chip">{j.status}</span>
                    {j.blocked ? <div className="text-red-700">BLOCKED</div> : null}
                  </td>
                  <td className="py-1 pr-2">
                    <div className="h-1.5 w-20 rounded bg-slate-200"><div className="h-1.5 rounded bg-slate-800" style={{ width: `${j.progress || 0}%` }} /></div>
                    <div>{j.progress || 0}%</div>
                  </td>
                  <td className="max-w-[260px] py-1 pr-2">
                    <div>{j.stage}</div>
                    {j.error ? <div className="truncate text-red-700" title={j.error}>{j.error}</div> : null}
                  </td>
                  <td className="py-1">
                    <div className="flex flex-wrap gap-1">
                      <button className="rounded border px-1" type="button" onClick={() => openJob(j)}>View</button>
                      {j.status === "QUEUED" ? (
                        <button className="rounded border px-1" type="button" disabled={!!busy}
                          onClick={() => void act("enqueue", () => api.videoEngine.enqueueJob(j.id), () => startPolling())}>Run</button>
                      ) : null}
                      {j.status === "QUEUED" || j.status === "RUNNING" ? (
                        <button className="rounded border px-1" type="button" disabled={!!busy}
                          onClick={() => void act("cancel", () => api.videoEngine.cancelJob(j.id))}>Cancel</button>
                      ) : null}
                      {j.status === "FAILED" || j.status === "CANCELLED" ? (
                        <button className="rounded border px-1" type="button" disabled={!!busy}
                          onClick={() => void act("retry", () => api.videoEngine.retryJob(j.id, true), (r) => { if (r) setSelected(r); })}>Retry</button>
                      ) : null}
                    </div>
                  </td>
                </tr>
              ))}
              {jobs.length === 0 ? <tr><td colSpan={7} className="py-2 text-slate-500">No video jobs yet.</td></tr> : null}
            </tbody>
          </table>
        </div>
      </div>

      {/* Selected job: preview, QA, approval, editor */}
      {selected ? (
        <div className="grid gap-4 lg:grid-cols-2">
          <div className="rounded border p-4 text-sm">
            <div className="mb-2 flex flex-wrap items-center gap-2">
              <h2 className="font-semibold">Job {selected.id.slice(0, 8)}</h2>
              <span className="chip">{selected.status}</span>
              {selected.approval_status ? <span className="chip">Approval: {selected.approval_status}</span> : null}
              {selected.publish_approved ? <span className="chip">Publishing approved</span> : null}
            </div>
            {selected.status === "SUCCEEDED" && selected.output_path ? (
              <div className="space-y-2">
                <video key={selected.output_checksum} controls preload="metadata" className="max-h-[420px] w-full rounded bg-black"
                  src={api.videoEngine.outputUrl(selected.id)} poster={api.videoEngine.thumbnailUrl(selected.id)} />
                <div className="flex flex-wrap gap-2 text-xs">
                  <a className="rounded border px-2 py-1" href={api.videoEngine.outputUrl(selected.id)} download={`video_${selected.id.slice(0, 8)}.mp4`}>Download MP4</a>
                  <a className="rounded border px-2 py-1" href={api.videoEngine.thumbnailUrl(selected.id)} target="_blank" rel="noreferrer">Thumbnail</a>
                  <span className="text-slate-500">Output: {selected.output_path}</span>
                </div>
              </div>
            ) : (
              <div className="text-xs text-slate-600">
                {selected.error ? <div className="text-red-700">{selected.error}</div> : "No playable output yet."}
              </div>
            )}
            {selected.cost_estimate !== null && selected.cost_estimate !== undefined ? (
              <div className="mt-2 text-xs">Estimated cost: ${selected.cost_estimate} {selected.currency}
                {selected.cost_approved ? " (approved)" : " (not approved)"} · Actual: {selected.cost_actual !== null && selected.cost_actual !== undefined ? `$${selected.cost_actual}` : "n/a"}</div>
            ) : null}
            {selected.qa_report?.checks ? (
              <pre className="mt-2 max-h-40 overflow-auto rounded bg-slate-50 p-2 text-[11px]">
                {JSON.stringify({ qa_status: selected.qa_report.status, checks: selected.qa_report.checks, reasons: selected.qa_report.reasons }, null, 2)}
              </pre>
            ) : null}
            <details className="mt-2 text-xs">
              <summary className="cursor-pointer">Scene plan and logs</summary>
              <pre className="mt-1 max-h-60 overflow-auto rounded bg-slate-50 p-2 text-[11px]">
                {JSON.stringify({ scene_plan: selected.scene_plan, logs: selected.logs }, null, 2)}
              </pre>
            </details>

            {selected.status === "SUCCEEDED" ? (
              <div className="mt-3 space-y-2 rounded border p-2 text-xs">
                <div className="font-semibold">Boss approval</div>
                <input className="w-full rounded border px-2 py-1" placeholder="Note (optional)" value={approvalNote} onChange={(e) => setApprovalNote(e.target.value)} />
                <div className="flex flex-wrap gap-1">
                  <button className="rounded bg-slate-900 px-2 py-1 text-white" type="button" disabled={!!busy}
                    onClick={() => void act("approve", () => api.videoEngine.approval(selected.id, { action: "approve", kind: "final", note: approvalNote }), setSelected)}>Approve final video</button>
                  <button className="rounded border px-2 py-1" type="button" disabled={!!busy}
                    onClick={() => void act("reject", () => api.videoEngine.approval(selected.id, { action: "reject", kind: "final", note: approvalNote }), setSelected)}>Reject</button>
                  <button className="rounded border px-2 py-1" type="button" disabled={!!busy}
                    onClick={() => void act("revise", () => api.videoEngine.approval(selected.id, { action: "request_revision", kind: "final", note: approvalNote }), setSelected)}>Request revision</button>
                  <button className="rounded border px-2 py-1" type="button" disabled={!!busy || selected.approval_status !== "APPROVED"}
                    onClick={() => void act("publishApprove", () => api.videoEngine.approval(selected.id, { action: "approve", kind: "publish", note: approvalNote }), setSelected)}>
                    Approve publishing
                  </button>
                </div>
                {selected.approval_status !== "APPROVED" ? <div className="text-slate-500">Approve the final video before approving publishing.</div> : null}
              </div>
            ) : null}
          </div>

          <div className="rounded border p-4 text-sm">
            <h2 className="mb-2 font-semibold">Video editor (faceless jobs)</h2>
            {selected.workflow_type !== "faceless" ? (
              <p className="text-xs text-slate-600">
                This generated job cannot be re-ordered in place. Change the prompt or provider settings and create a new revision.
              </p>
            ) : selected.status === "RUNNING" ? (
              <p className="text-xs text-slate-600">Wait for the running job before editing.</p>
            ) : (
              <div className="space-y-2 text-xs">
                <label className="block">Scene order (comma separated indexes, e.g. 1,0)
                  <input className="mt-1 w-full rounded border px-2 py-1" value={editOrder} onChange={(e) => setEditOrder(e.target.value)} />
                </label>
                <label className="block">Scene image asset IDs (comma separated; replaces visuals)
                  <input className="mt-1 w-full rounded border px-2 py-1" value={editImages} onChange={(e) => setEditImages(e.target.value)} />
                </label>
                <label className="block">Scene texts (separate each scene with |)
                  <input className="mt-1 w-full rounded border px-2 py-1" value={editTexts} onChange={(e) => setEditTexts(e.target.value)} />
                </label>
                <div className="grid grid-cols-2 gap-2">
                  <label className="block">Voiceover asset ID (blank = silent)
                    <input className="mt-1 w-full rounded border px-2 py-1" value={editVoice} onChange={(e) => setEditVoice(e.target.value)} />
                  </label>
                  <label className="block">Music asset ID (blank = none)
                    <input className="mt-1 w-full rounded border px-2 py-1" value={editMusic} onChange={(e) => setEditMusic(e.target.value)} />
                  </label>
                  <label className="block">Transition
                    <select className="mt-1 w-full rounded border px-2 py-1" value={editTransition} onChange={(e) => setEditTransition(e.target.value)}>
                      <option value="cut">cut</option><option value="fade">fade</option><option value="wipe">wipe</option>
                    </select>
                  </label>
                  <label className="mt-4 flex items-center gap-1">
                    <input type="checkbox" checked={editSubtitles} onChange={(e) => setEditSubtitles(e.target.checked)} /> Burn subtitles
                  </label>
                </div>
                <button className="btn btn-primary btn-sm" type="button" disabled={!!busy} onClick={() => void saveEditAndRerender()}>
                  {busy === "edit" ? "Saving..." : "Save edits and re-render"}
                </button>
              </div>
            )}
          </div>
        </div>
      ) : null}
    </div>
  );
}
