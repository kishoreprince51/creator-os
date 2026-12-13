"use client";
import { useState } from "react";
import { api } from "@/lib/api";

export default function ManagerPage() {
  const [instruction, setInstruction] = useState("research trends and create video then publish");
  const [result, setResult] = useState<any>(null);
  const [err, setErr] = useState("");

  async function submit() {
    setErr("");
    try { setResult(await api.manager.instruct(instruction)); } catch (e: any) { setErr(e.message); }
  }

  return (
    <div className="space-y-4">
      <h2 className="text-2xl font-bold">Manager Agent</h2>
      {err && <p className="text-red-600">{err}</p>}
      <textarea className="w-full rounded border p-2" rows={4} value={instruction} onChange={(e) => setInstruction(e.target.value)} />
      <button className="rounded bg-slate-900 px-4 py-2 text-white" onClick={submit}>Plan instruction</button>
      {result && (
        <div className="rounded border bg-white p-3">
          <div className="font-medium">Parent task: {result.parent_task_id} ({result.status})</div>
          <ul className="mt-2 space-y-1 text-sm">
            {result.subtasks?.map((s: any) => (
              <li key={s.id}>{s.task_type} — {s.status} {s.error_code ? `(${s.error_code})` : ""}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}