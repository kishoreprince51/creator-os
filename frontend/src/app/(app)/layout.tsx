"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { ReactNode, useCallback, useEffect, useState } from "react";
import { api, API_BASE } from "@/lib/api";
import { SessionContext, SessionUser } from "@/lib/session";
import {
  IconArrow, IconControl, IconFlow, IconHome, IconMenu, IconStudio, IconUsers, IconX, ThemeToggle,
} from "@/components/icons";

const primary = [
  { href: "/dashboard", label: "Overview", icon: IconHome },
  { href: "/workflows", label: "Workflows", icon: IconFlow },
  { href: "/agents", label: "AI Workforce", icon: IconUsers },
  { href: "/studio", label: "Content Studio", icon: IconStudio },
  { href: "/control", label: "Control Centre", icon: IconControl },
];

const modules = [
  {
    group: "Production",
    items: [
      ["/projects", "Projects"], ["/research", "Research"], ["/media", "Media library"],
      ["/creator", "Creative projects"], ["/scripts", "Scripts"], ["/editor", "Editor"],
      ["/production", "Production"], ["/assembly", "Assembly"], ["/releases", "Releases"],
    ],
  },
  {
    group: "Publishing",
    items: [
      ["/publishing", "Publishing jobs"], ["/analytics", "Analytics"], ["/authenticity", "Authenticity"],
    ],
  },
  {
    group: "Governance",
    items: [
      ["/approvals", "Approvals"], ["/compliance", "Compliance"], ["/safety", "Safety"],
      ["/audit", "Audit log"],
    ],
  },
  {
    group: "Operations",
    items: [
      ["/tasks", "Tasks"], ["/notifications", "Notifications"], ["/integrations", "Integrations"],
      ["/models", "Models"], ["/budget", "Budget"], ["/settings", "Settings"],
    ],
  },
] as const;

type Status = "checking" | "ready" | "offline";

