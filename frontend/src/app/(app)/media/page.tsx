"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function MediaPage() {
  const [assets, setAssets] = useState<any[]>([]);
  const [selected, setSelected] = useState<any>(null);
  const [detail, setDetail] = useState<any>(null);
  const [transcript, setTranscript] = useState<any>(null);
  const [frames, setFrames] = useState<any[]>([]);
  const [scenes, setScenes] = useState<any[]>([]);
  const [analysis, setAnalysis] = useState<any[]>([]);
  const [processing, setProcessing] = useState<any>(null);
  const [uploading, setUploading] = useState(false);

  const load = async () => {
    const data = await api.media.list();
    setAssets(Array.isArray(data) ? data : []);
  };

  useEffect(() => { load(); }, []);

  const onSelect = async (a: any) => {
    setSelected(a);
    const d = await api.media.get(a.id);
    setDetail(d);
    setTranscript(await api.media.transcript(a.id));
    setFrames(await api.media.frames(a.id));
    setScenes(await api.media.scenes(a.id));
    setAnalysis(await api.media.analysis(a.id));
    setProcessing(await api.media.processing(a.id));
  };

  const onUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (!f) return;
    setUploading(true);
    try {
      await api.media.upload(f);
      await load();
    } catch (err) {
      alert(String(err));
    } finally {
      setUploading(false);
    }
  };

  const runProcess = async () => {
    if (!selected) return;
    await api.media.process(selected.id, { operations: ["metadata", "audio_extraction", "transcription", "frame_extraction", "scene_detection", "video_analysis", "audio_analysis"] });
    await onSelect(selected);
  };

  return (
    <div className="p-6 space-y-4">
      <h1 className="text-2xl font-bold">Media Workspace</h1>
      <div className="flex items-center gap-3">
        <input type="file" onChange={onUpload} disabled={uploading} />
        {uploading && <span>Uploading...</span>}
      </div>
      <div className="grid grid-cols-3 gap-4">
        <div className="border rounded p-3">
          <h2 className="font-semibold mb-2">Assets</h2>
          <ul className="space-y-1">
            {assets.map((a) => (
              <li key={a.id}>
                <button className={`text-left w-full px-2 py-1 rounded ${selected?.id === a.id ? "bg-slate-200" : "hover:bg-slate-100"}`} onClick={() => onSelect(a)}>
                  {a.filename} <span className="text-xs text-slate-500">({a.status})</span>
                </button>
              </li>
            ))}
          </ul>
        </div>
        <div className="col-span-2 border rounded p-3 space-y-3">
          {!selected && <p>Select an asset.</p>}
          {selected && (
            <>
              <div className="flex items-center justify-between">
                <h2 className="font-semibold">{detail?.filename}</h2>
                <button className="px-3 py-1 bg-blue-600 text-white rounded" onClick={runProcess}>Process</button>
              </div>
              <div>
                <h3 className="font-medium">Metadata</h3>
                <pre className="text-xs bg-slate-50 p-2 rounded overflow-auto">{JSON.stringify(detail, null, 2)}</pre>
              </div>
              <div>
                <h3 className="font-medium">Transcript</h3>
                <p className="text-sm whitespace-pre-wrap">{transcript?.full_text || "none"}</p>
              </div>
              <div>
                <h3 className="font-medium">Frames ({frames.length})</h3>
                <div className="grid grid-cols-4 gap-2">
                  {frames.map((f) => (
                    <div key={f.id} className="text-xs">
                      <img src={`/api/v1/media/files/${f.storage_key}`} alt={f.id} className="w-full h-20 object-cover bg-slate-100" />
                      <div>{f.timestamp}s</div>
                    </div>
                  ))}
                </div>
              </div>
              <div>
                <h3 className="font-medium">Scenes ({scenes.length})</h3>
                <ul className="text-sm">
                  {scenes.map((s) => <li key={s.id}>{s.start}s - {s.end}s</li>)}
                </ul>
              </div>
              <div>
                <h3 className="font-medium">Analysis</h3>
                <pre className="text-xs bg-slate-50 p-2 rounded overflow-auto">{JSON.stringify(analysis, null, 2)}</pre>
              </div>
              <div>
                <h3 className="font-medium">Processing</h3>
                <pre className="text-xs bg-slate-50 p-2 rounded overflow-auto">{JSON.stringify(processing, null, 2)}</pre>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
