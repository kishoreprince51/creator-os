"use client";
import { createContext, useContext } from "react";

export type SessionUser = { id: string; email: string; full_name?: string; role: string; is_active: boolean } | null;

export const SessionContext = createContext<SessionUser>(null);
export const useSession = () => useContext(SessionContext);
