import type { VideoInfo } from "@/lib/api";

export function formatDuration(seconds: number | null): string {
  if (seconds === null || seconds === undefined) return "";
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  const s = seconds % 60;
  const ss = String(s).padStart(2, "0");
  return h > 0 ? `${h}:${String(m).padStart(2, "0")}:${ss}` : `${m}:${ss}`;
}

type Format = "mp4" | "mp3";

type Props = {
  info: VideoInfo;
  format: Format;
  onFormatChange: (format: Format) => void;
  onDownload: () => void;
  busy: boolean;
};

function FormatButton({ value, current, onSelect }: { value: Format; current: Format; onSelect: (f: Format) => void }) {
  const active = value === current;
  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={() => onSelect(value)}
      className={`h-9 rounded-lg border text-sm font-medium ${
        active
          ? "border-blue-500 bg-blue-50 text-blue-700 dark:bg-blue-950 dark:text-blue-300"
          : "border-neutral-300 dark:border-neutral-700"
      }`}
    >
      {value.toUpperCase()}
    </button>
  );
}

export function VideoPreview({ info, format, onFormatChange, onDownload, busy }: Props) {
  const duration = formatDuration(info.duration_seconds);
  return (
    <section className="grid gap-4 rounded-xl border border-neutral-200 p-3.5 dark:border-neutral-800 sm:grid-cols-[200px_minmax(0,1fr)]">
      <div className="relative flex h-28 items-center justify-center overflow-hidden rounded-lg bg-neutral-200 dark:bg-neutral-800">
        {info.thumbnail && (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={info.thumbnail}
            alt=""
            referrerPolicy="no-referrer"
            className="h-full w-full object-cover"
            onError={(e) => (e.currentTarget.style.display = "none")}
          />
        )}
        {duration && (
          <span className="absolute bottom-1.5 right-1.5 rounded bg-white px-1.5 text-[11px] dark:bg-neutral-900">
            {duration}
          </span>
        )}
      </div>
      <div className="flex min-w-0 flex-col gap-2.5">
        <div>
          <p className="text-sm font-medium leading-snug">{info.title}</p>
          <p className="text-xs text-neutral-500">
            {info.platform}
            {info.uploader ? ` · ${info.uploader}` : ""}
          </p>
        </div>
        <div className="grid grid-cols-2 gap-1.5">
          <FormatButton value="mp4" current={format} onSelect={onFormatChange} />
          <FormatButton value="mp3" current={format} onSelect={onFormatChange} />
        </div>
        <button
          type="button"
          onClick={onDownload}
          disabled={busy}
          className="h-10 rounded-lg bg-neutral-900 text-sm font-medium text-white disabled:opacity-60 dark:bg-neutral-100 dark:text-neutral-900"
        >
          {busy ? "Preparando…" : "Baixar vídeo"}
        </button>
      </div>
    </section>
  );
}
