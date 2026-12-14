"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";

export default function SetupPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("Boss");
  const [error, setError] = useState("");

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    try {
      await api.setup({ email, password, full_name: fullName });
      router.push("/dashboard");
    } catch (err: any) {
      setError(err.message || "Setup failed");
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center">
      <form onSubmit={submit} className="w-96 space-y-4 rounded border bg-white p-6 shadow">
        <h1 className="text-xl font-bold">First-run setup</h1>
        <p className="text-sm text-slate-600">Create the initial administrator account.</p>
        <input className="w-full rounded border p-2" value={fullName} onChange={(e) => setFullName(e.target.value)} placeholder="Full name" />
        <input className="w-full rounded border p-2" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="Email" autoComplete="username" />
        <input className="w-full rounded border p-2" type="password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Password (min 8 chars)" autoComplete="new-password" />
        {error && <p className="text-sm text-red-600">{error}</p>}
        <button className="w-full rounded bg-slate-900 p-2 text-white" type="submit">Create administrator</button>
      </form>
    </div>
  );
}
