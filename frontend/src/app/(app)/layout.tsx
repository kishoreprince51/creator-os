"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { ReactNode, useCallback, useEffect, useState } from "react";
import { api, API_BASE } from "@/lib/api";
import { SessionContext, SessionUser } from "@/lib/session";
import {
  IconArrow, IconBell, IconControl, IconFlow, IconHome, IconMenu, IconStudio, IconUsers, IconX, ThemeToggle,
} from "@/components/icons";

const sections = [
  { href: "/dashboard", label: "Overview", icon: IconHome, children: [] },
  {
    href: "/workflows", label: "Workflows", icon: IconFlow, children: [
      ["/workflows", "Runs"], ["/tasks", "Task board"], ["/manager", "Manager console"],
    ],
  },
  {
    href: "/agents", label: "AI Workforce", icon: IconUsers, children: [
      ["/agents", "Workforce"], ["/tasks", "Task board"],
    ],
  },
  {
    href: "/studio", label: "Content Studio", icon: IconStudio, children: [
      ["/studio", "Workspace"], ["/projects", "Projects"], ["/media", "Media and assets"],
      ["/creator", "Creative briefs"], ["/scripts", "Scripts"], ["/editor", "Editor"],
      ["/production", "Production"], ["/assembly", "Assembly"],
    ],
  },
  {
    href: "/control", label: "Control Centre", icon: IconControl, children: [
      ["/control/accounts", "Social Accounts"], ["/control/calendar", "Publishing calendar"],
      ["/approvals", "Approvals"], ["/publishing", "Publishing jobs"], ["/control/governance", "Governance"],
      ["/compliance", "Compliance"], ["/safety", "Safety"], ["/analytics", "Analytics"],
      ["/audit", "Audit log"], ["/settings", "Settings"],
    ],
  },
] as const;

const extraLabels: Record<string, string> = {
  "/notifications": "Notifications", "/research": "Research", "/models": "Models", "/budget": "Budget",
  "/integrations": "Integrations", "/releases": "Releases", "/authenticity": "Authenticity",
  "/setup": "Setup",
};

type Status = "checking" | "ready" | "offline";

