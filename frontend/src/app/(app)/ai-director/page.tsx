"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";

type Engine = { name: string; kind: string; status: string; note: string; min_vram_gb: number; license: string };
type Project = { id: string; title: string; status: string; video_format: string };

export default function AIDirectorPage() {
  const [engines, setEngines] = useState<Engine[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [hardware, setHardware] = useState<any>(null);
  const [providers, setProviders] = useState<any>(null);
  const [title, setTitle] = useState("");
  const [topic, setTopic] = useState("");
  const [format, setFormat] = useState("youtube_shorts");
  const [selected, setSelected] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  async function refresh() {
    const [e, p, h, pr] = await Promise.all([
      api.videoAi.engines(), api.videoAi.projects(), api.videoAi.hardware(), api.videoAi.providers(),
    ]);
    setEngines(e); setProjects(p); setHardware(h); setProviders(pr);
  }

  useEffect(() => { void refresh().catch((err) => setMessage(String(err))); }, []);

  async function createProject() {
    if (!title.trim()) { setMessage("Enter a project title."); return; }
    setBusy(true);
    try {
      const p = await api.videoAi.createProject({ title, topic, video_format: format });
      setTitle(""); setTopic("");
      setSelected(await api.videoAi.getProject(p.id));
      await refresh();
      setMessage("Project created.");
    } catch (err) { setMessage(String(err)); } finally { setBusy(false); }
  }

  async function runStep(step: "script" | "storyboard" | "generate" | "timeline") {
    if (!selected) return;
    setBusy(true);
    try {
      if (step === "script") await api.videoAi.generateScript(selected.id);
      if (step === "storyboard") await api.videoAi.generateStoryboard(selected.id);
      if (step === "generate") await api.videoAi.generate(selected.id);
      if (step === "timeline") await api.videoAi.timeline(selected.id);
      setSelected(await api.videoAi.getProject(selected.id));
      await refresh();
      setMessage(step === "generate" ? "Generation attempted. Blocked engines report their exact reason below." : `${step} step completed.`);
    } catch (err) { setMessage(String(err)); } finally { setBusy(false); }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold">AI Director</h1>
          <p className="text-sm muted">Plan, script, storyboard, route generation, and build an editable timeline.</p>
        </div>
        <button className="btn btn-primary" onClick={() => void refresh()}>Refresh status</button>
      </div>

      {message && <div className="card p-3 text-sm">{message}</div>}

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="card p-4 space-y-3">
          <h2 className="text-sm font-semibold">New production</h2>
          <input className="input w-full" placeholder="Project title" value={title} onChange={(e) => setTitle(e.target.value)} />
          <input className="input w-full" placeholder="Topic or prompt" value={topic} onChange={(e) => setTopic(e.target.value)} />
          <select className="input w-full" value={format} onChange={(e) => setFormat(e.target.value)}>
            <option value="youtube_landscape">YouTube landscape</option>
            <option value="youtube_shorts">YouTube Shorts</option>
            <option value="instagram_reels">Instagram Reels</option>
            <option value="tiktok_vertical">TikTok vertical</option>
            <option value="documentary">Documentary</option>
            <option value="educational">Educational</option>
            <option value="cinematic">Cinematic</option>
            <option value="faceless">Faceless</option>
            <option value="marketing">Marketing</option>
          </select>
          <button className="btn btn-primary w-full" disabled={busy} onClick={() => void createProject()}>Create project</button>
        </div>

        <div className="card p-4 space-y-2">
          <h2 className="text-sm font-semibold">Hardware</h2>
          {hardware ? (
            <div className="text-xs space-y-1">
              <div>RAM: {Math.round((hardware.memory?.total_bytes || 0) / 1073741824 * 10) / 10} GB</div>
              <div>GPU: {hardware.gpu?.available ? hardware.gpu.gpus.map((g: any) => `${g.name} (${g.memory_total})`).join(", ") : "None detected"}</div>
              <div>FFmpeg: {hardware.ffmpeg?.ffmpeg_path && hardware.ffmpeg.ffmpeg_path !== "UNKNOWN" ? "Available" : "Missing"}</div>
              <div>NVENC: {hardware.ffmpeg?.has_nvenc ? "Available" : "Not available"}</div>
            </div>
          ) : <p className="text-xs muted">Loading...</p>}
        </div>

        <div className="card p-4 space-y-2">
          <h2 className="text-sm font-semibold">Production fallback</h2>
          <p className="text-xs muted">{providers?.fallback?.description}</p>
          <div className="text-xs">Paid API required: {providers?.fallback?.requires_paid_api ? "Yes" : "No"}</div>
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="card p-4 space-y-3">
          <h2 className="text-sm font-semibold">Engine router</h2>
          <div className="space-y-2">
            {engines.map((e) => (
              <div key={e.name} className="rounded-lg border p-3 text-xs" style={{ borderColor: "var(--border)" }}>
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold">{e.name}</span>
                  <span className="chip">{e.status}</span>
                </div>
                <div className="muted mt-1">{e.kind} · {e.license} · min {e.min_vram_gb} GB VRAM</div>
                <div className="mt-1 muted">{e.note}</div>
              </div>
            ))}
          </div>
        </div>

        <div className="card p-4 space-y-3">
          <h2 className="text-sm font-semibold">Projects</h2>
          <div className="space-y-2">
            {projects.length === 0 && <p className="text-xs muted">No projects yet.</p>}
            {projects.map((p) => (
              <button key={p.id} className="w-full rounded-lg border p-3 text-left text-xs" style={{ borderColor: "var(--border)" }}
                onClick={async () => setSelected(await api.videoAi.getProject(p.id))}>
                <div className="font-semibold">{p.title}</div>
                <div className="muted">{p.video_format} · {p.status}</div>
              </button>
            ))}
          </div>
        </div>
      </div>

      {selected && (
        <div className="card p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold">{selected.title}</h2>
              <p className="text-xs muted">{selected.video_format} · {selected.status}</p>
            </div>
            <div className="flex flex-wrap gap-2">
              <button className="btn btn-sm" disabled={busy} onClick={() => void runStep("script")}>Generate script</button>
              <button className="btn btn-sm" disabled={busy} onClick={() => void runStep("storyboard")}>Generate storyboard</button>
              <button className="btn btn-sm" disabled={busy} onClick={() => void runStep("generate")}>Generate shots</button>
              <button className="btn btn-sm" disabled={busy} onClick={() => void runStep("timeline")}>Build timeline</button>
            </div>
          </div>
          {selected.script && <pre className="whitespace-pre-wrap rounded-lg bg-[var(--surface-2)] p-3 text-xs">{selected.script}</pre>}
          <div className="space-y-2">
            {(selected.shots || []).map((s: any) => (
              <div key={s.id} className="rounded-lg border p-3 text-xs" style={{ borderColor: "var(--border)" }}>
                <div className="font-semibold">Shot {s.number} · {s.camera} · {s.motion}</div>
                <div className="mt-1">{s.description}</div>
                <div className="muted mt-1">Status: {s.status} · {s.duration}s</div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
