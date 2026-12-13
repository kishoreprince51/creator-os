"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function EditorPage() {
  const [projects, setProjects] = useState<any[]>([]);
  const [selected, setSelected] = useState<any>(null);
  const [timeline, setTimeline] = useState<any>(null);
  const [name, setName] = useState("");
  const [jobs, setJobs] = useState<any[]>([]);

  const load = async () => {
    setProjects(await api.editor.listProjects());
    setJobs(await api.editor.listJobs());
  };
  useEffect(() => { load(); }, []);

  const create = async () => {
    const p = await api.editor.createProject({ name: name || "Editor Project" });
    setName("");
    await load();
    const full = await api.editor.getProject(p.id);
    setSelected(full);
    setTimeline(full.timelines?.[0]);
  };

  const onSelect = async (p: any) => {
    const full = await api.editor.getProject(p.id);
    setSelected(full);
    setTimeline(full.timelines?.[0]);
  };

  const addVideoTrack = async () => {
    if (!timeline) return;
    await api.editor.addTrack(timeline.id, { track_type: "video", name: "Video 1" });
    const t = await api.editor.getTimeline(timeline.id);
    setTimeline(t);
  };

  const addClip = async (trackId: string, assetId: string) => {
    if (!timeline) return;
    await api.editor.addClip(trackId, { track_id: trackId, asset_id: assetId, timeline_start: 0, duration: 5 });
    const t = await api.editor.getTimeline(timeline.id);
    setTimeline(t);
  };

  const render = async () => {
    if (!timeline) return;
    const job = await api.editor.render(timeline.id, "landscape");
    await load();
    alert("Render job: " + job.status + (job.error ? " - " + job.error : ""));
  };

  return (
    <div className="p-6 space-y-4">
      <h1 className="text-2xl font-bold">Video Editor</h1>
      <div className="flex gap-2">
        <input className="border px-2 py-1" placeholder="Project name" value={name} onChange={(e) => setName(e.target.value)} />
        <button className="px-3 py-1 bg-blue-600 text-white rounded" onClick={create}>Create Project</button>
      </div>
      <div className="grid grid-cols-3 gap-4">
        <div className="border rounded p-3">
          <h2 className="font-semibold mb-2">Projects</h2>
          <ul>
            {projects.map((p) => (
              <li key={p.id}><button className={`w-full text-left px-2 py-1 rounded ${selected?.id === p.id ? "bg-slate-200" : "hover:bg-slate-100"}`} onClick={() => onSelect(p)}>{p.name}</button></li>
            ))}
          </ul>
        </div>
        <div className="col-span-2 border rounded p-3 space-y-3">
          {!selected && <p>Select a project.</p>}
          {selected && timeline && (
            <>
              <div className="flex gap-2">
                <button className="px-2 py-1 bg-slate-200 rounded" onClick={addVideoTrack}>Add Video Track</button>
                <button className="px-2 py-1 bg-slate-200 rounded" onClick={render}>Render</button>
              </div>
              <div>
                <h3 className="font-medium">Timeline v{timeline.version} ({timeline.duration}s)</h3>
                <pre className="text-xs bg-slate-50 p-2 rounded overflow-auto">{JSON.stringify(timeline.data, null, 2)}</pre>
              </div>
              <div>
                <h3 className="font-medium">Jobs</h3>
                <pre className="text-xs bg-slate-50 p-2 rounded overflow-auto">{JSON.stringify(jobs, null, 2)}</pre>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
