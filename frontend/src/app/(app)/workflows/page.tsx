"use client";
import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { api } from "@/lib/api";
import { CommandComposer } from "@/components/CommandComposer";
import { WorkflowPipeline, stageTone } from "@/components/WorkflowPipeline";
import { Card, CardHeader, Empty, ErrorNote, Loading, PageHeader, StatusChip, timeAgo } from "@/components/ui";
import {
  IconAlert, IconClock, IconPlay, IconRefresh, IconX,
} from "@/components/icons";

function WorkflowsInner() {
  const params = useSearchParams();
  const router = useRouter();
  const selectedId = params.get("run");
  const [items, setItems] = useState<any[]>([]);
  const [detail, setDetail] = useState<any>(null);
  const [stageKey, setStageKey] = useState<string | null>(null);
  const [task, setTask] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState<"" | "resume" | "cancel">("");

  const loadList = useCallback(async () => {
    try { setItems(await api.workflows.list()); } catch (e: any) { setErr(String(e?.message || e)); }
    finally { setLoading(false); }
  }, []);

  const loadDetail = useCallback(async (id: string) => {
    try {
      const d = await api.workflows.get(id);
      setDetail(d);
      setStageKey((prev) => prev && d.stages.some((s: any) => s.key === prev) ? prev : (d.current_stage || d.stages[0]?.key || null));
    } catch (e: any) { setErr(String(e?.message || e)); }
  }, []);

  useEffect(() => { void loadList(); }, [loadList]);
  useEffect(() => {
    if (!selectedId) { setDetail(null); return; }
    setStageKey(null); setTask(null);
    void loadDetail(selectedId);
    const t = setInterval(async () => {
      await loadDetail(selectedId);
      await loadList();
    }, 3000);
    return () => clearInterval(t);
  }, [selectedId, loadDetail, loadList]);

  const stage = useMemo(() => detail?.stages?.find((s: any) => s.key === stageKey), [detail, stageKey]);

  // Load the real task for the selected stage to show its execution events.
  useEffect(() => {
    if (!detail || !stageKey) { setTask(null); return; }
    const found = detail.stages.find((s: any) => s.key === stageKey);
    if (!found) return;
    // Task ids are stored in the run tasks; find by task_type through the stage list endpoint.
    api.tasks.list({ task_type: `STAGE_${stageKey.toUpperCase()}`, page_size: 50 })
      .then(async (r) => {
        const match = (r.items || []).find((t: any) => t.input_payload?.workflow_id === detail.id);
        if (match) setTask(await api.tasks.get(match.id));
        else setTask(null);
      })
      .catch(() => setTask(null));
  }, [detail, stageKey]);

  async function act(kind: "resume" | "cancel") {
    if (!detail) return;
    setBusy(kind); setErr("");
    try {
      if (kind === "resume") setDetail(await api.workflows.resume(detail.id));
      else setDetail(await api.workflows.cancel(detail.id));
      await loadList();
    } catch (e: any) { setErr(String(e?.message || e)); }
    finally { setBusy(""); }
  }

  if (loading) return <Loading label="Loading workflows" />;

  const canResume = detail && ["BLOCKED", "FAILED"].includes(detail.status);
  const canCancel = detail && !["COMPLETED", "CANCELLED", "FAILED", "BLOCKED"].includes(detail.status);

  return (
    <div className="space-y-5 animate-in">
      <PageHeader title="Workflows" subtitle="Watch every stage move from research to publishing. Blocked stages show the exact fix.">
        <button className="btn btn-sm" type="button" onClick={() => { void loadList(); if (selectedId) void loadDetail(selectedId); }}>
          <IconRefresh className="h-3.5 w-3.5" /> Refresh
        </button>
      </PageHeader>

      <CommandComposer compact />
      {err && <ErrorNote message={err} onRetry={() => void loadList()} />}

      <div className="grid gap-4 xl:grid-cols-[300px_1fr]">
        <Card className="overflow-hidden">
          <CardHeader title="Runs" subtitle={`${items.length} total`} />
          {items.length === 0 ? (
            <Empty title="No workflows yet" hint="Run a command above to start the first production." />
          ) : (
            <ul className="max-h-[680px] divide-y overflow-y-auto" style={{ borderColor: "var(--border)" }}>
              {items.map((w) => {
                const done = w.stages.filter((s: any) => s.status === "SUCCEEDED").length;
                const pct = Math.round((done / Math.max(1, w.stages.length)) * 100);
                return (
                  <li key={w.id}>
                    <button type="button" onClick={() => router.push(`/workflows?run=${w.id}`)}
                      className="w-full px-4 py-3 text-left transition-colors hover:bg-[var(--surface-2)]"
                      style={w.id === selectedId ? { background: "var(--surface-2)" } : undefined}>
                      <div className="flex items-start justify-between gap-2">
                        <span className="line-clamp-2 text-[12.5px] font-medium leading-snug">{w.title}</span>
                        <StatusChip status={w.status} />
                      </div>
                      <div className="mt-1.5 flex items-center gap-2">
                        <div className="h-1 flex-1 overflow-hidden rounded-full" style={{ background: "var(--surface-3)" }}>
                          <div className="h-full rounded-full" style={{ width: `${pct}%`, background: w.status === "BLOCKED" ? "var(--warn)" : "var(--accent)" }} />
                        </div>
                        <span className="text-[10px] faint">{done}/{w.stages.length}</span>
                      </div>
                      <div className="mt-1 truncate text-[10.5px] faint">
                        {w.content_type?.replaceAll("_", " ")} · {w.language?.toUpperCase()} · {timeAgo(w.started_at)}
                      </div>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </Card>

        {detail ? (
          <div className="space-y-4">
            <Card>
              <div className="flex flex-wrap items-start justify-between gap-3 border-b px-5 py-4" style={{ borderColor: "var(--border)" }}>
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="text-[15px] font-semibold tracking-tight">{detail.title}</h2>
                    <StatusChip status={detail.status} />
                  </div>
                  <p className="mt-1 max-w-2xl text-[12px] muted">“{detail.instruction}”</p>
                  <div className="mt-2 flex flex-wrap items-center gap-1.5">
                    <span className="chip">{detail.content_type?.replaceAll("_", " ")}</span>
                    <span className="chip">{detail.language?.toUpperCase()}</span>
                    <span className="chip">{detail.target_duration}s</span>
                    {(detail.platforms || []).map((p: string) => <span key={p} className="chip chip-info">{p}</span>)}
                    <span className="chip">plan: {detail.plan_source}</span>
                  </div>
                </div>
                <div className="flex gap-2">
                  {canResume && (
                    <button className="btn btn-primary btn-sm" onClick={() => void act("resume")} disabled={!!busy} type="button">
                      <IconRefresh className="h-3.5 w-3.5" /> {busy === "resume" ? "Running…" : "Resume"}
                    </button>
                  )}
                  {canCancel && (
                    <button className="btn btn-sm" onClick={() => void act("cancel")} disabled={!!busy} type="button">
                      <IconX className="h-3.5 w-3.5" /> {busy === "cancel" ? "Stopping…" : "Cancel"}
                    </button>
                  )}
                </div>
              </div>

              {detail.blockers?.length > 0 && (
                <div className="mx-5 mt-4 flex items-start gap-2.5 rounded-xl px-4 py-3 text-[12px]"
                  style={{ background: "var(--warn-soft)", color: "var(--warn)" }}>
                  <IconAlert className="mt-0.5 h-4 w-4 shrink-0" />
                  <div><b className="capitalize">{detail.blockers[0].stage}:</b> {detail.blockers[0].reason}</div>
                </div>
              )}

              <div className="overflow-x-auto px-5 py-5">
                <WorkflowPipeline stages={detail.stages} selectedKey={stageKey} onSelect={setStageKey} />
              </div>
            </Card>

            <div className="grid gap-4 lg:grid-cols-[1fr_320px]">
              <Card>
                <CardHeader title={stage ? `${stage.name} — stage detail` : "Stage detail"}
                  subtitle={stage ? `agent: ${stage.agent_key || "system"} · ${stage.status.toLowerCase()}` : "Select a stage in the pipeline"} />
                {stage ? (
                  <div className="space-y-3 p-4">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className={`chip ${stageTone(stage.status)}`}>{stage.status}</span>
                      {stage.started_at && <span className="chip"><IconClock className="h-3 w-3" /> started {timeAgo(stage.started_at)}</span>}
                      {stage.completed_at && <span className="chip">finished {timeAgo(stage.completed_at)}</span>}
                      {stage.progress > 0 && <span className="chip">{stage.progress}%</span>}
                    </div>
                    {stage.error_message && (
                      <div className="rounded-lg px-3.5 py-2.5 text-[12px]" style={{ background: "var(--danger-soft)", color: "var(--danger)" }}>
                        <b>{stage.error_code}</b> — {stage.error_message}
                      </div>
                    )}
                    {Object.keys(stage.output || {}).length > 0 ? (
                      <div>
                        <div className="mb-1.5 text-[11px] font-medium faint">Stage output</div>
                        <pre className="max-h-72 overflow-auto rounded-xl border px-4 py-3 text-[10.5px] leading-relaxed"
                          style={{ borderColor: "var(--border)", background: "var(--surface-2)", color: "var(--text-muted)" }}>
                          {JSON.stringify(stage.output, null, 2).slice(0, 6000)}
                        </pre>
                      </div>
                    ) : (
                      <Empty title="No output yet" hint="This stage has not produced an output." />
                    )}
                  </div>
                ) : (
                  <Empty title="Select a stage" hint="Click any node in the pipeline to see its output." />
                )}
              </Card>

              <Card>
                <CardHeader title="Execution history" subtitle={task ? "Task events for this stage" : "Event log"} />
                <div className="p-4">
                  {task?.events?.length ? (
                    <ol className="relative space-y-3 border-l pl-4" style={{ borderColor: "var(--border)" }}>
                      {task.events.map((e: any) => (
                        <li key={e.id} className="relative">
                          <span className="absolute -left-[21px] top-1.5 h-2.5 w-2.5 rounded-full border-2"
                            style={{ borderColor: "var(--accent)", background: "var(--surface)" }} />
                          <div className="text-[11.5px] font-medium">{e.event_type} <span className="faint">· {e.actor_type}</span></div>
                          <div className="text-[10.5px] muted">{e.message || "—"}</div>
                          <div className="text-[10px] faint">{timeAgo(e.created_at)}</div>
                        </li>
                      ))}
                    </ol>
                  ) : (
                    <p className="text-[11.5px] muted">
                      {task ? "No events recorded for this task yet." : "Events appear for the selected stage once its task exists."}
                    </p>
                  )}
                  <div className="mt-4 border-t pt-3" style={{ borderColor: "var(--border)" }}>
                    <div className="mb-2 text-[11px] font-medium faint">All stages</div>
                    <ul className="space-y-1.5">
                      {detail.stages.map((s: any, i: number) => (
                        <li key={s.id}>
                          <button type="button" onClick={() => setStageKey(s.key)}
                            className="flex w-full items-center justify-between gap-2 rounded-lg px-2 py-1.5 text-left text-[11.5px] hover:bg-[var(--surface-2)]"
                            style={stageKey === s.key ? { background: "var(--surface-2)" } : undefined}>
                            <span className="truncate">{i + 1}. {s.name}</span>
                            <span className={`chip ${stageTone(s.status)}`}>{s.status === "SUCCEEDED" ? "done" : s.status.toLowerCase().replaceAll("_", " ")}</span>
                          </button>
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              </Card>
            </div>
          </div>
        ) : (
          <Card><Empty title="Select a workflow" hint="Pick a run on the left to see the connected stage pipeline, live progress, outputs and controls." /></Card>
        )}
      </div>
    </div>
  );
}

export default function WorkflowsPage() {
  return (
    <Suspense fallback={<Loading label="Loading workflows" />}>
      <WorkflowsInner />
    </Suspense>
  );
}