export default function AppLayout({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [status, setStatus] = useState<Status>("checking");
  const [user, setUser] = useState<SessionUser>(null);
  const [navOpen, setNavOpen] = useState(false);
  const [backendOk, setBackendOk] = useState<boolean | null>(null);
  const [unread, setUnread] = useState(0);

  const openSession = useCallback(async () => {
    setStatus("checking");
    try {
      const s = await api.setupStatus();
      if (s.needs_setup) {
        router.replace("/setup");
        return;
      }
      let me;
      try {
        me = await api.me();
      } catch {
        // No session yet: the desktop app signs in on its own (this computer only).
        await api.localLogin();
        me = await api.me();
      }
      setUser(me);
      setStatus("ready");
    } catch {
      setStatus("offline");
    }
  }, [router]);

  useEffect(() => { void openSession(); }, [openSession]);
  useEffect(() => { setNavOpen(false); }, [pathname]);

  // Small polling loop for the header: health and unread notifications.
  useEffect(() => {
    if (status !== "ready") return;
    let stop = false;
    const tick = async () => {
      try {
        const h = await api.health();
        if (!stop) setBackendOk(h.status === "healthy");
      } catch { if (!stop) setBackendOk(false); }
      try {
        const n = await api.notifications.list({ page_size: 1 });
        if (!stop) setUnread(n.unread_count || 0);
      } catch { /* keep the last value */ }
    };
    void tick();
    const t = setInterval(tick, 20000);
    return () => { stop = true; clearInterval(t); };
  }, [status, pathname]);

  const section = sections.find((s) => pathname === s.href || pathname.startsWith(s.href + "/")
    || s.children.some(([href]) => pathname === href || pathname.startsWith(href + "/")));
  const allLinks = [...sections.flatMap((s) => [[s.href, s.label], ...s.children]), ...Object.entries(extraLabels)] as [string, string][];
  const title = allLinks.find(([href]) => pathname === href || pathname.startsWith(href + "/"))?.[1] || "CreatorOS AI";

  if (status !== "ready") {
    return (
      <div className="flex min-h-screen items-center justify-center p-6">
        <div className="card w-full max-w-md space-y-3 p-6 animate-in">
          <div className="flex items-center gap-2.5"><Logo /><span className="text-sm font-semibold">CreatorOS AI</span></div>
          {status === "checking" ? (
            <p className="text-sm muted">Connecting to your command centre…</p>
          ) : (
            <>
              <p className="text-sm">Cannot reach the CreatorOS AI server at <code className="text-xs">{API_BASE}</code>.</p>
              <p className="text-xs muted">Start the backend on this computer, then click Retry.</p>
              <button className="btn btn-primary" type="button" onClick={() => void openSession()}>Retry</button>
            </>
          )}
        </div>
      </div>
    );
  }

  return (
    <SessionContext.Provider value={user}>
      <div className="flex min-h-screen">
        {navOpen && (
          <button aria-label="Close menu" className="fixed inset-0 z-30 bg-black/45 lg:hidden" onClick={() => setNavOpen(false)} />
        )}
        <aside
          className={`fixed inset-y-0 left-0 z-40 flex w-[268px] flex-col border-r transition-transform lg:sticky lg:top-0 lg:h-screen lg:translate-x-0 ${navOpen ? "translate-x-0" : "-translate-x-full"}`}
          style={{ background: "var(--surface)", borderColor: "var(--border)" }}
        >
          <div className="flex items-center justify-between px-5 pb-3 pt-5">
            <Link href="/dashboard" className="flex items-center gap-2.5">
              <Logo />
              <div>
                <div className="text-[13.5px] font-semibold leading-tight">CreatorOS AI</div>
                <div className="text-[10.5px] faint capitalize">{user?.role || "boss"} workspace</div>
              </div>
            </Link>
            <button className="btn btn-ghost btn-sm lg:hidden" onClick={() => setNavOpen(false)} aria-label="Close navigation"><IconX /></button>
          </div>

          <nav className="flex-1 overflow-y-auto px-3 pb-4">
            {sections.map((s) => {
              const Icon = s.icon;
              const activeSection = pathname === s.href || pathname.startsWith(s.href + "/")
                || s.children.some(([href]) => pathname === href || pathname.startsWith(href + "/"));
              return (
                <div key={s.href} className="mb-1">
                  <Link href={s.href}
                    className={`flex items-center gap-2.5 rounded-lg px-3 py-2 text-[13px] font-medium transition-colors ${activeSection ? "" : "hover:bg-[var(--surface-2)]"}`}
                    style={activeSection ? { background: "var(--accent-soft)", color: "var(--accent)" } : { color: "var(--text-muted)" }}>
                    <Icon className="h-[17px] w-[17px]" />
                    {s.label}
                  </Link>
                  {activeSection && s.children.length > 0 && (
                    <div className="ml-[22px] mt-1 space-y-0.5 border-l pl-3" style={{ borderColor: "var(--border)" }}>
                      {s.children.map(([href, label]) => (
                        <Link key={label + href} href={href}
                          className={`block rounded-md px-2.5 py-1.5 text-[12px] ${pathname === href ? "font-medium" : "muted hover:bg-[var(--surface-2)]"}`}
                          style={pathname === href ? { background: "var(--surface-2)", color: "var(--text)" } : undefined}>
                          {label}
                        </Link>
                      ))}
                    </div>
                  )}
                </div>
              );
            })}
          </nav>

          <div className="border-t p-3" style={{ borderColor: "var(--border)" }}>
            <Link href="/settings" className="mb-2 flex items-center gap-2.5 rounded-lg px-2 py-2 transition-colors hover:bg-[var(--surface-2)]">
              <div className="flex h-8 w-8 items-center justify-center rounded-full text-xs font-bold"
                style={{ background: "var(--accent-soft)", color: "var(--accent)" }}>
                {(user?.full_name || user?.email || "B").slice(0, 1).toUpperCase()}
              </div>
              <div className="min-w-0 flex-1">
                <div className="truncate text-[12px] font-medium">{user?.full_name || user?.email || "Boss"}</div>
                <div className="text-[10.5px] faint">Settings and modules</div>
              </div>
            </Link>
          </div>
        </aside>

        <div className="flex min-w-0 flex-1 flex-col">
          <header className="sticky top-0 z-20 flex h-14 items-center gap-3 border-b px-4 backdrop-blur lg:px-8"
            style={{ background: "color-mix(in srgb, var(--bg) 84%, transparent)", borderColor: "var(--border)" }}>
            <button className="btn btn-ghost btn-sm lg:hidden" onClick={() => setNavOpen(true)} aria-label="Open navigation"><IconMenu /></button>
            <div className="min-w-0">
              <div className="truncate text-[13.5px] font-semibold">{title}</div>
            </div>
            <div className="ml-auto flex items-center gap-1.5">
              <button className="chip" title="Backend health" type="button"
                onClick={async () => {
                  try { const h = await api.health(); setBackendOk(h.status === "healthy"); } catch { setBackendOk(false); }
                }}>
                <span className="h-1.5 w-1.5 rounded-full"
                  style={{ background: backendOk === null ? "var(--text-faint)" : backendOk ? "var(--ok)" : "var(--danger)" }} />
                <span className="hidden sm:inline">{backendOk === null ? "Check health" : backendOk ? "System healthy" : "Degraded"}</span>
              </button>
              <Link href="/notifications" className="btn btn-ghost btn-sm relative" aria-label={`Notifications, ${unread} unread`}>
                <IconBell />
                {unread > 0 && (
                  <span className="absolute -right-0.5 -top-0.5 flex h-4 min-w-4 items-center justify-center rounded-full px-1 text-[9px] font-bold"
                    style={{ background: "var(--danger)", color: "#fff" }}>{unread > 99 ? "99+" : unread}</span>
                )}
              </Link>
              <ThemeToggle />
              <Link href="/workflows" className="btn btn-primary btn-sm ml-1 hidden sm:inline-flex">
                New production <IconArrow className="h-3.5 w-3.5" />
              </Link>
            </div>
          </header>
          <main className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-6 lg:px-8">{children}</main>
        </div>
      </div>
    </SessionContext.Provider>
  );
}

function Logo() {
  return (
    <span className="flex h-8 w-8 items-center justify-center rounded-[10px] text-[13px] font-black"
      style={{ background: "var(--accent)", color: "var(--accent-text)" }}>C</span>
  );
}
