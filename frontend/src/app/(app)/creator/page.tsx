"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function CreatorPage() {
  const [projects, setProjects] = useState<any[]>([]);
  const [selected, setSelected] = useState<any>(null);
  const [brief, setBrief] = useState<any>(null);
  const [scripts, setScripts] = useState<any[]>([]);
  const [storyboards, setStoryboards] = useState<any[]>([]);
  const [models, setModels] = useState<any[]>([]);
  const [jobs, setJobs] = useState<any[]>([]);
  const [title, setTitle] = useState("");
  const [topic, setTopic] = useState("");

  const load = async () => {
    setProjects(await api.creator.listProjects());
    setModels(await api.creator.listModels());
    setJobs(await api.creator.listJobs());
  };
  useEffect(() => { load(); }, []);

  const create = async () => {
    const cp = await api.creator.createProject({ title, topic });
    setTitle(""); setTopic("");
    await load();
    setSelected(cp);
  };

  const onSelect = async (p: any) => {
    setSelected(p);
    setBrief(await api.creator.getBrief(p.id));
    setScripts(await api.creator.listScripts(p.id));
    setStoryboards(await api.creator.listStoryboards(p.id));
  };

  const genBrief = async () => {
    if (!selected) return;
    const b = await api.creator.createBrief(selected.id, {});
    setBrief(b);
  };
  const approveBrief = async () => {
    if (!selected) return;
    await api.creator.approveBrief(selected.id);
    setBrief(await api.creator.getBrief(selected.id));
  };
  const genScript = async () => {
    if (!selected) return;
    await api.creator.generateScript(selected.id, { style: "short" });
    setScripts(await api.creator.listScripts(selected.id));
  };
  const genStoryboard = async () => {
    if (!selected) return;
    await api.creator.generateStoryboard(selected.id);
    setStoryboards(await api.creator.listStoryboards(selected.id));
  };
  const genVoiceover = async (text: string) => {
    await api.creator.generateVoiceover({ text });
    setJobs(await api.creator.listJobs());
  };

  return (
    <div className="p-6 space-y-4">
      <h1 className="text-2xl font-bold">Creator Studio</h1>
      <div className="flex gap-2">
        <input className="border px-2 py-1" placeholder="Title" value={title} onChange={(e) => setTitle(e.target.value)} />
        <input className="border px-2 py-1" placeholder="Topic" value={topic} onChange={(e) => setTopic(e.target.value)} />
        <button className="px-3 py-1 bg-blue-600 text-white rounded" onClick={create}>Create Project</button>
      </div>
      <div className="grid grid-cols-3 gap-4">
        <div className="border rounded p-3">
          <h2 className="font-semibold mb-2">Projects</h2>
          <ul>
            {projects.map((p) => (
              <li key={p.id}><button className={`w-full text-left px-2 py-1 rounded ${selected?.id === p.id ? "bg-slate-200" : "hover:bg-slate-100"}`} onClick={() => onSelect(p)}>{p.title}</button></li>
            ))}
          </ul>
        </div>
        <div className="col-span-2 border rounded p-3 space-y-3">
          {!selected && <p>Select a project.</p>}
          {selected && (
            <>
              <h2 className="font-semibold">{selected.title}</h2>
              <div className="flex gap-2">
                <button className="px-2 py-1 bg-slate-200 rounded" onClick={genBrief}>Generate Brief</button>
                <button className="px-2 py-1 bg-slate-200 rounded" onClick={approveBrief}>Approve Brief</button>
                <button className="px-2 py-1 bg-slate-200 rounded" onClick={genScript}>Generate Script</button>
                <button className="px-2 py-1 bg-slate-200 rounded" onClick={genStoryboard}>Generate Storyboard</button>
              </div>
              {brief && brief.brief && (
                <div>
                  <h3 className="font-medium">Brief ({brief.status})</h3>
                  <pre className="text-xs bg-slate-50 p-2 rounded overflow-auto">{JSON.stringify(brief.brief?.content || brief.content, null, 2)}</pre>
                </div>
              )}
              {scripts.length > 0 && (
                <div>
                  <h3 className="font-medium">Scripts</h3>
                  {scripts.map((s) => (
                    <div key={s.id} className="border rounded p-2 mb-2">
                      <div className="font-medium">{s.title} v{s.version} ({s.status})</div>
                      <pre className="text-xs bg-slate-50 p-2 rounded overflow-auto">{JSON.stringify(s.content, null, 2)}</pre>
                    </div>
                  ))}
                </div>
              )}
              {storyboards.length > 0 && (
                <div>
                  <h3 className="font-medium">Storyboard</h3>
                  {storyboards.map((sb) => (
                    <div key={sb.id}>
                      {sb.scenes.map((sc: any) => (
                        <div key={sc.id} className="border rounded p-2 mb-2">
                          <div className="font-medium">Scene {sc.number}: {sc.title}</div>
                          <div className="text-sm">{sc.narration}</div>
                          <div className="text-xs text-slate-500">{sc.prompt}</div>
                          <button className="mt-1 px-2 py-1 bg-slate-200 rounded text-xs" onClick={() => genVoiceover(sc.narration || "")}>Voiceover</button>
                        </div>
                      ))}
                    </div>
                  ))}
                </div>
              )}
              <div>
                <h3 className="font-medium">Models</h3>
                <pre className="text-xs bg-slate-50 p-2 rounded overflow-auto">{JSON.stringify(models, null, 2)}</pre>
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
