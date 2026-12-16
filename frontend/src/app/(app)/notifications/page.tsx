"use client";
import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Card, CardHeader, Empty, ErrorNote, Loading, PageHeader, Stat, StatusChip, Tabs, timeAgo } from "@/components/ui";
import { IconBell, IconCheck, IconRefresh } from "@/components/icons";

export default function NotificationsPage() {
  const [items, setItems] = useState<any[]>([]);
  const [unread, setUnread] = useState(0);
  const [filter, setFilter] = useState<"all" | "unread">("all");
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setErr("");
    try {
      const r = await api.notifications.list({ unread_only: filter === "unread", page_size: 100 });
      setItems(r.items || []); setUnread(r.unread_count || 0);
    } catch (e: any) { setErr(String(e?.message || e)); }
    finally { setLoading(false); }
  }, [filter]);

  useEffect(() => { void load(); }, [load]);

  if (loading) return <Loading label="Loading notifications" />;

  return (
    <div className="space-y-5 animate-in">
      <PageHeader title="Notifications" subtitle="Workflow, approval, publishing and safety events.">
        <button className="btn btn-sm" type="button" onClick={() => void load()}><IconRefresh className="h-3.5 w-3.5" /> Refresh</button>
        <button className="btn btn-primary btn-sm" type="button" disabled={!unread} onClick={async () => { await api.notifications.markAllRead(); await load(); }}>
          <IconCheck className="h-3.5 w-3.5" /> Mark all read
        </button>
      </PageHeader>

      {err && <ErrorNote message={err} onRetry={() => void load()} />}

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Unread" value={unread} tone={unread ? "warn" : "default"} hint="needs attention" />
        <Stat label="Shown" value={items.length} hint={filter} />
        <Stat label="Warnings" value={items.filter((n) => n.level === "warning").length} tone="warn" hint="system warnings" />
        <Stat label="Errors" value={items.filter((n) => n.level === "error").length} tone="danger" hint="failed actions" />
      </div>

      <div className="flex items-center justify-between">
        <Tabs value={filter} onChange={setFilter} tabs={[{ key: "all", label: "All" }, { key: "unread", label: "Unread", count: unread }]} />
      </div>

      <Card>
        <CardHeader title="Messages" subtitle="Newest first" />
        {items.length === 0 ? <Empty title="No notifications" hint="Events appear when workflows, approvals or publishing change." /> : (
          <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
            {items.map((n) => (
              <li key={n.id} className="flex items-start gap-3 px-4 py-3">
                <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg"
                  style={{ background: n.level === "warning" ? "var(--warn-soft)" : n.level === "error" ? "var(--danger-soft)" : "var(--surface-2)" }}>
                  <IconBell className="h-4 w-4" style={{ color: n.level === "warning" ? "var(--warn)" : n.level === "error" ? "var(--danger)" : "var(--text-muted)" }} />
                </span>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-[12.5px] font-medium">{n.title}</span>
                    <StatusChip status={n.level === "warning" ? "BLOCKED" : n.level === "error" ? "FAILED" : "ACTIVE"} label={n.level || "info"} />
                    {!n.read && <span className="h-1.5 w-1.5 rounded-full" style={{ background: "var(--accent)" }} />}
                  </div>
                  <p className="mt-0.5 text-[11.5px] muted">{n.message}</p>
                  <div className="mt-1 text-[10.5px] faint">{n.category || "system"} · {timeAgo(n.created_at)}</div>
                </div>
                {!n.read && (
                  <button className="btn btn-sm" type="button" onClick={async () => { await api.notifications.markRead(n.id); await load(); }}>Mark read</button>
                )}
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}
