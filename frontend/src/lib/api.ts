import { clearToken, getToken, setToken } from "./auth";

export type VideoInfo = {
  title: string;
  thumbnail: string | null;
  duration_seconds: number | null;
  platform: string;
  uploader: string | null;
};

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

function apiBase(): string {
  return process.env.NEXT_PUBLIC_API_URL ?? "";
}

async function request<T>(path: string, body: unknown, authenticated = true): Promise<T> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  const token = getToken();
  if (authenticated && token) headers.Authorization = `Bearer ${token}`;

  let response: Response;
  try {
    response = await fetch(`${apiBase()}${path}`, {
      method: "POST",
      headers,
      body: JSON.stringify(body),
    });
  } catch {
    throw new ApiError("Sem conexão com o servidor. Tente de novo.", 0);
  }

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    if (response.status === 401 && authenticated) clearToken();
    throw new ApiError(data?.detail ?? "Algo deu errado. Tente de novo.", response.status);
  }
  return data as T;
}

export async function login(password: string): Promise<void> {
  const data = await request<{ token: string }>("/api/login", { password }, false);
  setToken(data.token);
}

export function getInfo(url: string): Promise<VideoInfo> {
  return request<VideoInfo>("/api/info", { url });
}

export async function requestDownload(url: string, format: "mp4" | "mp3"): Promise<string> {
  const data = await request<{ download_url: string }>("/api/download", { url, format });
  return `${apiBase()}${data.download_url}`;
}
