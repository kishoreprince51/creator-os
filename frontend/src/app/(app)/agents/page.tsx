"use client";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";
import { Card, CardHeader, Drawer, Empty, ErrorNote, Loading, PageHeader, Stat, StatusChip, timeAgo } from "@/components/ui";
import { IconActivity, IconAlert, IconClock, IconSearch, IconUsers } from "@/components/icons";

const GROUPS: { label: string; keys: string[] }[] = [
  { label: "Research and planning", keys: ["researcher"] },
  { label: "Creative production", keys: ["creator", "media_ingestion", "video_analysis", "video_creator"] },
  {
    label: "Governance and safety",
    keys: ["rights", "disclosure", "provenance", "originality", "compliance_review", "content_safety",
      "hate_speech", "violence", "sexual_content", "criminal", "audio_mod", "visual_mod", "metadata_mod", "safety_review"],
  },
  { label: "Quality, publishing and insight", keys: ["qa", "publishing", "analytics"] },
];

export default function WorkforcePage() {
  const [agents, setAgents] = useState<any[]>([]);
  const [q, setQ] = useState("");
  const [selected, setSelected] = useState<any>(null);
  const [activity, setActivity] = useState<any>(null);
  const [activityLoading, setActivityLoading] = useState(false);
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try { setAgents(await api.agents.list()); } catch (e: any) { setErr(String(e?.message || e)); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { void load(); }, [load]);
  useEffect(() => {
    const t = setInterval(async () => {
      try { setAgents(await api.agents.list()); } catch { /* keep last known list */ }
    }, 10000);
    return () => clearInterval(t);
  }, []);

  async function openAgent(a: any) {
    setSelected(a); setActivity(null); setActivityLoading(true);
    try { setActivity(await api.agents.activity(a.id)); }
    catch (e: any) { setErr(String(e?.message || e)); }
    finally { setActivityLoading(false); }
  }

  async function toggle(a: any) {
    setBusy(true);
    try {
      if (a.status === "ACTIVE") await api.agents.deactivate(a.id);
      else await api.agents.activate(a.id);
      await load();
      if (selected?.id === a.id) await openAgent({ ...a, status: a.status === "ACTIVE" ? "INACTIVE" : "ACTIVE" });
    } catch (e: any) { setErr(String(e?.message || e)); }
    finally { setBusy(false); }
  }

  const manager = agents.find((a) => a.agent_key === "manager");
  const team = useMemo(() => agents.filter((a) => a.agent_key !== "manager"), [agents]);
  const grouped = useMemo(() => {
    const filter = (a: any) => !q || (a.name + a.agent_key + (a.capabilities || []).join(" ")).toLowerCase().includes(q.toLowerCase());
    const used = new Set<string>();
    const out = GROUPS.map((g) => {
      const items = team.filter((a) => g.keys.includes(a.agent_key) && filter(a));
      items.forEach((a) => used.add(a.agent_key));
      return { ...g, items };
    }).filter((g) => g.items.length > 0);
    const others = team.filter((a) => !used.has(a.agent_key) && filter(a));
    if (others.length) out.push({ label: "Other agents", keys: [], items: others });
    return out;
  }, [team, q]);

  if (loading) return <Loading label="Loading workforce" />;

  const active = agents.filter((a) => a.status === "ACTIVE").length;
  const errors = agents.filter((a) => a.health_status === "UNHEALTHY").length;

  return (
    <div className="space-y-5 animate-in">
      <PageHeader title="AI Workforce" subtitle="The Manager assigns work. Each agent card shows its real status, task and history.">
        <div className="relative">
          <IconSearch className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 faint" />
          <input className="input w-56 pl-8" placeholder="Search agents or skills" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search agents" />
        </div>
        <button className="btn btn-sm" type="button" onClick={async () => { await api.agents.resumeAll(); await load(); }}>Resume all</button>
        <button className="btn btn-sm" type="button" onClick={async () => { await api.agents.pauseAll(); await load(); }}>Pause all</button>
      </PageHeader>

      {err && <ErrorNote message={err} onRetry={() => void load()} />}

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Registered agents" value={agents.length} hint="from the backend registry" />
        <Stat label="Active" value={active} tone="ok" hint={`${agents.length - active} inactive`} />
        <Stat label="Unhealthy" value={errors} tone={errors ? "danger" : "default"} hint="reported by backend" />
        <Stat label="Paused" value={agents.length - active} hint="deactivated by the Boss" />
      </div>

      {manager && (
        <div className="flex flex-col items-center">
          <button type="button" onClick={() => void openAgent(manager)}
            className="card group flex w-full max-w-xl items-center gap-4 px-5 py-4 text-left transition-all hover:-translate-y-0.5 hover:shadow-lg">
            <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl"
              style={{ background: "var(--accent)", color: "var(--accent-text)" }}>
              <IconActivity className="h-5 w-5" />
            </span>
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-2">
                <span className="text-[10.5px] font-semibold uppercase tracking-wide faint">Central orchestrator</span>
              </div>
              <div className="mt-0.5 flex items-center gap-2">
                <span className="text-[15px] font-semibold">{manager.name}</span>
                <StatusChip status={manager.status} />
              </div>
              <div className="mt-0.5 text-[12px] muted">{manager.description}</div>
            </div>
            <span className="text-[11px] faint group-hover:underline">Open</span>
          </button>
          <span className="h-8 w-[2px]" style={{ background: "var(--border-strong)" }} />
        </div>
      )}

      <div className="space-y-5">
        {grouped.map((g) => (
          <section key={g.label}>
            <div className="mb-2 flex items-center gap-2.5">
              <span className="text-[12px] font-semibold">{g.label}</span>
              <span className="chip">{g.items.length}</span>
              <span className="h-px flex-1" style={{ background: "var(--border)" }} />
            </div>
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
              {g.items.map((a) => (
                <AgentCard key={a.id} agent={a} onOpen={() => void openAgent(a)} />
              ))}
            </div>
          </section>
        ))}
        {grouped.length === 0 && <Card><Empty title="No matching agents" hint="Clear the search to see the full workforce." /></Card>}
      </div>

      <Card>
        <CardHeader title="Execution history" subtitle="Task board summary" action={<Link className="btn btn-sm" href="/tasks">Open task board</Link>} />
        <div className="flex flex-wrap gap-2 p-4">
          {team.slice(0, 8).map((a) => (
            <button key={a.id} type="button" onClick={() => void openAgent(a)} className="chip hover:opacity-80">
              {a.name}: {a.current_task_id ? "working" : "idle"}
            </button>
          ))}
        </div>
      </Card>

      <Drawer open={!!selected} onClose={() => setSelected(null)} title={selected?.name || "Agent"} subtitle={selected?.description || ""}>
        {selected && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center gap-2">
              <StatusChip status={selected.status} />
              <StatusChip status={selected.health_status} label={`health: ${(selected.health_status || "unknown").toLowerCase()}`} />
              <span className="chip">version {selected.version}</span>
              <span className="chip">{selected.agent_key}</span>
            </div>

            <div className="flex gap-2">
              <button className="btn btn-sm" type="button" disabled={busy} onClick={() => void toggle(selected)}>
                {selected.status === "ACTIVE" ? "Deactivate agent" : "Activate agent"}
              </button>
            </div>

            <div>
              <div className="mb-1.5 text-[11px] font-medium faint">Capabilities</div>
              <div className="flex flex-wrap gap-1.5">
                {(selected.capabilities || []).length ? selected.capabilities.map((c: string) => <span key={c} className="chip">{c}</span>)
                  : <span className="text-[11.5px] muted">No capabilities registered.</span>}
              </div>
            </div>

            {activityLoading ? <Loading label="Loading agent activity" /> : activity && (
              <>
                <div>
                  <div className="mb-1.5 text-[11px] font-medium faint">Current and recent tasks</div>
                  {activity.tasks?.length ? (
                    <ul className="space-y-2">
                      {activity.tasks.slice(0, 6).map((t: any) => (
                        <li key={t.id} className="rounded-xl border px-3.5 py-2.5" style={{ borderColor: "var(--border)" }}>
                          <div className="flex items-start justify-between gap-2">
                            <span className="text-[12px] font-medium">{t.title}</span>
                            <StatusChip status={t.status} />
                          </div>
                          <div className="mt-1 text-[10.5px] faint">{t.task_type} · {timeAgo(t.created_at)}</div>
                          {t.error_message && (
                            <div className="mt-1.5 rounded-md px-2 py-1.5 text-[10.5px]" style={{ background: "var(--danger-soft)", color: "var(--danger)" }}>
                              <b>{t.error_code}</b>: {t.error_message.slice(0, 200)}
                            </div>
                          )}
                          {t.output_payload && Object.keys(t.output_payload).length > 0 && (
                            <pre className="mt-1.5 max-h-28 overflow-auto rounded-md px-2 py-1.5 text-[10px]"
                              style={{ background: "var(--surface-2)", color: "var(--text-muted)" }}>
                              {JSON.stringify(t.output_payload, null, 2).slice(0, 700)}
                            </pre>
                          )}
                        </li>
                      ))}
                    </ul>
                  ) : <p className="text-[11.5px] muted">No tasks have been assigned to this agent yet.</p>}
                </div>

                <div>
                  <div className="mb-1.5 text-[11px] font-medium faint">Communication and events</div>
                  {activity.events?.length ? (
                    <ol className="relative space-y-2.5 border-l pl-4" style={{ borderColor: "var(--border)" }}>
                      {activity.events.slice(0, 12).map((e: any) => (
                        <li key={e.id} className="relative">
                          <span className="absolute -left-[21px] top-1.5 h-2.5 w-2.5 rounded-full border-2"
                            style={{ borderColor: "var(--accent)", background: "var(--surface)" }} />
                          <div className="text-[11.5px] font-medium">{e.event_type} <span className="faint">· {e.actor_type}</span></div>
                          <div className="text-[10.5px] muted">{e.message || "—"}</div>
                          <div className="text-[10px] faint">{timeAgo(e.created_at)}</div>
                        </li>
                      ))}
                    </ol>
                  ) : <p className="text-[11.5px] muted">No events recorded.</p>}
                </div>

                {activity.runs?.length > 0 && (
                  <div>
                    <div className="mb-1.5 text-[11px] font-medium faint">Runs</div>
                    <ul className="space-y-1.5">
                      {activity.runs.slice(0, 6).map((r: any) => (
                        <li key={r.id} className="flex items-center justify-between gap-2 rounded-lg border px-3 py-2 text-[11.5px]" style={{ borderColor: "var(--border)" }}>
                          <span className="truncate">{r.error_message ? r.error_message.slice(0, 80) : `run ${r.id.slice(0, 8)}`}</span>
                          <StatusChip status={r.status} />
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </>
            )}

            {(selected.permissions || []).length > 0 && (
              <div>
                <div className="mb-1.5 text-[11px] font-medium faint">Permissions</div>
                <div className="flex flex-wrap gap-1.5">{selected.permissions.map((p: string) => <span key={p} className="chip">{p}</span>)}</div>
              </div>
            )}
          </div>
        )}
      </Drawer>
    </div>
  );
}

function AgentCard({ agent, onOpen }: { agent: any; onOpen: () => void }) {
  const initials = agent.name.split(" ").map((w: string) => w[0]).slice(0, 2).join("").toUpperCase();
  const active = agent.status === "ACTIVE";
  return (
    <button type="button" onClick={onOpen}
      className="card group flex flex-col p-4 text-left transition-all hover:-translate-y-0.5 hover:shadow-lg"
      style={{ borderColor: agent.current_task_id ? "var(--accent)" : "var(--border)" }}>
      <div className="flex items-start gap-3">
        <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl text-[12px] font-bold"
          style={{ background: active ? "var(--accent-soft)" : "var(--surface-2)", color: active ? "var(--accent)" : "var(--text-faint)" }}>
          {initials}
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex items-center justify-between gap-2">
            <h3 className="truncate text-[13px] font-semibold">{agent.name}</h3>
            <StatusChip status={agent.status} />
          </div>
          <p className="mt-0.5 line-clamp-2 text-[11.5px] muted">{agent.description || "No description."}</p>
        </div>
      </div>
      <div className="mt-3 flex flex-wrap gap-1">
        {(agent.capabilities || []).slice(0, 4).map((c: string) => <span key={c} className="chip">{c}</span>)}
        {(agent.capabilities || []).length > 4 && <span className="chip">+{agent.capabilities.length - 4}</span>}
      </div>
      <div className="mt-3 flex items-center justify-between border-t pt-2.5 text-[10.5px] faint" style={{ borderColor: "var(--border)" }}>
        <span className="flex items-center gap-1.5">
          {agent.current_task_id ? <><IconActivity className="h-3 w-3" style={{ color: "var(--accent)" }} /> working on a task</> : <><IconClock className="h-3 w-3" /> idle</>}
        </span>
        <span>{timeAgo(agent.last_execution_at)}</span>
      </div>
      {agent.health_status && agent.health_status !== "HEALTHY" && agent.health_status !== "UNKNOWN" && (
        <div className="mt-2 flex items-center gap-1.5 text-[10.5px]" style={{ color: "var(--warn)" }}>
          <IconAlert className="h-3 w-3" /> health: {agent.health_status.toLowerCase()}
        </div>
      )}
    </button>
  );
}
