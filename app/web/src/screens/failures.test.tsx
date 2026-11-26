import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";

// The real screens with the server failing: a failure must say so (with Retry), never look like "nothing here" or spin forever.
let down = true;
const replies: Record<string, any> = {};
vi.mock("../lib/api", () => ({
  api: vi.fn(async (path: string) => {
    if (down) throw new Error("server is down");
    const key = Object.keys(replies).find((k) => path.startsWith(k));
    return key ? replies[key] : [];
  }),
}));

import { Jobs } from "./Jobs";
import { Knowledge } from "./Knowledge";
import { Today } from "./Today";

beforeEach(() => { down = true; });
afterEach(cleanup);

describe("Jobs when the server fails", () => {
  it("shows the error with Retry instead of 'No finished jobs yet', and recovers on Retry", async () => {
    replies["/api/jobs/log"] = [];
    replies["/api/jobs"] = [];
    const { container } = render(<MemoryRouter><Jobs /></MemoryRouter>);
    const alerts = await screen.findAllByRole("alert");
    expect(alerts.some((a) => /Couldn't load the job history\./.test(a.textContent || "") && /server is down/.test(a.textContent || ""))).toBe(true);
    expect(screen.getAllByText("Retry").length).toBeGreaterThan(0);
    expect(screen.queryByText("No finished jobs yet")).toBeNull();
    expect(screen.queryByText(/Nothing running/)).toBeNull();
    expect(container.querySelector(".spin")).toBeNull();
    down = false;
    for (const b of screen.getAllByText("Retry")) fireEvent.click(b);
    expect(await screen.findByText("No finished jobs yet")).toBeTruthy();
    await waitFor(() => expect(screen.queryByRole("alert")).toBeNull());
  });
});

describe("Knowledge when the server fails", () => {
  it("shows the error with Retry instead of 'No labelled files yet' or 'Nothing indexed yet'", async () => {
    render(<MemoryRouter><Knowledge /></MemoryRouter>);
    const alerts = await screen.findAllByRole("alert");
    expect(alerts.some((a) => /server is down/.test(a.textContent || ""))).toBe(true);
    expect(screen.getAllByText("Retry").length).toBeGreaterThan(0);
    expect(screen.queryByText(/No labelled files yet/)).toBeNull();
    expect(screen.queryByText("Nothing indexed yet")).toBeNull();
  });
});

describe("Today when the server fails", () => {
  it("shows the error with Retry instead of a lone spinner", async () => {
    const { container } = render(<MemoryRouter><Today /></MemoryRouter>);
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toMatch(/Couldn't load today's brief\./);
    expect(alert.textContent).toMatch(/server is down/);
    expect(screen.getByText("Retry")).toBeTruthy();
    expect(container.querySelector(".spin")).toBeNull();
  });
});
