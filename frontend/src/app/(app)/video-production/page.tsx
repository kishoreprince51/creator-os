"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function VideoProductionPage() {
  const [status, setStatus] = useState<any>(null);
  const [health, setHealth] = useState<any>(null);
  const [runs, setRuns] = useState<any[]>([]);
  const [selected, setSelected] = useState<any>(null);

  const [inputPath, setInputPath] = useState("test_assets/clip.mp4");
  const [preset, setPreset] = useState("shorts");
  const [title, setTitle] = useState("");
  const [captionText, setCaptionText] = useState("");
  const [outputPath, setOutputPath] = useState("");

  const [busy, setBusy] = useState<string>("");
  const [error, setError] = useState<string>("");
  const [probeResult, setProbeResult] = useState<any>(null);
  const [sceneResult, setSceneResult] = useState<any>(null);

  const load = useCallback(async () => {
    try {
      const [s, h, r] = await Promise.all([
        api.videoProduction.status(),
        api.videoProduction.providerHealth(),
        api.videoProduction.pipelineRuns(),
      ]);
      setStatus(s);
      setHealth(h);
      setRuns(r);
    } catch (e: any) {
      setError(String(e?.message || e));
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  async function runAction(name: string, fn: () => Promise<any>, setter?: (v: any) => void) {
    setBusy(name);
    setError("");
    try {
      const result = await fn();
      if (setter) setter(result);
      await load();
      return result;
    } catch (e: any) {
      setError(String(e?.message || e));
      return null;
    } finally {
      setBusy("");
    }
  }

  function runPipeline() {
    if (!inputPath.trim()) { setError("Enter an input path inside media storage."); return; }
    const options: Record<string, any> = { preset, title: title || undefined };
    if (captionText.trim()) options.caption_text = captionText.trim();
    if (outputPath.trim()) options.output_path = outputPath.trim();
    void runAction("pipeline", async () => {
      const run = await api.videoProduction.pipelineRun({ input_path: inputPath.trim(), options });
      setSelected(run);
      return run;
    });
  }

  function runProbe() {
    void runAction("probe", () => api.videoProduction.probe(inputPath.trim()), setProbeResult);
  }

  function runScenes() {
    void runAction("scenes", () => api.videoProduction.detectScenes({ input_path: inputPath.trim() }), setSceneResult);
  }

  async function openRun(id: string) {
    setError("");
    try {
      setSelected(await api.videoProduction.pipelineRunGet(id));
    } catch (e: any) {
      setError(String(e?.message || e));
    }
  }

  return (
    <div className="space-y-6 p-6">
      <div>
        <h1 className="text-xl font-semibold">Video Production</h1>
        <p className="text-sm text-slate-600">
          Real FFmpeg pipeline: probe, scene detection, render, technical QA, compliance and Boss approval.
        </p>
      </div>

      {error ? (
        <div className="rounded border border-red-300 bg-red-50 p-3 text-sm text-red-700">{error}</div>
      ) : null}

      <div className="grid gap-4 md:grid-cols-2">
        <div className="rounded border p-4">
          <h2 className="mb-2 font-semibold">Run production pipeline</h2>
          <div className="space-y-2 text-sm">
            <label className="block">Input media path (inside media storage)
              <input className="mt-1 w-full rounded border px-2 py-1" value={inputPath}
                onChange={(e) => setInputPath(e.target.value)} placeholder="test_assets/clip.mp4" />
            </label>
            <label className="block">Output preset
              <select className="mt-1 w-full rounded border px-2 py-1" value={preset}
                onChange={(e) => setPreset(e.target.value)}>
                <option value="shorts">shorts (1080x1920)</option>
                <option value="reels">reels (1080x1920)</option>
                <option value="youtube">youtube (1920x1080)</option>
                <option value="square">square (1080x1080)</option>
                <option value="default">default (1920x1080)</option>
              </select>
            </label>
            <label className="block">Title (for compliance)
              <input className="mt-1 w-full rounded border px-2 py-1" value={title}
                onChange={(e) => setTitle(e.target.value)} />
            </label>
            <label className="block">Caption / script text (optional, burned as subtitles)
              <textarea className="mt-1 w-full rounded border px-2 py-1" rows={2} value={captionText}
                onChange={(e) => setCaptionText(e.target.value)} />
            </label>
            <label className="block">Custom output path (optional)
              <input className="mt-1 w-full rounded border px-2 py-1" value={outputPath}
                onChange={(e) => setOutputPath(e.target.value)} placeholder="renders/my_output.mp4" />
            </label>
            <div className="flex flex-wrap gap-2 pt-1">
              <button className="rounded bg-slate-900 px-3 py-1.5 text-white disabled:opacity-50"
                disabled={!!busy} onClick={runPipeline}>
                {busy === "pipeline" ? "Running..." : "Run pipeline"}
              </button>
              <button className="rounded border px-3 py-1.5 disabled:opacity-50"
                disabled={!!busy} onClick={runProbe}>
                {busy === "probe" ? "Probing..." : "Probe"}
              </button>
              <button className="rounded border px-3 py-1.5 disabled:opacity-50"
                disabled={!!busy} onClick={runScenes}>
                {busy === "scenes" ? "Detecting..." : "Detect scenes"}
              </button>
            </div>
          </div>
        </div>

        <div className="rounded border p-4">
          <h2 className="mb-2 font-semibold">Service and provider health</h2>
          <pre className="max-h-56 overflow-auto rounded bg-slate-50 p-2 text-xs">
            {JSON.stringify({ status: status ? "loaded" : "not loaded", health }, null, 2)}
          </pre>
        </div>
      </div>

      {probeResult ? (
        <div className="rounded border p-4">
          <h2 className="mb-2 font-semibold">Probe</h2>
          <pre className="max-h-56 overflow-auto rounded bg-slate-50 p-2 text-xs">
            {JSON.stringify(probeResult, null, 2)}
          </pre>
        </div>
      ) : null}

      {sceneResult ? (
        <div className="rounded border p-4">
          <h2 className="mb-2 font-semibold">Scene detection ({sceneResult.engine})</h2>
          <pre className="max-h-56 overflow-auto rounded bg-slate-50 p-2 text-xs">
            {JSON.stringify(sceneResult, null, 2)}
          </pre>
        </div>
      ) : null}

      <div className="grid gap-4 md:grid-cols-2">
        <div className="rounded border p-4">
          <h2 className="mb-2 font-semibold">Pipeline runs</h2>
          {runs.length === 0 ? (
            <p className="text-sm text-slate-500">No pipeline runs yet.</p>
          ) : (
            <ul className="space-y-1 text-sm">
              {runs.map((r) => (
                <li key={r.id}>
                  <button className="text-left hover:underline" onClick={() => openRun(r.id)}>
                    <span className="font-mono text-xs">{r.job_id?.slice(0, 8)}</span>{" "}
                    <span className="rounded bg-slate-100 px-1.5 py-0.5 text-xs">{r.status}</span>{" "}
                    <span className="text-slate-500">{r.input_path}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="rounded border p-4">
          <h2 className="mb-2 font-semibold">Selected run</h2>
          {!selected ? (
            <p className="text-sm text-slate-500">Run the pipeline or select a run to see artifacts and QA.</p>
          ) : (
            <div className="space-y-2 text-sm">
              <div><b>Status:</b> {selected.status}</div>
              <div><b>Output:</b> {selected.output_path || "-"}</div>
              <div><b>Approval:</b> {selected.approval_id ? `${selected.approval_id} (awaiting Boss approval)` : "-"}</div>
              {selected.error ? <div className="text-red-600"><b>Error:</b> {selected.error}</div> : null}
              <pre className="max-h-72 overflow-auto rounded bg-slate-50 p-2 text-xs">
                {JSON.stringify({ artifacts: selected.artifacts, qa_report: selected.qa_report, compliance: selected.compliance }, null, 2)}
              </pre>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
