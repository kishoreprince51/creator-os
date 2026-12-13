"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function ResearchPage() {
  const [tab, setTab] = useState("runs");
  const [runs, setRuns] = useState<any>(null);
  const [findings, setFindings] = useState<any>(null);
  const [reports, setReports] = useState<any[]>([]);
  const [sources, setSources] = useState<any[]>([]);
  const [gh, setGh] = useState<any>(null);
  const [models, setModels] = useState<any>(null);
  const [papers, setPapers] = useState<any>(null);
  const [query, setQuery] = useState("AI video generation");
  const [topic, setTopic] = useState("open-source AI video generation");
  const [err, setErr] = useState("");

  async function loadAll() {
    try {
      setRuns(await api.research.runs());
      setFindings(await api.research.findings());
      setReports(await api.research.reports());
      setSources(await api.research.sources());
    } catch (e: any) { setErr(e.message); }
  }
  useEffect(() => { loadAll(); }, []);

  async function createRun() {
    await api.research.createRun({ query: topic, days: 30 });
    loadAll();
  }
  async function runManager() {
    await api.manager.research(topic, 30);
    loadAll();
  }
  async function searchGh() {
    setGh(await api.research.githubSearch(query, 30));
  }
  async function searchModels() {
    setModels(await api.research.modelsSearch(query));
  }
  async function searchPapers() {
    setPapers(await api.research.papersSearch(query));
  }

  const tabs = ["runs", "github", "models", "papers", "findings", "reports", "sources"];

  return (
    <div className="space-y-4">
      <h2 className="text-2xl font-bold">Research Center</h2>
      {err && <p className="text-red-600">{err}</p>}
      <div className="flex gap-2 flex-wrap">
        {tabs.map((t) => (
          <button key={t} className={`rounded border px-3 py-1 text-sm ${tab === t ? "bg-slate-200" : ""}`} onClick={() => setTab(t)}>{t}</button>
        ))}
      </div>

      {tab === "runs" && (
        <div className="space-y-3">
          <div className="flex gap-2">
            <input className="rounded border p-2 flex-1" value={topic} onChange={(e) => setTopic(e.target.value)} />
            <button className="rounded bg-slate-900 px-4 py-2 text-white" onClick={createRun}>Start run</button>
            <button className="rounded border px-4 py-2" onClick={runManager}>Via manager</button>
          </div>
          <ul className="space-y-2">
            {(runs?.items || []).map((r: any) => (
              <li key={r.id} className="rounded border bg-white p-3">
                <div className="font-medium">{r.query}</div>
                <div className="text-sm text-slate-500">{r.status} · {r.date_from} → {r.date_to}</div>
                <div className="text-xs text-slate-400">{r.summary}</div>
              </li>
            ))}
          </ul>
        </div>
      )}

      {tab === "github" && (
        <div className="space-y-3">
          <div className="flex gap-2">
            <input className="rounded border p-2 flex-1" value={query} onChange={(e) => setQuery(e.target.value)} />
            <button className="rounded bg-slate-900 px-4 py-2 text-white" onClick={searchGh}>Search</button>
          </div>
          <ul className="space-y-2">
            {(gh?.items || []).map((r: any) => (
              <li key={r.full_name} className="rounded border bg-white p-3">
                <div className="font-medium">{r.full_name}</div>
                <div className="text-sm text-slate-500">{r.primary_language} · ★{r.stars} · {r.license_metadata?.spdx_id || r.license_metadata?.key || "no license"}</div>
                <div className="text-xs text-slate-400">{r.description}</div>
              </li>
            ))}
          </ul>
        </div>
      )}

      {tab === "models" && (
        <div className="space-y-3">
          <div className="flex gap-2">
            <input className="rounded border p-2 flex-1" value={query} onChange={(e) => setQuery(e.target.value)} />
            <button className="rounded bg-slate-900 px-4 py-2 text-white" onClick={searchModels}>Search</button>
          </div>
          <ul className="space-y-2">
            {(models?.items || []).map((m: any) => (
              <li key={m.model_id} className="rounded border bg-white p-3">
                <div className="font-medium">{m.model_id}</div>
                <div className="text-sm text-slate-500">{m.pipeline_tag} · {m.library_name}</div>
              </li>
            ))}
          </ul>
        </div>
      )}

      {tab === "papers" && (
        <div className="space-y-3">
          <div className="flex gap-2">
            <input className="rounded border p-2 flex-1" value={query} onChange={(e) => setQuery(e.target.value)} />
            <button className="rounded bg-slate-900 px-4 py-2 text-white" onClick={searchPapers}>Search</button>
          </div>
          <ul className="space-y-2">
            {(papers?.items || []).map((p: any) => (
              <li key={p.external_id} className="rounded border bg-white p-3">
                <div className="font-medium">{p.title}</div>
                <div className="text-xs text-slate-400">{p.author}</div>
              </li>
            ))}
          </ul>
        </div>
      )}

      {tab === "findings" && (
        <ul className="space-y-2">
          {(findings?.items || []).map((f: any) => (
            <li key={f.id} className="rounded border bg-white p-3">
              <div className="font-medium">{f.title}</div>
              <div className="text-sm text-slate-500">{f.evidence_type} · {f.confidence} · {f.relevance_score}</div>
              <div className="text-xs text-slate-400">{f.url}</div>
            </li>
          ))}
        </ul>
      )}

      {tab === "reports" && (
        <ul className="space-y-2">
          {(reports || []).map((r: any) => (
            <li key={r.id} className="rounded border bg-white p-3">
              <div className="font-medium">{r.title}</div>
              <div className="text-sm text-slate-500">{r.approval_status} · {r.generated_at}</div>
            </li>
          ))}
        </ul>
      )}

      {tab === "sources" && (
        <ul className="space-y-2">
          {(sources || []).map((s: any) => (
            <li key={s.id} className="rounded border bg-white p-3">
              <div className="font-medium">{s.name} ({s.connector_type})</div>
              <div className="text-sm text-slate-500">available: {String(s.available)} · auth: {String(s.authenticated)} · {s.status_reason}</div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}