"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { LinkForm } from "@/components/link-form";
import { VideoPreview } from "@/components/video-preview";
import { ApiError, getInfo, requestDownload, VideoInfo } from "@/lib/api";
import { clearToken, getToken } from "@/lib/auth";

export default function HomePage() {
  const router = useRouter();
  const [ready, setReady] = useState(false);
  const [url, setUrl] = useState("");
  const [info, setInfo] = useState<VideoInfo | null>(null);
  const [format, setFormat] = useState<"mp4" | "mp3">("mp4");
  const [error, setError] = useState<string | null>(null);
  const [searching, setSearching] = useState(false);
  const [downloading, setDownloading] = useState(false);

  useEffect(() => {
    if (!getToken()) router.replace("/login");
    else setReady(true);
  }, [router]);

  function handleError(e: unknown) {
    if (e instanceof ApiError && e.status === 401) {
      router.replace("/login");
      return;
    }
    setError(e instanceof ApiError ? e.message : "Algo deu errado. Tente de novo.");
  }

  async function search() {
    setError(null);
    setInfo(null);
    setSearching(true);
    try {
      setInfo(await getInfo(url.trim()));
    } catch (e) {
      handleError(e);
    } finally {
      setSearching(false);
    }
  }

  async function download() {
    setError(null);
    setDownloading(true);
    try {
      window.location.href = await requestDownload(url.trim(), format);
    } catch (e) {
      handleError(e);
    } finally {
      setDownloading(false);
    }
  }

  function logout() {
    clearToken();
    router.replace("/login");
  }

  if (!ready) return null;

  return (
    <main>
      <header className="flex items-center justify-between border-b border-neutral-200 px-5 py-3.5 dark:border-neutral-800 sm:px-7">
        <span className="font-medium">SaveVideo</span>
        <button type="button" onClick={logout} className="rounded-lg border border-neutral-300 px-3 py-1.5 text-xs dark:border-neutral-700">
          Sair
        </button>
      </header>
      <div className="mx-auto max-w-[560px] px-5 pb-10 pt-8">
        <h1 className="mb-1 text-lg font-medium">Baixar um vídeo</h1>
        <p className="mb-4 text-sm text-neutral-500">
          Cole o link de um vídeo público do Instagram, TikTok, YouTube e outros sites.
        </p>
        <div className="mb-5">
          <LinkForm value={url} onChange={setUrl} onSubmit={search} busy={searching} />
        </div>
        {error && (
          <p role="alert" className="mb-4 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 dark:bg-red-950 dark:text-red-300">
            {error}
          </p>
        )}
        {info && (
          <VideoPreview info={info} format={format} onFormatChange={setFormat} onDownload={download} busy={downloading} />
        )}
      </div>
    </main>
  );
}
