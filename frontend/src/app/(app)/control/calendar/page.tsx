"use client";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";
import { Card, CardHeader, Empty, ErrorNote, Loading, PageHeader, Stat, StatusChip, Tabs } from "@/components/ui";
import { IconCalendar, IconChevron, IconRefresh, PlatformMark } from "@/components/icons";

type Item = {
  id: string; job_id: string; scheduled_for: string; timezone?: string; status: string;
  job_state?: string; kind: "scheduled" | "published" | "failed" | "draft";
  platform: string; account?: string | null; account_id?: string; title?: string; url?: string | null; error?: string | null;
};

const KIND_STYLE: Record<string, { bg: string; fg: string }> = {
  scheduled: { bg: "var(--info-soft)", fg: "var(--info)" },
  published: { bg: "var(--ok-soft)", fg: "var(--ok)" },
  failed: { bg: "var(--danger-soft)", fg: "var(--danger)" },
  draft: { bg: "var(--surface-2)", fg: "var(--text-muted)" },
};

export default function PublishingCalendarPage() {
  const [today, setToday] = useState<Date | null>(null);
  const [month, setMonth] = useState({ y: 0, m: 0 });
  const [selectedDay, setSelectedDay] = useState<number | null>(null);
  const [items, setItems] = useState<Item[]>([]);
  const [accounts, setAccounts] = useState<any[]>([]);
  const [platform, setPlatform] = useState("");
  const [accountId, setAccountId] = useState("");
  const [kind, setKind] = useState<"all" | "scheduled" | "published" | "failed" | "draft">("all");
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setErr("");
    try {
      const [c, a] = await Promise.all([
        api.publishing.calendar(month.y, month.m, { platform: platform || undefined, account_id: accountId || undefined }),
        api.publishing.accounts(),
      ]);
      setItems(c.items || []); setAccounts(a);
    } catch (e: any) { setErr(String(e?.message || e)); }
    finally { setLoading(false); }
  }, [month, platform, accountId]);

  useEffect(() => { if (month.y !== 0) { void load(); } }, [load, month.y]);

  // Initialize today's date after mount (client-side only)
  useEffect(() => {
    const now = new Date();
    setToday(now);
    setMonth({ y: now.getFullYear(), m: now.getMonth() + 1 });
    setSelectedDay(now.getDate());
  }, []);

  const filtered = useMemo(() => kind === "all" ? items : items.filter((i) => i.kind === kind), [items, kind]);
  const byDay = useMemo(() => {
    const m: Record<number, Item[]> = {};
    for (const it of filtered) {
      const d = new Date(it.scheduled_for).getDate();
      (m[d] ||= []).push(it);
    }
    return m;
  }, [filtered]);

  const first = new Date(month.y, month.m - 1, 1);
  const days = new Date(month.y, month.m, 0).getDate();
  const lead = first.getDay();
  const cells: (number | null)[] = [...Array(lead).fill(null), ...Array.from({ length: days }, (_, i) => i + 1)];
  const dayItems = selectedDay ? (byDay[selectedDay] || []) : [];

  if (loading) return <Loading label="Loading publishing calendar" />;

  const counts = {
    scheduled: items.filter((i) => i.kind === "scheduled").length,
    published: items.filter((i) => i.kind === "published").length,
    failed: items.filter((i) => i.kind === "failed").length,
    draft: items.filter((i) => i.kind === "draft").length,
  };

  return (
    <div className="space-y-5 animate-in">
      <PageHeader title="Publishing calendar" subtitle="Scheduled, published and failed posts. Every event comes from a stored job or schedule.">
        <button className="btn btn-sm" type="button" onClick={() => void load()}><IconRefresh className="h-3.5 w-3.5" /> Refresh</button>
        <Link href="/control/accounts" className="btn btn-primary btn-sm">Social Accounts</Link>
      </PageHeader>

      {err && <ErrorNote message={err} onRetry={() => void load()} />}

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Scheduled" value={counts.scheduled} hint="from stored schedules" />
        <Stat label="Published" value={counts.published} tone="ok" hint="confirmed results" />
        <Stat label="Failed" value={counts.failed} tone={counts.failed ? "danger" : "default"} hint="needs review" />
        <Stat label="Drafts" value={counts.draft} hint="queued campaigns" />
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <div className="flex items-center gap-1 rounded-xl border p-1" style={{ borderColor: "var(--border)", background: "var(--surface)" }}>
          <button className="btn btn-ghost btn-sm" type="button" aria-label="Previous month"
            onClick={() => setMonth(month.m === 1 ? { y: month.y - 1, m: 12 } : { y: month.y, m: month.m - 1 })}>
            <IconChevron className="h-4 w-4 rotate-180" />
          </button>
          <div className="min-w-[150px] text-center text-[12.5px] font-semibold">
            {first.toLocaleDateString(undefined, { month: "long", year: "numeric" })}
          </div>
          <button className="btn btn-ghost btn-sm" type="button" aria-label="Next month"
            onClick={() => setMonth(month.m === 12 ? { y: month.y + 1, m: 1 } : { y: month.y, m: month.m + 1 })}>
            <IconChevron className="h-4 w-4" />
          </button>
          <button className="btn btn-sm" type="button" onClick={() => { const d = new Date(); setMonth({ y: d.getFullYear(), m: d.getMonth() + 1 }); setSelectedDay(d.getDate()); }}>Today</button>
        </div>

        <select className="select w-36" value={platform} onChange={(e) => setPlatform(e.target.value)} aria-label="Filter by platform">
          <option value="">All platforms</option>
          <option value="youtube">YouTube</option>
          <option value="instagram">Instagram</option>
        </select>
        <select className="select w-48" value={accountId} onChange={(e) => setAccountId(e.target.value)} aria-label="Filter by account">
          <option value="">All accounts</option>
          {accounts.map((a) => <option key={a.id} value={a.id}>{a.display_name || a.platform} ({a.platform})</option>)}
        </select>
        <Tabs value={kind} onChange={setKind} tabs={[
          { key: "all", label: "All" }, { key: "scheduled", label: "Scheduled" }, { key: "published", label: "Published" },
          { key: "failed", label: "Failed" }, { key: "draft", label: "Drafts" },
        ]} />
      </div>

      <div className="grid gap-4 xl:grid-cols-[1fr_320px]">
        <Card className="overflow-hidden">
          <div className="grid grid-cols-7 border-b text-center text-[10.5px] font-medium" style={{ borderColor: "var(--border)", color: "var(--text-faint)" }}>
            {["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map((d) => <div key={d} className="py-2">{d}</div>)}
          </div>
          <div className="grid grid-cols-7">
            {cells.map((d, i) => {
              const isToday = today !== null && d === today.getDate() && month.m === today.getMonth() + 1 && month.y === today.getFullYear();
              const events = d ? (byDay[d] || []) : [];
              return (
                <button key={i} type="button" disabled={!d} onClick={() => d && setSelectedDay(d)}
                  className="min-h-[104px] border-b border-r p-1.5 text-left align-top transition-colors disabled:cursor-default"
                  style={{
                    borderColor: "var(--border)",
                    background: d === selectedDay ? "var(--accent-soft)" : undefined,
                  }}>
                  {d && (
                    <>
                      <div className="mb-1 flex items-center justify-between px-0.5">
                        <span className={`flex h-5 w-5 items-center justify-center rounded-full text-[10.5px] ${isToday ? "font-bold text-white" : "faint"}`}
                          style={isToday ? { background: "var(--accent)" } : undefined}>{d}</span>
                        {events.length > 2 && <span className="text-[9px] faint">+{events.length - 2}</span>}
                      </div>
                      <div className="space-y-1">
                        {events.slice(0, 2).map((ev) => {
                          const style = KIND_STYLE[ev.kind] || KIND_STYLE.draft;
                          return (
                            <div key={ev.id} className="truncate rounded px-1.5 py-0.5 text-[9.5px] font-medium"
                              style={{ background: style.bg, color: style.fg }} title={`${ev.platform}: ${ev.title || ev.status}`}>
                              {new Date(ev.scheduled_for).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })} {ev.platform}
                            </div>
                          );
                        })}
                      </div>
                    </>
                  )}
                </button>
              );
            })}
          </div>
          <div className="flex flex-wrap items-center gap-3 px-4 py-3 text-[10.5px] faint">
            <span className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-full" style={{ background: "var(--info)" }} /> scheduled</span>
            <span className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-full" style={{ background: "var(--ok)" }} /> published</span>
            <span className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-full" style={{ background: "var(--danger)" }} /> failed</span>
            <span className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-full" style={{ background: "var(--border-strong)" }} /> draft</span>
            <span className="ml-auto">{filtered.length} event(s) this month</span>
          </div>
        </Card>

        <div className="space-y-4">
          <Card>
            <CardHeader title={selectedDay ? `${first.toLocaleDateString(undefined, { month: "long" })} ${selectedDay}` : "Agenda"}
              subtitle={`${dayItems.length} event(s)`} />
            {dayItems.length === 0 ? (
              <Empty title="Nothing on this day" hint="Scheduled and published posts appear here." />
            ) : (
              <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
                {dayItems.map((ev) => (
                  <li key={ev.id} className="px-4 py-3">
                    <div className="flex items-start gap-2.5">
                      <PlatformMark platform={ev.platform} />
                      <div className="min-w-0 flex-1">
                        <div className="truncate text-[12px] font-medium">{ev.title || `${ev.platform} post`}</div>
                        <div className="text-[10.5px] faint">
                          {new Date(ev.scheduled_for).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                          {ev.account ? ` · ${ev.account}` : ""}
                        </div>
                        <div className="mt-1 flex flex-wrap items-center gap-1.5">
                          <span className="chip" style={{ background: KIND_STYLE[ev.kind]?.bg, color: KIND_STYLE[ev.kind]?.fg, borderColor: "transparent" }}>{ev.kind}</span>
                          <StatusChip status={ev.job_state || ev.status} />
                          {ev.url && <a href={ev.url} target="_blank" rel="noreferrer" className="chip hover:underline">open post</a>}
                        </div>
                        {ev.error && <div className="mt-1 line-clamp-2 text-[10.5px]" style={{ color: "var(--danger)" }}>{ev.error}</div>}
                      </div>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card>
            <CardHeader title="Connected accounts" subtitle="Used by the calendar filters" action={<Link className="btn btn-sm" href="/control/accounts">Manage</Link>} />
            {accounts.length === 0 ? (
              <Empty title="No accounts" hint="Connect Instagram or YouTube to schedule posts." />
            ) : (
              <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
                {accounts.map((a) => (
                  <li key={a.id} className="flex items-center gap-2.5 px-4 py-2.5">
                    <PlatformMark platform={a.platform} />
                    <div className="min-w-0 flex-1">
                      <div className="truncate text-[12px] font-medium">{a.display_name || a.platform}</div>
                      <div className="text-[10.5px] faint">{a.platform}</div>
                    </div>
                    <StatusChip status={a.connection_status} />
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card>
            <CardHeader title="Need a post here?" subtitle="Create a campaign with mode SCHEDULE" />
            <div className="px-4 pb-4 pt-1">
              <Link href="/publishing" className="btn btn-sm w-full"><IconCalendar className="h-3.5 w-3.5" /> Open publishing jobs</Link>
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}
