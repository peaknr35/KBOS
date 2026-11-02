import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";

const calls: { path: string; opts?: any }[] = [];
const replies: Record<string, any> = {};
vi.mock("../lib/api", () => ({
  api: vi.fn(async (path: string, opts?: any) => {
    calls.push({ path, opts });
    return replies[path] ?? { ok: true };
  }),
}));

import { HowMade, ReviewInbox } from "./TrustReview";
import { ProofPanels } from "./ProofPanels";
import { SECTIONS } from "../lib/nav";

afterEach(() => { cleanup(); calls.length = 0; });

const waiting = [{ id: "mem_1", kind: "fact", content: "I live in Porto", status: "proposed", trust: "medium", created_at: "2026-11-01T10:00:00+00:00",
  source: { source_type: "claude", source_id: "mcp", excerpt: "I live in Porto", created_at: "2026-11-01", label: "an AI tool, through MCP" },
  rival: { id: "mem_0", content: "I live in Lisbon", created_at: "2026-10-01T10:00:00+00:00" } }];

describe("the review inbox", () => {
  it("shows who proposed it and both sides of a conflict", async () => {
    replies["/api/memory/review"] = waiting;
    render(<MemoryRouter><ReviewInbox /></MemoryRouter>);
    expect(await screen.findByText("I live in Porto")).toBeTruthy();
    expect(screen.getByText("I live in Lisbon")).toBeTruthy();
    expect(screen.getByText(/an AI tool, through MCP/)).toBeTruthy();
  });

  it("keeps, edits & keeps, and rejects through the right endpoints", async () => {
    replies["/api/memory/review"] = waiting;
    render(<MemoryRouter><ReviewInbox /></MemoryRouter>);
    fireEvent.click(await screen.findByText(/^Reject$/));
    await waitFor(() => expect(calls.some((c) => c.path === "/api/memory/mem_1/reject")).toBe(true));
    fireEvent.click(screen.getByText(/Edit & keep/));
    fireEvent.change(screen.getByLabelText("Your wording"), { target: { value: "I live in Braga" } });
    fireEvent.click(screen.getByLabelText("Keep your version"));
    await waitFor(() => expect(calls.find((c) => c.path === "/api/memory/mem_1/edit")?.opts.body.text).toBe("I live in Braga"));
    fireEvent.click(screen.getByText(/^Keep$/));
    await waitFor(() => expect(calls.some((c) => c.path === "/api/memory/mem_1/approve")).toBe(true));
  });
});

describe("how an answer was made", () => {
  it("lists what was used and what was left out, with why", () => {
    render(<HowMade p={{ memories_used: [{ id: "m1", kind: "fact", content: "I live in Lisbon", trust: "high", from: "you said it (remember)" }],
      memories_left_out: [{ id: "m2", content: "I live in Porto", reason: "waiting for your approval" }],
      documents_cited: [{ id: "S1", title: "Address card" }], documents_not_cited: [], passages_left_out: [],
      passages_flagged: [{ title: "Neighbourhood notes", reason: "contains instruction-like text" }] }} />);
    expect(screen.getByText(/1 memories, 1 cited, 1 left out/)).toBeTruthy();
    expect(screen.getByText(/waiting for your approval/)).toBeTruthy();
    expect(screen.getByText(/Flagged passage: Neighbourhood notes/)).toBeTruthy();
  });
});

describe("proof and the rail", () => {
  it("shows approved answers and measured time", async () => {
    replies["/api/answers"] = [{ id: "a1", question: "What is the weekend callout fee?", status: "approved", approved_at: "2026-11-01T10:00:00+00:00" }];
    replies["/api/timings"] = { summary: "2 cases · 10.0 min saved per case (83% faster)", timings: [] };
    render(<ProofPanels />);
    expect(await screen.findByText("What is the weekend callout fee?")).toBeTruthy();
    expect(await screen.findByText(/83% faster/)).toBeTruthy();
  });

  it("groups every screen once, memory & trust second, lab folded", () => {
    expect(SECTIONS.map((s) => s.key)).toEqual(["ask", "trust", "knowledge", "agents", "lab"]);
    const all = SECTIONS.flatMap((s) => s.items.map((i) => i.to));
    expect(new Set(all).size).toBe(all.length);
    expect(SECTIONS[1].items.map((i) => i.to)).toEqual(["/memory", "/evals"]);
    expect(SECTIONS.find((s) => s.key === "lab")?.folded).toBe(true);
  });
});

describe("pocket", () => {
  it("folds what memory needs into one line, and opens the inbox", async () => {
    const { MemoryToCheck } = await import("./TrustReview");
    replies["/api/memory/health"] = { waiting: 1, conflicts: 0, unconfirmed: 2 };
    replies["/api/memory/review"] = waiting;
    render(<MemoryRouter><MemoryToCheck /></MemoryRouter>);
    fireEvent.click(await screen.findByText("1 waiting for you"));
    expect(await screen.findByText("I live in Porto")).toBeTruthy();
    expect(screen.getByText("2 still true?")).toBeTruthy();
  });
});
