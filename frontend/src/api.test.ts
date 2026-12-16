import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, request } from "./api";

function mockFetch(status: number, body: unknown) {
  const fn = vi.fn().mockResolvedValue(
    new Response(body === undefined ? null : JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }),
  );
  vi.stubGlobal("fetch", fn);
  return fn;
}

afterEach(() => vi.unstubAllGlobals());

describe("api.request", () => {
  it("encodes repeated query params (e.g. skill_ids) and parses JSON", async () => {
    const fetchFn = mockFetch(200, [{ id: "1" }]);
    const data = await request<{ id: string }[]>("GET", "/api/discover", undefined, { skill_ids: ["a", "b"], min_proficiency: 3, timezone: "" });
    expect(data).toEqual([{ id: "1" }]);
    expect(fetchFn.mock.calls[0][0]).toBe("/api/discover?skill_ids=a&skill_ids=b&min_proficiency=3");
  });

  it("turns the backend error envelope into an ApiError with friendly validation text", async () => {
    mockFetch(422, { error: { code: "validation_error", message: "Request validation failed", details: [{ field: "topic", message: "too short" }] } });
    const err = (await request("POST", "/api/requests", {}).catch((e: unknown) => e)) as ApiError;
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(422);
    expect(err.friendly).toBe("topic: too short");
  });

  it("returns undefined for 204 No Content", async () => {
    mockFetch(204, undefined);
    await expect(request("DELETE", "/api/me/skills/x")).resolves.toBeUndefined();
  });
});
