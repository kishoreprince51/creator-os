"use client";
import { ReactNode, useEffect, useState } from "react";

import type { CSSProperties } from "react";
type IconProps = { className?: string; style?: CSSProperties };
const S = ({ children, className = "h-4 w-4", style }: { children: ReactNode; className?: string; style?: CSSProperties }) => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"
    strokeLinecap="round" strokeLinejoin="round" className={className} style={style} aria-hidden="true">{children}</svg>
);

export const IconHome = (p: IconProps) => <S {...p}><path d="M3 10.5 12 3l9 7.5" /><path d="M5 9.5V21h14V9.5" /><path d="M9.5 21v-6h5v6" /></S>;
export const IconFlow = (p: IconProps) => <S {...p}><rect x="3" y="3" width="7" height="5" rx="1.5" /><rect x="14" y="16" width="7" height="5" rx="1.5" /><rect x="14" y="3" width="7" height="5" rx="1.5" /><path d="M6.5 8v6.5A2.5 2.5 0 0 0 9 17h5" /><path d="M17.5 8v8" /></S>;
export const IconUsers = (p: IconProps) => <S {...p}><circle cx="9" cy="8" r="3.2" /><path d="M3.5 20a5.5 5.5 0 0 1 11 0" /><path d="M16 5.2a3.2 3.2 0 0 1 0 5.6" /><path d="M17.5 14.4A5.5 5.5 0 0 1 20.5 19" /></S>;
export const IconStudio = (p: IconProps) => <S {...p}><rect x="3" y="5" width="18" height="14" rx="2.5" /><path d="M10 9.2v5.6l4.6-2.8Z" /></S>;
export const IconControl = (p: IconProps) => <S {...p}><circle cx="12" cy="12" r="3" /><path d="M19.4 15a1.7 1.7 0 0 0 .34 1.87l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.7 1.7 0 0 0-1.87-.34 1.7 1.7 0 0 0-1 1.56V21a2 2 0 1 1-4 0v-.08a1.7 1.7 0 0 0-1-1.56 1.7 1.7 0 0 0-1.87.34l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.7 1.7 0 0 0 4.6 15a1.7 1.7 0 0 0-1.56-1H3a2 2 0 1 1 0-4h.08a1.7 1.7 0 0 0 1.56-1 1.7 1.7 0 0 0-.34-1.87l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.7 1.7 0 0 0 9 4.6a1.7 1.7 0 0 0 1-1.56V3a2 2 0 1 1 4 0v.08a1.7 1.7 0 0 0 1 1.56 1.7 1.7 0 0 0 1.87-.34l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.7 1.7 0 0 0 19.4 9c.2.6.77 1 1.4 1H21a2 2 0 1 1 0 4h-.08a1.7 1.7 0 0 0-1.52 1Z" /></S>;
export const IconCheck = (p: IconProps) => <S {...p}><path d="m4.5 12.5 5 5L20 7" /></S>;
export const IconAlert = (p: IconProps) => <S {...p}><path d="M12 3.5 21 20H3Z" /><path d="M12 9v5" /><path d="M12 17.2h.01" /></S>;
export const IconClock = (p: IconProps) => <S {...p}><circle cx="12" cy="12" r="8.5" /><path d="M12 7.5V12l3 2" /></S>;
export const IconPlay = (p: IconProps) => <S {...p}><path d="M7 4.8v14.4L20 12Z" /></S>;
export const IconRefresh = (p: IconProps) => <S {...p}><path d="M20 11a8 8 0 1 0-2.3 6.3" /><path d="M20 4v7h-7" /></S>;
export const IconSun = (p: IconProps) => <S {...p}><circle cx="12" cy="12" r="4" /><path d="M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5 5l1.4 1.4M17.6 17.6 19 19M19 5l-1.4 1.4M6.4 17.6 5 19" /></S>;
export const IconMoon = (p: IconProps) => <S {...p}><path d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5Z" /></S>;
export const IconMenu = (p: IconProps) => <S {...p}><path d="M4 6h16M4 12h16M4 18h16" /></S>;
export const IconX = (p: IconProps) => <S {...p}><path d="M6 6l12 12M18 6 6 18" /></S>;
export const IconArrow = (p: IconProps) => <S {...p}><path d="M5 12h14" /><path d="m13 6 6 6-6 6" /></S>;
export const IconSpark = (p: IconProps) => <S {...p}><path d="M12 3v4M12 17v4M3 12h4M17 12h4" /><path d="m6.3 6.3 2.8 2.8M14.9 14.9l2.8 2.8M17.7 6.3l-2.8 2.8M9.1 14.9l-2.8 2.8" /></S>;
export const IconCube = (p: IconProps) => <S {...p}><path d="m12 3 8 4.5v9L12 21l-8-4.5v-9Z" /><path d="m4 7.5 8 4.5 8-4.5" /><path d="M12 12v9" /></S>;
export const IconLink = (p: IconProps) => <S {...p}><path d="M10 13.5a4 4 0 0 0 5.7 0l2.8-2.8a4 4 0 0 0-5.7-5.7L11.5 6" /><path d="M14 10.5a4 4 0 0 0-5.7 0l-2.8 2.8a4 4 0 0 0 5.7 5.7l1.3-1.3" /></S>;
export const IconCalendar = (p: IconProps) => <S {...p}><rect x="3.5" y="5" width="17" height="15.5" rx="2" /><path d="M8 3v4M16 3v4M3.5 10h17" /></S>;
export const IconShield = (p: IconProps) => <S {...p}><path d="M12 3 19.5 6v6c0 4.4-3.1 7.6-7.5 9-4.4-1.4-7.5-4.6-7.5-9V6Z" /><path d="m8.8 12 2.2 2.2 4.2-4.2" /></S>;
export const IconSearch = (p: IconProps) => <S {...p}><circle cx="11" cy="11" r="6.5" /><path d="m16 16 4 4" /></S>;

export function ThemeToggle() {
  const [dark, setDark] = useState(false);
  useEffect(() => {
    const saved = localStorage.getItem("creatoros-theme");
    const isDark = saved ? saved === "dark" : window.matchMedia("(prefers-color-scheme: dark)").matches;
    setDark(isDark);
    document.documentElement.classList.toggle("dark", isDark);
  }, []);
  function toggle() {
    const next = !dark;
    setDark(next);
    document.documentElement.classList.toggle("dark", next);
    localStorage.setItem("creatoros-theme", next ? "dark" : "light");
  }
  return (
    <button type="button" className="btn btn-ghost btn-sm" onClick={toggle}
      aria-label={dark ? "Switch to light theme" : "Switch to dark theme"}>
      {dark ? <IconSun /> : <IconMoon />}
    </button>
  );
}
