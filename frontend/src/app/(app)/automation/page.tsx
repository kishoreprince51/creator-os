"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function AutomationPage() {
  const [status, setStatus] = useState<any>(null);
  const [cycles, setCycles] = useState<any[]>([]);
  const [reports, setReports] = useState<any[]>([]);
  const [memory, setMemory] = useState<any[]>([]);
  const [selectedCycle, setSelectedCycle] = useState<any>(null);
  const [selectedReport, setSelectedReport] = useState<any>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");

  const [topics, setTopics] = useState("");
  const [prohibited, setProhibited] = useState("");
  const [platforms, setPlatforms] = useState("youtube");
  const [spendingLimit, setSpendingLimit] = useState("0");
  const [frequency, setFrequency] = useState("1440");
  const [autoPublish, setAutoPublish] = useState(false);
  const [scheduleEnabled, setScheduleEnabled] = useState(false);
  const [runTopic, setRunTopic] = useState("");
  const [runPipeline, setRunPipeline] = useState("faceless");

  const load = useCallback(async () => {
    try {
      const [s, c, r, m] = await Promise.all([
        api.automation.status(),
        api.automation.cycles(),
        api.automation.reports(),
        api.automation.memory(),
      ]);
      setStatus(s);
      setCycles(c);
      setReports(r);
      setMemory(m);
      const p = s.policy;
      setTopics((p.allowed_topics || []).join(", "));
      setProhibited((p.prohibited_topics || []).join(", "));
      setPlatforms((p.platforms || ["youtube"]).join(", "));
      setSpendingLimit(String(p.spending_limit ?? 0));
      setFrequency(String(p.schedule?.interval_minutes ?? 1440));
      setAutoPublish(!!p.auto_publish_enabled);
      setScheduleEnabled(!!p.schedule?.enabled);
    } catch (e: any) {
      setError(String(e?.message || e));
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  async function act(name: string, fn: () => Promise<any>, onDone?: (v: any) => void) {
    setBusy(name);
    setError("");
    try {
      const res = await fn();
      if (onDone) onDone(res);
      await load();
    } catch (e: any) {
      setError(String(e?.message || e));
    } finally {
      setBusy("");
    }
  }

  const split = (s: string) => s.split(",").map((x) => x.trim()).filter(Boolean);

  function savePolicy() {
    const p = status?.policy;
    if (!p) return;
    void act("save", () => api.automation.updatePolicy(p.id, {
      allowed_topics: split(topics),
      prohibited_topics: split(prohibited),
      platforms: split(platforms),
      spending_limit: Number(spendingLimit) || 0,
      auto_publish_enabled: autoPublish,
      schedule: { interval_minutes: Number(frequency) || 1440, enabled: scheduleEnabled },
    }));
  }

  function runCycle() {
    void act("run", () => api.automation.runCycle({
      pipeline_type: runPipeline,
      topic: runTopic.trim() || undefined,
    }), (c) => setSelectedCycle(c));
  }

  const p = status?.policy;

  return (
    <div className="space-y-6 p-6">
      <div>
        <h1 className="text-xl font-semibold">Autonomous Production</h1>
        <p className="text-sm text-slate-600">
          Research, script, faceless video, QA, automatic publishing, analytics, memory and the Boss report.
        </p>
      </div>

      {error ? <div className="rounded border border-red-300 bg-red-50 p-3 text-sm text-red-700">{error}</div> : null}

      {p ? (
        <div className="rounded border p-4">
          <div className="mb-3 flex flex-wrap items-center gap-2">
            <h2 className="font-semibold">Policy</h2>
            <span className="chip">{p.auto_publish_enabled ? "Auto-publish on" : "Auto-publish off"}</span>
            {p.paused ? <span className="chip">Pipeline paused</span> : null}
            {p.publishing_paused ? <span className="chip">Publishing paused</span> : null}
            {p.pause_reason ? <span className="text-xs text-slate-500">{p.pause_reason}</span> : null}
            <div className="ml-auto flex flex-wrap gap-2">
              <button className="btn btn-sm" disabled={!!busy}
                onClick={() => void act("pauseAll", () => api.automation.pause(p.id, { scope: "all", reason: "Paused by Boss" }))}>
                Pause pipeline
              </button>
              <button className="btn btn-sm" disabled={!!busy}
                onClick={() => void act("resumeAll", () => api.automation.resume(p.id, { scope: "all" }))}>
                Resume pipeline
              </button>
              <button className="btn btn-sm" disabled={!!busy}
                onClick={() => void act("pausePub", () => api.automation.pause(p.id, { scope: "publishing", reason: "Publishing paused by Boss" }))}>
                Pause publishing
              </button>
              <button className="btn btn-sm" disabled={!!busy}
                onClick={() => void act("resumePub", () => api.automation.resume(p.id, { scope: "publishing" }))}>
                Resume publishing
              </button>
            </div>
          </div>

          <div className="grid gap-3 text-sm md:grid-cols-2">
            <label className="block">Allowed topics (comma separated)
              <input className="mt-1 w-full rounded border px-2 py-1" value={topics} onChange={(e) => setTopics(e.target.value)} />
            </label>
            <label className="block">Prohibited topics (comma separated)
              <input className="mt-1 w-full rounded border px-2 py-1" value={prohibited} onChange={(e) => setProhibited(e.target.value)} />
            </label>
            <label className="block">Platforms (comma separated: youtube, instagram)
              <input className="mt-1 w-full rounded border px-2 py-1" value={platforms} onChange={(e) => setPlatforms(e.target.value)} />
            </label>
            <label className="block">Spending limit (INR; 0 blocks paid providers)
              <input className="mt-1 w-full rounded border px-2 py-1" value={spendingLimit} onChange={(e) => setSpendingLimit(e.target.value)} />
            </label>
            <label className="block">Production frequency (minutes)
              <input className="mt-1 w-full rounded border px-2 py-1" value={frequency} onChange={(e) => setFrequency(e.target.value)} />
            </label>
            <div className="flex flex-col justify-center gap-2">
              <label className="flex items-center gap-2">
                <input type="checkbox" checked={autoPublish} onChange={(e) => setAutoPublish(e.target.checked)} />
                Allow automatic publishing after QA passes
              </label>
              <label className="flex items-center gap-2">
                <input type="checkbox" checked={scheduleEnabled} onChange={(e) => setScheduleEnabled(e.target.checked)} />
                Enable durable schedule
              </label>
            </div>
          </div>
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <button className="btn btn-primary btn-sm" disabled={!!busy} onClick={savePolicy}>
              {busy === "save" ? "Saving..." : "Save policy"}
            </button>
            <button className="btn btn-sm" disabled={!!busy}
              onClick={() => void act("tick", () => api.automation.tick(), (r) => { if (r?.cycles?.[0]?.id) void openCycle(r.cycles[0].id); })}>
              Run scheduler tick
            </button>
            <span className="text-xs text-slate-500">
              Next scheduled run: {p.schedule?.next_run_at || "not set"}
            </span>
          </div>
        </div>
      ) : null}

      <div className="grid gap-4 md:grid-cols-2">
        <div className="rounded border p-4">
          <h2 className="mb-2 font-semibold">Run a cycle now</h2>
          <div className="space-y-2 text-sm">
            <label className="block">Pipeline
              <select className="mt-1 w-full rounded border px-2 py-1" value={runPipeline} onChange={(e) => setRunPipeline(e.target.value)}>
                <option value="faceless">faceless (local, zero cost)</option>
                <option value="text_to_video">text_to_video (configured provider required)</option>
                <option value="image_to_video">image_to_video (configured provider required)</option>
              </select>
            </label>
            <label className="block">Topic (optional; must be allowed by policy)
              <input className="mt-1 w-full rounded border px-2 py-1" value={runTopic} onChange={(e) => setRunTopic(e.target.value)} />
            </label>
            <button className="btn btn-primary btn-sm" disabled={!!busy} onClick={runCycle}>
              {busy === "run" ? "Running cycle..." : "Run cycle"}
            </button>
          </div>
        </div>

        <div className="rounded border p-4">
          <h2 className="mb-2 font-semibold">Providers</h2>
          <div className="space-y-1 text-xs text-slate-600">
            <div>LLM: {status?.providers?.llm?.url} (scripts via LLM: {String(status?.providers?.llm?.enabled_for_scripts)})</div>
            <div>TTS: {status?.providers?.tts?.provider} (enabled: {String(status?.providers?.tts?.enabled)})</div>
            <div>Analytics: {JSON.stringify(status?.providers?.analytics)}</div>
            <div>Video engines:</div>
            {(status?.providers?.video_engines || []).map((e: any) => (
              <div key={e.name}>- {e.name}: {e.status}</div>
            ))}
            <div>Connected accounts: {(status?.providers?.publishing_accounts || []).length}</div>
          </div>
        </div>
      </div>

      <div className="rounded border p-4">
        <h2 className="mb-2 font-semibold">Cycles</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b">
                <th className="py-1 pr-2">Started</th><th className="py-1 pr-2">Pipeline</th>
                <th className="py-1 pr-2">Topic</th><th className="py-1 pr-2">Status</th>
                <th className="py-1 pr-2">QA</th><th className="py-1 pr-2">Publish</th><th className="py-1" />
              </tr>
            </thead>
            <tbody>
              {cycles.map((c) => (
                <tr key={c.id} className="border-b align-top">
                  <td className="py-1 pr-2">{c.started_at?.replace("T", " ").slice(0, 19)}</td>
                  <td className="py-1 pr-2">{c.pipeline_type}</td>
                  <td className="py-1 pr-2">{c.topic || "-"}</td>
                  <td className="py-1 pr-2">{c.status}</td>
                  <td className="py-1 pr-2">{c.decision || "-"}</td>
                  <td className="py-1 pr-2">
                    {(c.publish_results || []).map((r: any, i: number) => (
                      <div key={i}>{r.platform || "publish"}: {r.status} {r.reason ? `- ${r.reason}` : ""}</div>
                    ))}
                  </td>
                  <td className="py-1">
                    <button className="btn btn-sm" onClick={() => void openCycle(c.id)}>View</button>
                  </td>
                </tr>
              ))}
              {cycles.length === 0 ? <tr><td colSpan={7} className="py-2 text-slate-500">No cycles yet.</td></tr> : null}
            </tbody>
          </table>
        </div>
        {selectedCycle ? (
          <div className="mt-3 space-y-1 rounded bg-slate-50 p-3 text-xs">
            <div className="font-semibold">Cycle {selectedCycle.id}</div>
            {selectedCycle.error ? <div className="text-red-600">Error: {selectedCycle.error}</div> : null}
            {(selectedCycle.stages || []).map((s: any) => (
              <div key={s.key}>
                <span className="font-medium">{s.name}</span>: {s.status}
                {s.completed_at ? ` (${s.completed_at.slice(11, 19)})` : ""}
                {s.error ? ` - ${s.error}` : ""}
              </div>
            ))}
            {(selectedCycle.artifacts || []).map((a: any) => (
              <div key={a.id}>
                [{a.stage}] {a.kind}: {a.status} {a.storage_ref ? `(${a.storage_ref})` : ""}
              </div>
            ))}
          </div>
        ) : null}
      </div>

      <div className="rounded border p-4">
        <h2 className="mb-2 font-semibold">Boss reports</h2>
        <div className="space-y-2 text-xs">
          {reports.map((r) => (
            <div key={r.id} className="rounded border p-2">
              <div className="flex items-center gap-2">
                <span className="font-medium">{r.created_at?.replace("T", " ").slice(0, 19)}</span>
                <span>{r.summary}</span>
                <button className="btn btn-sm ml-auto"
                  onClick={() => void api.automation.report(r.id).then(setSelectedReport)}>Open</button>
              </div>
            </div>
          ))}
          {reports.length === 0 ? <div className="text-slate-500">No reports yet.</div> : null}
          {selectedReport ? (
            <pre className="mt-2 max-h-96 overflow-auto rounded bg-slate-50 p-3 text-[11px]">
              {JSON.stringify(selectedReport.report, null, 2)}
            </pre>
          ) : null}
        </div>
      </div>

      <div className="rounded border p-4">
        <h2 className="mb-2 font-semibold">Memory ({memory.length})</h2>
        <div className="space-y-1 text-xs">
          {memory.slice(0, 30).map((m) => (
            <div key={m.id} className="flex items-center gap-2">
              <span className="chip">{m.memory_type}</span>
              <span className="font-medium">{m.key}</span>
              <span className="text-slate-500">{(m.content || "").slice(0, 80)}</span>
              <span className="text-slate-400">via {m.provenance || "unknown"}</span>
              <button className="btn btn-sm ml-auto" onClick={() => void act("mem", () => api.automation.deleteMemory(m.id))}>
                Delete
              </button>
            </div>
          ))}
          {memory.length === 0 ? <div className="text-slate-500">No memory records yet.</div> : null}
        </div>
      </div>
    </div>
  );

  async function openCycle(id: string) {
    setError("");
    try {
      setSelectedCycle(await api.automation.cycle(id));
    } catch (e: any) {
      setError(String(e?.message || e));
    }
  }
}
