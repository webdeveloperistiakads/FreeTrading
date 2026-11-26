import { afterEach, describe, expect, it, vi } from "vitest";
import { createServerFetch, pauseMs, serverKey } from "@/lib/api/server-fetch";
import { orFallback } from "@/lib/api/fallback";

const LOCAL = "http://localhost:8010";
const reply = (status: number, headers: Record<string, string> = {}) => new Response("{}", { status, headers });

describe("server side API calls", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
  });

  it("sends the set key, a local one only for a local API", () => {
    vi.stubEnv("SERVER_RENDER_KEY", "");
    expect(serverKey(LOCAL)).toBe("freya-local-page-builds-only");
    expect(serverKey("https://api.example.com")).toBe("");
    vi.stubEnv("SERVER_RENDER_KEY", "k".repeat(32));
    expect(serverKey("https://api.example.com")).toBe("k".repeat(32));
  });

  it("waits and tries again on 429, then returns the good answer", async () => {
    const answers = [reply(429, { "Retry-After": "2" }), reply(503), reply(200)];
    const seen: (string | null)[] = [];
    vi.stubGlobal("fetch", async (r: Request) => {
      seen.push(r.headers.get("x-freya-server-key"));
      return answers.shift()!;
    });
    const waits: number[] = [];
    const res = await createServerFetch(LOCAL, async (ms) => void waits.push(ms))(new Request(`${LOCAL}/x`));
    expect(res.status).toBe(200);
    expect(waits).toEqual([2000, 1000]);
    expect(seen).toEqual(Array(3).fill("freya-local-page-builds-only"));
  });

  it("gives up after five tries, never repeats a write, and caps the wait", async () => {
    let calls = 0;
    vi.stubGlobal("fetch", async () => {
      calls++;
      throw new TypeError("no connection");
    });
    const send = createServerFetch(LOCAL, async () => undefined);
    await expect(send(new Request(`${LOCAL}/x`))).rejects.toThrow("no connection");
    expect(calls).toBe(1); // in development a switched off backend is answered at once
    calls = 0;
    vi.stubEnv("NODE_ENV", "production");
    await expect(send(new Request(`${LOCAL}/x`))).rejects.toThrow("no connection");
    expect(calls).toBe(5);
    calls = 0;
    await expect(send(new Request(`${LOCAL}/x`, { method: "POST" }))).rejects.toThrow();
    expect(calls).toBe(1);
    expect(pauseMs(0, "600")).toBe(15000);
  });

  it("falls back in development but throws on the production server", () => {
    vi.spyOn(console, "warn").mockImplementation(() => undefined);
    expect(orFallback("x", new Error("down"), () => "built-in")).toBe("built-in");
    vi.stubEnv("NODE_ENV", "production");
    expect(() => orFallback("x", new Error("down"), () => "built-in")).toThrow("while rendering");
  });
});
