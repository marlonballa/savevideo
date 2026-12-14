import { FormEvent } from "react";

type Props = {
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  busy: boolean;
};

export function LinkForm({ value, onChange, onSubmit, busy }: Props) {
  function handle(event: FormEvent) {
    event.preventDefault();
    onSubmit();
  }
  return (
    <form onSubmit={handle} className="flex gap-2">
      <input
        type="url"
        inputMode="url"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder="https://www.instagram.com/reel/…"
        aria-label="Link do vídeo"
        className="h-10 min-w-0 flex-1 rounded-lg border border-neutral-300 bg-transparent px-3 text-sm dark:border-neutral-700"
      />
      <button
        type="submit"
        disabled={busy || !value.trim()}
        className="h-10 rounded-lg bg-neutral-900 px-4 text-sm font-medium text-white disabled:opacity-50 dark:bg-neutral-100 dark:text-neutral-900"
      >
        {busy ? "Buscando…" : "Buscar"}
      </button>
    </form>
  );
}
