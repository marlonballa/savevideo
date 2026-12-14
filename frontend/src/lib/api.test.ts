import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError, getInfo, login, requestDownload } from "./api";
import { getToken, setToken } from "./auth";

const INFO = { title: "T", thumbnail: null, duration_seconds: 42, platform: "Instagram", uploader: null };

function mockFetch(status: number, body: unknown) {
  const fn = vi.fn().mockResolvedValue({
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  });
  vi.stubGlobal("fetch", fn);
  return fn;
}

beforeEach(() => {
  sessionStorage.clear();
  vi.stubEnv("NEXT_PUBLIC_API_URL", "https://api.example.com");
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe("api client", () => {
  it("login stores the token", async () => {
    mockFetch(200, { token: "abc" });
    await login("senha");
    expect(getToken()).toBe("abc");
  });

  it("getInfo sends the bearer token", async () => {
    setToken("tok");
    const fn = mockFetch(200, INFO);
    const info = await getInfo("https://x/y");
    expect(info.title).toBe("T");
    const [url, init] = fn.mock.calls[0];
    expect(url).toBe("https://api.example.com/api/info");
    expect(init.headers.Authorization).toBe("Bearer tok");
  });

  it("401 clears the token and throws ApiError(401)", async () => {
    setToken("tok");
    mockFetch(401, { detail: "Sessão expirada. Entre de novo." });
    await expect(getInfo("https://x/y")).rejects.toMatchObject({ status: 401 });
    expect(getToken()).toBeNull();
  });

  it("other errors surface the server message", async () => {
    setToken("tok");
    mockFetch(413, { detail: "Esse vídeo é longo demais." });
    const error = await getInfo("https://x/y").catch((e) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error.message).toBe("Esse vídeo é longo demais.");
    expect(error.status).toBe(413);
  });

  it("network failure becomes ApiError(0)", async () => {
    setToken("tok");
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("fail")));
    await expect(getInfo("https://x/y")).rejects.toMatchObject({ status: 0 });
  });

  it("requestDownload returns an absolute file URL", async () => {
    setToken("tok");
    const fn = mockFetch(200, { download_url: "/api/file/xyz" });
    const url = await requestDownload("https://x/y", "mp3");
    expect(url).toBe("https://api.example.com/api/file/xyz");
    expect(JSON.parse(fn.mock.calls[0][1].body)).toEqual({ url: "https://x/y", format: "mp3" });
  });
});
