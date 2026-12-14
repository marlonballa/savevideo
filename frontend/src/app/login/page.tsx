"use client";

import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

import { ApiError, login } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await login(password);
      router.push("/");
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Algo deu errado. Tente de novo.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="mx-auto flex min-h-screen max-w-sm flex-col justify-center px-5">
      <h1 className="mb-1 text-lg font-medium">Entrar</h1>
      <p className="mb-5 text-sm text-neutral-500">Acesso restrito.</p>
      <form onSubmit={onSubmit} className="flex flex-col gap-3">
        <label htmlFor="password" className="text-xs text-neutral-500">
          Senha
        </label>
        <input
          id="password"
          type="password"
          autoFocus
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          className="h-10 rounded-lg border border-neutral-300 bg-transparent px-3 text-sm dark:border-neutral-700"
        />
        {error && (
          <p role="alert" className="text-sm text-red-600">
            {error}
          </p>
        )}
        <button
          type="submit"
          disabled={busy || !password}
          className="h-10 rounded-lg bg-neutral-900 text-sm font-medium text-white disabled:opacity-50 dark:bg-neutral-100 dark:text-neutral-900"
        >
          {busy ? "Entrando…" : "Entrar"}
        </button>
      </form>
      <p className="mt-8 text-center text-xs text-neutral-400">Só links de vídeos públicos.</p>
    </main>
  );
}
