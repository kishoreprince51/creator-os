"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { ReactNode } from "react";

const nav = [
  { href: "/dashboard", label: "Dashboard" },
  { href: "/projects", label: "Projects" },
  { href: "/agents", label: "Agents" },
  { href: "/tasks", label: "Tasks" },
  { href: "/approvals", label: "Approvals" },
  { href: "/notifications", label: "Notifications" },
  { href: "/audit", label: "Audit" },
  { href: "/integrations", label: "Integrations" },
  { href: "/budget", label: "Budget" },
  { href: "/settings", label: "Settings" },
  { href: "/manager", label: "Manager" },
  { href: "/research", label: "Research" },
  { href: "/media", label: "Media" },
  { href: "/creator", label: "Creator" },
  { href: "/editor", label: "Editor" },
  { href: "/compliance", label: "Compliance" },
  { href: "/safety", label: "Safety" },
  { href: "/models", label: "Models" },
  { href: "/scripts", label: "Scripts" },
  { href: "/production", label: "Production" },
  { href: "/assembly", label: "Assembly" },
  { href: "/authenticity", label: "Authenticity" },
  { href: "/releases", label: "Releases" },
  { href: "/publishing", label: "Publishing" },
  { href: "/analytics", label: "Analytics" },
];

export default function AppLayout({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  return (
    <div className="flex min-h-screen">
      <aside className="w-56 border-r bg-white p-4">
        <h1 className="mb-4 text-lg font-bold">CreatorOS AI</h1>
        <nav className="space-y-1">
          {nav.map((n) => (
            <Link
              key={n.href}
              href={n.href}
              className={`block rounded px-3 py-2 text-sm ${pathname === n.href ? "bg-slate-200 font-medium" : "hover:bg-slate-100"}`}
            >
              {n.label}
            </Link>
          ))}
        </nav>
      </aside>
      <main className="flex-1 p-6">{children}</main>
    </div>
  );
}