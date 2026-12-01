import { afterEach, describe, expect, it, vi } from "vitest";
import { fetchStates, inspectOperation } from "./api";

function mockResponse(body: unknown, status = 200) {
  const mock = vi.fn().mockResolvedValue(new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  }));
  vi.stubGlobal("fetch", mock);
  return mock;
}

describe("API client", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("uses the current origin and returns a normalized state response", async () => {
    const fetchMock = mockResponse({ source: "synthetic", returned_count: 0, states: [] });
    await expect(fetchStates()).resolves.toMatchObject({ source: "synthetic", returned_count: 0 });
    expect(fetchMock.mock.calls[0][0]).toBe("/api/aircraft/states");
  });

  it("raises on failed API responses", async () => {
    mockResponse({}, 503);
    await expect(fetchStates()).rejects.toThrow("API request failed (503)");
  });

  it("reports the API validation detail", async () => {
    mockResponse({ detail: [{ msg: "Invalid callsign" }] }, 422);
    await expect(fetchStates()).rejects.toThrow("Invalid callsign");
  });

  it("reports an HTML response from a misconfigured API origin", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("<html></html>")));
    await expect(fetchStates()).rejects.toThrow("unexpected response");
  });

  it("serializes explicit filters", async () => {
    const fetchMock = mockResponse({});
    await fetchStates({ callsign: "FPDEMO", on_ground: "false" });
    expect(fetchMock.mock.calls[0][0]).toContain("callsign=FPDEMO");
    expect(fetchMock.mock.calls[0][0]).toContain("on_ground=false");
  });

  it("preserves repeated state identifiers and moves path identifiers out of the query", async () => {
    const statesMock = mockResponse({});
    await inspectOperation("states", { icao24: ["3c6444", "3e1bf9"], extended: true });
    expect(statesMock.mock.calls[0][0]).toBe("/api/aircraft/states?icao24=3c6444&icao24=3e1bf9&extended=true");
    const trackMock = mockResponse({});
    await inspectOperation("track", { icao24: "3c6444", timestamp: 1700000000 });
    expect(trackMock.mock.calls[0][0]).toBe("/api/aircraft/3c6444/track?timestamp=1700000000");
  });

  it("rejects unknown operations, invalid identifiers and invalid JSON values", async () => {
    const fetchMock = mockResponse({});
    await expect(inspectOperation("constructor", {})).rejects.toThrow("Unsupported inspector operation");
    await expect(inspectOperation("track", { icao24: ".." })).rejects.toThrow("valid icao24");
    await expect(inspectOperation("states", null)).rejects.toThrow("JSON object");
    await expect(inspectOperation("states", { callsign: {} })).rejects.toThrow("Invalid value");
    expect(fetchMock).not.toHaveBeenCalled();
  });
});