export default function AppLayout({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [status, setStatus] = useState<Status>("checking");
  const [user, setUser] = useState<SessionUser>(null);
  const [navOpen, setNavOpen] = useState(false);
  const [backendOk, setBackendOk] = useState<boolean | null>(null);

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

  const title = [...primary, ...modules.flatMap((g) => g.items.map(([href, label]) => ({ href, label })))]
    .find((n) => pathname === n.href || pathname.startsWith(n.href + "/"))?.label || "CreatorOS AI";

  if (status !== "ready") {
    return (
      <div className="flex min-h-screen items-center justify-center p-6">
        <div className="card w-full max-w-md space-y-3 p-6 animate-in">
          <div className="flex items-center gap-2">
            <Logo />
            <span className="text-sm font-semibold">CreatorOS AI</span>
          </div>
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

  const initials = (user?.full_name || user?.email || "B").slice(0, 1).toUpperCase();

  return (
    <SessionContext.Provider value={user}>
      <div className="flex min-h-screen">
        {/* Mobile overlay */}
        {navOpen && (
          <button aria-label="Close menu" className="fixed inset-0 z-30 bg-black/40 lg:hidden" onClick={() => setNavOpen(false)} />
        )}
        <aside
          className={`fixed inset-y-0 left-0 z-40 flex w-[264px] flex-col border-r transition-transform lg:sticky lg:top-0 lg:h-screen lg:translate-x-0 ${navOpen ? "translate-x-0" : "-translate-x-full"}`}
          style={{ background: "var(--surface)", borderColor: "var(--border)" }}
        >
          <div className="flex items-center justify-between px-5 pb-4 pt-5">
            <Link href="/dashboard" className="flex items-center gap-2.5">
              <Logo />
              <div>
                <div className="text-[13.5px] font-semibold leading-tight">CreatorOS AI</div>
                <div className="text-[10.5px] faint">Autonomous creator platform</div>
              </div>
            </Link>
            <button className="btn btn-ghost btn-sm lg:hidden" onClick={() => setNavOpen(false)} aria-label="Close navigation"><IconX /></button>
          </div>

          <nav className="px-3">
            {primary.map((n) => {
              const active = pathname === n.href || pathname.startsWith(n.href + "/");
              const Icon = n.icon;
              return (
                <Link key={n.href} href={n.href}
                  className={`mb-1 flex items-center gap-2.5 rounded-lg px-3 py-2 text-[13px] font-medium transition-colors ${active ? "" : "hover:bg-[var(--surface-2)]"}`}
                  style={active ? { background: "var(--accent-soft)", color: "var(--accent)" } : { color: "var(--text-muted)" }}>
                  <Icon className="h-[17px] w-[17px]" />
                  {n.label}
                </Link>
              );
            })}
          </nav>

          <div className="mt-4 flex-1 overflow-y-auto px-3 pb-4">
            <div className="px-3 pb-1 text-[10px] font-semibold uppercase tracking-widest faint">All modules</div>
            {modules.map((g) => (
              <details key={g.group} className="group py-1" open={g.items.some(([h]) => pathname.startsWith(h))}>
                <summary className="flex cursor-pointer list-none items-center justify-between rounded-md px-3 py-1.5 text-[11.5px] font-medium muted hover:bg-[var(--surface-2)]">
                  {g.group}<span className="text-[10px] transition-transform group-open:rotate-90">▶</span>
                </summary>
                <div className="mt-0.5 space-y-0.5 border-l pl-2" style={{ borderColor: "var(--border)" }}>
                  {g.items.map(([href, label]) => (
                    <Link key={href} href={href}
                      className={`block rounded-md px-3 py-1.5 text-[12.5px] ${pathname === href ? "font-medium" : "muted hover:bg-[var(--surface-2)]"}`}
                      style={pathname === href ? { color: "var(--accent)" } : undefined}>
                      {label}
                    </Link>
                  ))}
                </div>
              </details>
            ))}
          </div>

          <div className="border-t p-3" style={{ borderColor: "var(--border)" }}>
            <div className="flex items-center gap-2.5 rounded-lg px-2 py-2">
              <div className="flex h-8 w-8 items-center justify-center rounded-full text-xs font-bold"
                style={{ background: "var(--accent-soft)", color: "var(--accent)" }}>{initials}</div>
              <div className="min-w-0 flex-1">
                <div className="truncate text-[12px] font-medium">{user?.full_name || user?.email || "Boss"}</div>
                <div className="text-[10.5px] faint capitalize">{user?.role || "boss"}</div>
              </div>
              <ThemeToggle />
            </div>
          </div>
        </aside>

        <div className="flex min-w-0 flex-1 flex-col">
          <header className="sticky top-0 z-20 flex h-14 items-center gap-3 border-b px-4 backdrop-blur lg:px-8"
            style={{ background: "color-mix(in srgb, var(--bg) 82%, transparent)", borderColor: "var(--border)" }}>
            <button className="btn btn-ghost btn-sm lg:hidden" onClick={() => setNavOpen(true)} aria-label="Open navigation"><IconMenu /></button>
            <div className="min-w-0">
              <div className="truncate text-[13.5px] font-semibold">{title}</div>
            </div>
            <div className="ml-auto flex items-center gap-2">
              <button className="chip" title="Backend health" onClick={async () => {
                try { const h = await api.health(); setBackendOk(h.status === "healthy"); } catch { setBackendOk(false); }
              }} type="button">
                <span className="h-1.5 w-1.5 rounded-full"
                  style={{ background: backendOk === null ? "var(--text-faint)" : backendOk ? "var(--ok)" : "var(--danger)" }} />
                {backendOk === null ? "Check health" : backendOk ? "System healthy" : "Degraded"}
              </button>
              <Link href="/workflows" className="btn btn-primary btn-sm">
                New production <IconArrow className="h-3.5 w-3.5" />
              </Link>
            </div>
          </header>
          <main className="mx-auto w-full max-w-[1400px] flex-1 px-4 py-6 lg:px-8">{children}</main>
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
