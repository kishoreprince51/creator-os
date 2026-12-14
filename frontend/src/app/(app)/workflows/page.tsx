"use client";
import { Suspense, useCallback, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { api } from "@/lib/api";
import { CommandComposer } from "@/components/CommandComposer";
import { Card, CardHeader, Empty, ErrorNote, Loading, PageHeader, StatusChip, timeAgo } from "@/components/ui";
import { IconCheck, IconClock, IconAlert, IconPlay, IconRefresh, IconX } from "@/components/icons";

function WorkflowsInner() {
  const params = useSearchParams();
  const router = useRouter();
  const selectedId = params.get("run");
  const [items, setItems] = useState<any[]>([]);
  const [detail, setDetail] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const [resuming, setResuming] = useState(false);

  const loadList = useCallback(async () => {
    try { setItems(await api.workflows.list()); } catch (e: any) { setErr(String(e?.message || e)); }
    finally { setLoading(false); }
  }, []);

  const loadDetail = useCallback(async (id: string) => {
    try { setDetail(await api.workflows.get(id)); } catch (e: any) { setErr(String(e?.message || e)); }
  }, []);

  useEffect(() => { void loadList(); }, [loadList]);
  useEffect(() => {
    if (!selectedId) { setDetail(null); return; }
    void loadDetail(selectedId);
    const t = setInterval(async () => {
      await loadDetail(selectedId);
      await loadList();
    }, 3500);
    return () => clearInterval(t);
  }, [selectedId, loadDetail, loadList]);

  async function resume() {
    if (!detail) return;
    setResuming(true);
    try { setDetail(await api.workflows.resume(detail.id)); await loadList(); }
    catch (e: any) { setErr(String(e?.message || e)); }
    finally { setResuming(false); }
  }

  if (loading) return <Loading label="Loading workflows" />;

  return (
    <div className="space-y-5 animate-in">
      <PageHeader title="Workflows" subtitle="Every command becomes a persisted, dependency-ordered pipeline.">
        <button className="btn btn-sm" onClick={() => { void loadList(); if (selectedId) void loadDetail(selectedId); }} type="button">
          <IconRefresh className="h-3.5 w-3.5" /> Refresh
        </button>
      </PageHeader>

      <CommandComposer compact />
      {err && <ErrorNote message={err} onRetry={() => void loadList()} />}

      <div className="grid gap-4 lg:grid-cols-[340px_1fr]">
        <Card className="overflow-hidden">
          <CardHeader title="Recent runs" subtitle={`${items.length} workflow(s)`} />
          {items.length === 0 ? (
            <Empty title="No workflows yet" hint="Run a command above to start the first production." />
          ) : (
            <ul className="max-h-[640px] divide-y overflow-y-auto" style={{ borderColor: "var(--border)" }}>
              {items.map((w) => (
                <li key={w.id}>
                  <button type="button" onClick={() => router.push(`/workflows?run=${w.id}`)}
                    className="w-full px-4 py-3 text-left transition-colors hover:bg-[var(--surface-2)]"
                    style={w.id === selectedId ? { background: "var(--surface-2)" } : undefined}>
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate text-[12.5px] font-medium">{w.title}</span>
                      <StatusChip status={w.status} />
                    </div>
                    <div className="mt-1 truncate text-[11px] faint">
                      {w.content_type?.replaceAll("_", " ")} · {w.language?.toUpperCase()} · {timeAgo(w.started_at)}
                    </div>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Card>

        {detail ? (
          <div className="space-y-4">
            <Card>
              <div className="flex flex-wrap items-start justify-between gap-3 border-b px-5 py-4" style={{ borderColor: "var(--border)" }}>
                <div className="min-w-0">
                  <h2 className="text-[15px] font-semibold">{detail.title}</h2>
                  <p className="mt-1 max-w-2xl text-[12px] muted">“{detail.instruction}”</p>
                  <div className="mt-2 flex flex-wrap items-center gap-1.5">
                    <StatusChip status={detail.status} />
                    <span className="chip">{detail.content_type?.replaceAll("_", " ")}</span>
                    <span className="chip">{detail.language?.toUpperCase()}</span>
                    <span className="chip">{detail.target_duration}s</span>
                    {(detail.platforms || []).map((p: string) => <span key={p} className="chip chip-info">{p}</span>)}
                    <span className="chip">plan: {detail.plan_source}</span>
                  </div>
                </div>
                <div className="flex gap-2">
                  {["BLOCKED", "FAILED"].includes(detail.status) && (
                    <button className="btn btn-primary btn-sm" onClick={() => void resume()} disabled={resuming} type="button">
                      <IconRefresh className="h-3.5 w-3.5" /> {resuming ? "Running…" : "Resume workflow"}
                    </button>
                  )}
                </div>
              </div>
              {detail.blockers?.length > 0 && (
                <div className="mx-5 mt-4 rounded-lg px-4 py-3 text-[12px]" style={{ background: "var(--warn-soft)", color: "var(--warn)" }}>
                  <IconAlert className="mr-1 inline h-3.5 w-3.5" />
                  <b>{detail.blockers[0].stage}:</b> {detail.blockers[0].reason}
                </div>
              )}
              <div className="space-y-2 p-4">
                {detail.stages.map((s: any, i: number) => (
                  <StageRow key={s.id} stage={s} index={i} />
                ))}
              </div>
            </Card>

            <Card>
              <CardHeader title="Execution history" subtitle="Stage tasks are persisted as CreatorOS tasks" />
              <div className="grid gap-2 p-4 sm:grid-cols-2">
                {detail.stages.map((s: any) => (
                  <div key={s.id} className="rounded-lg border px-3 py-2 text-[11.5px]" style={{ borderColor: "var(--border)" }}>
                    <div className="flex items-center justify-between">
                      <b>{s.name}</b><StatusChip status={s.status} />
                    </div>
                    <div className="mt-1 faint">
                      agent: {s.agent_key || "system"} · started {timeAgo(s.started_at)}
                      {s.completed_at ? ` · finished ${timeAgo(s.completed_at)}` : ""}
                    </div>
                    {s.error_message && <div className="mt-1" style={{ color: "var(--danger)" }}>{s.error_message}</div>}
                  </div>
                ))}
              </div>
            </Card>
          </div>
        ) : (
          <Card><Empty title="Select a workflow" hint="Pick a run on the left to see every stage, its output and its blockers." /></Card>
        )}
      </div>
    </div>
  );
}

function StageRow({ stage, index }: { stage: any; index: number }) {
  const [open, setOpen] = useState(false);
  const icon = stage.status === "SUCCEEDED" ? <IconCheck className="h-3.5 w-3.5" style={{ color: "var(--ok)" }} />
    : stage.status === "RUNNING" ? <IconPlay className="h-3.5 w-3.5" style={{ color: "var(--info)" }} />
      : stage.status === "BLOCKED" ? <IconAlert className="h-3.5 w-3.5" style={{ color: "var(--warn)" }} />
        : stage.status === "FAILED" ? <IconX className="h-3.5 w-3.5" style={{ color: "var(--danger)" }} />
          : <IconClock className="h-3.5 w-3.5 faint" />;
  const out = stage.output || {};
  const hasOutput = Object.keys(out).length > 0;
  return (
    <div className="rounded-lg border" style={{ borderColor: "var(--border)" }}>
      <button type="button" className="flex w-full items-center gap-3 px-3.5 py-2.5 text-left" onClick={() => hasOutput && setOpen(!open)}>
        <span className="w-4 text-[10.5px] faint">{String(index + 1).padStart(2, "0")}</span>
        {icon}
        <span className="min-w-0 flex-1">
          <span className="text-[12.5px] font-medium">{stage.name}</span>
          {stage.error_message && <span className="ml-2 truncate text-[11px]" style={{ color: "var(--warn)" }}>{stage.error_message}</span>}
        </span>
        <span className="chip">{stage.agent_key || "system"}</span>
        {hasOutput && <span className="text-[10px] faint">{open ? "hide" : "output"}</span>}
      </button>
      {open && (
        <pre className="max-h-64 overflow-auto border-t px-4 py-3 text-[10.5px] leading-relaxed"
          style={{ borderColor: "var(--border)", background: "var(--surface-2)", color: "var(--text-muted)" }}>
          {JSON.stringify(out, null, 2).slice(0, 4000)}
        </pre>
      )}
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
