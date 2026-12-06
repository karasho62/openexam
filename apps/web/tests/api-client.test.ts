import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api, ApiError, getByokHeaders, saveByokConfig } from "@/lib/api";

describe("api client: BYOK sessionStorage persistence", () => {
  beforeEach(() => {
    window.sessionStorage.clear();
    saveByokConfig(null);
  });

  afterEach(() => {
    window.sessionStorage.clear();
    saveByokConfig(null);
    vi.restoreAllMocks();
  });

  it("persists mock BYOK provider in sessionStorage even when apiKey is empty", () => {
    saveByokConfig({
      enabled: true,
      provider: "mock",
      model: "mock-jre-v1",
      apiKey: "",
    });

    const stored = window.sessionStorage.getItem("openexam_byok_session_v1");
    expect(stored).not.toBeNull();
    const parsed = JSON.parse(stored!);
    expect(parsed.provider).toBe("mock");
    expect(parsed.enabled).toBe(true);

    const headers = getByokHeaders();
    expect(headers["X-OpenExam-BYOK-Provider"]).toBe("mock");
    expect(headers["X-OpenExam-BYOK-Key"]).toBe("mock-key");
  });

  it("removes non-mock BYOK config from sessionStorage when apiKey is blank", () => {
    saveByokConfig({
      enabled: true,
      provider: "openai",
      model: "gpt-4o",
      apiKey: "   ",
    });

    expect(window.sessionStorage.getItem("openexam_byok_session_v1")).toBeNull();
    expect(getByokHeaders()).toEqual({});
  });
});

describe("api client: transparent single-retry token refresh on 401", () => {
  beforeEach(() => {
    window.sessionStorage.clear();
    saveByokConfig(null);
  });

  afterEach(() => {
    saveByokConfig(null);
    vi.restoreAllMocks();
  });

  it("refreshes session once on 401 and retries original request", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ detail: "Token expired" }), {
          status: 401,
          headers: { "content-type": "application/json" },
        })
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ ok: true }), {
          status: 200,
          headers: { "content-type": "application/json" },
        })
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ items: [] }), {
          status: 200,
          headers: { "content-type": "application/json" },
        })
      );

    vi.stubGlobal("fetch", fetchMock);

    const result = await api.listAttempts(1);
    expect(result).toEqual({ items: [] });
    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(fetchMock.mock.calls[1][0]).toContain("/api/v1/auth/refresh");
    expect(fetchMock.mock.calls[1][1]).toMatchObject({
      method: "POST",
      credentials: "include",
    });
  });

  it("does not attempt token refresh for /api/v1/auth/* endpoints", async () => {
    const fetchMock = vi.fn().mockResolvedValueOnce(
      new Response(JSON.stringify({ detail: "Invalid credentials" }), {
        status: 401,
        headers: { "content-type": "application/json" },
      })
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(
      api.login({ email: "a@b.com", password: "wrong" })
    ).rejects.toBeInstanceOf(ApiError);
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("does not attempt token refresh when BYOK headers are present", async () => {
    saveByokConfig({
      enabled: true,
      provider: "mock",
      model: "mock-jre-v1",
      apiKey: "",
    });
    const fetchMock = vi.fn().mockResolvedValueOnce(
      new Response(JSON.stringify({ detail: "Unauthorized" }), {
        status: 401,
        headers: { "content-type": "application/json" },
      })
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(
      api.gradeEssay({
        paper_id: 1,
        question_key: "cn",
        essay_text: "測試內容".repeat(20),
        elapsed_seconds: 10,
      })
    ).rejects.toBeInstanceOf(ApiError);
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});
