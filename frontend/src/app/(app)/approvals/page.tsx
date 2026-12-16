"use client";
import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import {
  Card, CardHeader, Drawer, Empty, ErrorNote, Loading, PageHeader, Stat, StatusChip, Tabs, timeAgo,
} from "@/components/ui";
import { IconCheck, IconRefresh, IconX } from "@/components/icons";

type Filter = "PENDING" | "APPROVED" | "REJECTED" | "ALL";

export default function ApprovalsPage() {
  const [items, setItems] = useState<any[]>([]);
  const [filter, setFilter] = useState<Filter>("PENDING");
  const [detail, setDetail] = useState<any>(null);
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState("");

  const load = useCallback(async () => {
    setErr("");
    try {
      const r = await api.approvals.list(filter === "ALL" ? undefined : filter);
      setItems(r.items || []);
    } catch (e: any) { setErr(String(e?.message || e)); }
    finally { setLoading(false); }
  }, [filter]);

  useEffect(() => { void load(); }, [load]);

  async function decide(id: string, action: "approve" | "reject") {
    setBusy(id); setErr("");
    try {
      if (action === "approve") await api.approvals.approve(id); else await api.approvals.reject(id);
      await load();
      setDetail(null);
    } catch (e: any) { setErr(String(e?.message || e)); }
    finally { setBusy(""); }
  }

  if (loading) return <Loading label="Loading approvals" />;

  return (
    <div className="space-y-5 animate-in">
      <PageHeader title="Approvals" subtitle="One decision point for publishing and sensitive actions.">
        <button className="btn btn-sm" type="button" onClick={() => void load()}><IconRefresh className="h-3.5 w-3.5" /> Refresh</button>
      </PageHeader>

      {err && <ErrorNote message={err} onRetry={() => void load()} />}

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Shown" value={items.length} hint={filter.toLowerCase()} />
        <Stat label="Pending" value={items.filter((a) => a.status === "PENDING").length} tone={items.some((a) => a.status === "PENDING") ? "warn" : "default"} hint="waiting for you" />
        <Stat label="Approved" value={items.filter((a) => a.status === "APPROVED").length} tone="ok" hint="in this filter" />
        <Stat label="Rejected" value={items.filter((a) => a.status === "REJECTED").length} tone="danger" hint="in this filter" />
      </div>

      <Tabs value={filter} onChange={setFilter} tabs={[
        { key: "PENDING", label: "Pending" }, { key: "APPROVED", label: "Approved" },
        { key: "REJECTED", label: "Rejected" }, { key: "ALL", label: "All" },
      ]} />

      {items.length === 0 ? (
        <Card><Empty title="Nothing here" hint={filter === "PENDING" ? "Approval requests appear here when a production is ready." : "No approvals match this filter."} /></Card>
      ) : (
        <div className="grid gap-3 lg:grid-cols-2">
          {items.map((a) => (
            <Card key={a.id} className="flex flex-col">
              <div className="flex items-start justify-between gap-3 px-4 py-3.5">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="text-[13px] font-semibold">{a.payload?.title || a.approval_type.replaceAll("_", " ")}</h3>
                    <StatusChip status={a.status} />
                  </div>
                  <div className="mt-1 text-[11.5px] muted">
                    {a.approval_type.replaceAll("_", " ")}
                    {a.payload?.platforms?.length ? ` · ${a.payload.platforms.join(", ")}` : ""}
                  </div>
                  <div className="mt-1 text-[10.5px] faint">requested {timeAgo(a.created_at)}{a.decided_at ? ` · decided ${timeAgo(a.decided_at)}` : ""}</div>
                </div>
                <button className="btn btn-sm" type="button" onClick={() => setDetail(a)}>Details</button>
              </div>
              {a.payload?.workflow_id && (
                <div className="px-4 pb-2 text-[10.5px] faint">workflow: {String(a.payload.workflow_id).slice(0, 8)}</div>
              )}
              {a.status === "PENDING" && (
                <div className="mt-auto flex gap-2 border-t px-4 py-3" style={{ borderColor: "var(--border)" }}>
                  <button className="btn btn-sm flex-1" type="button" disabled={busy === a.id} onClick={() => void decide(a.id, "reject")}>
                    <IconX className="h-3.5 w-3.5" /> Reject
                  </button>
                  <button className="btn btn-primary btn-sm flex-1" type="button" disabled={busy === a.id} onClick={() => void decide(a.id, "approve")}>
                    <IconCheck className="h-3.5 w-3.5" /> Approve
                  </button>
                </div>
              )}
            </Card>
          ))}
        </div>
      )}

      <Drawer open={!!detail} onClose={() => setDetail(null)} title={detail?.approval_type?.replaceAll("_", " ") || "Approval"} subtitle="Full request payload">
        {detail && (
          <div className="space-y-4 text-[12px]">
            <div className="flex flex-wrap items-center gap-2">
              <StatusChip status={detail.status} />
              {detail.decided_by && <span className="chip">decided by {detail.decided_by}</span>}
            </div>
            <pre className="max-h-72 overflow-auto rounded-xl px-3.5 py-3 text-[10.5px]" style={{ background: "var(--surface-2)", color: "var(--text-muted)" }}>
              {JSON.stringify(detail.payload || {}, null, 2)}
            </pre>
            {detail.status === "PENDING" && (
              <div className="flex gap-2">
                <button className="btn btn-sm flex-1" type="button" disabled={busy === detail.id} onClick={() => void decide(detail.id, "reject")}>Reject</button>
                <button className="btn btn-primary btn-sm flex-1" type="button" disabled={busy === detail.id} onClick={() => void decide(detail.id, "approve")}>Approve</button>
              </div>
            )}
          </div>
        )}
      </Drawer>
    </div>
  );
}
