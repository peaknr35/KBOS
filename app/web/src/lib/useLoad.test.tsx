import { afterEach, describe, expect, it } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { useLoad } from "./useLoad";
import { Empty, LoadError, NotFound } from "../components/ui";
import { ErrorBoundary } from "../components/ErrorBoundary";

afterEach(cleanup);

function List({ fn }: { fn: () => Promise<string[]> }) {
  const l = useLoad(fn);
  if (l.error) return <LoadError what="jobs" error={l.error} retry={l.retry} busy={l.loading} />;
  if (!l.data) return <div>loading</div>;
  return l.data.length === 0 ? <Empty title="No finished jobs yet" /> : <div>{l.data.join(",")}</div>;
}

describe("useLoad + LoadError", () => {
  it("shows the failure with a Retry, not the empty state, and recovers on Retry", async () => {
    let fail = true;
    let n = 0;
    const fn = async () => { n++; if (fail) throw new Error("server is down"); return ["a", "b"]; };
    render(<List fn={fn} />);
    expect(await screen.findByText(/server is down/)).toBeTruthy();
    expect(screen.getByRole("alert")).toBeTruthy();
    expect(screen.queryByText("No finished jobs yet")).toBeNull();
    fail = false;
    const before = n;
    fireEvent.click(screen.getByText("Retry"));
    expect(await screen.findByText("a,b")).toBeTruthy();
    expect(n).toBe(before + 1);
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("shows the empty state only when the load really succeeded with nothing", async () => {
    render(<List fn={async () => []} />);
    expect(await screen.findByText("No finished jobs yet")).toBeTruthy();
  });

  it("keeps the last good data when a quiet reload fails, and reports the error", async () => {
    let fail = false;
    function Both() {
      const l = useLoad(async () => { if (fail) throw new Error("lost the server"); return "fresh"; });
      return <div><span>{l.data}</span>{l.error && <span>err: {l.error}</span>}<button onClick={() => l.reload()}>again</button></div>;
    }
    render(<Both />);
    expect(await screen.findByText("fresh")).toBeTruthy();
    fail = true;
    fireEvent.click(screen.getByText("again"));
    expect(await screen.findByText("err: lost the server")).toBeTruthy();
    expect(screen.getByText("fresh")).toBeTruthy();
  });

  it("still delivers an answer that takes longer than the poll gap", async () => {
    let n = 0, startedBeforeFirstAnswer = 0;
    const slow = () => new Promise<string>((ok) => {
      n++;
      setTimeout(() => { if (!startedBeforeFirstAnswer) startedBeforeFirstAnswer = n; ok("slow answer"); }, 30);
    });
    function Polled() {
      const l = useLoad(slow, [], 10);
      return <div>{l.loading ? "loading" : l.data}</div>;
    }
    render(<Polled />);
    expect(await screen.findByText("slow answer")).toBeTruthy();
    expect(startedBeforeFirstAnswer).toBe(1);   // the ticks that found it in flight did not start a second request
  });

  it("a reload() during a slow request waits for it, then loads once more", async () => {
    let n = 0;
    const slow = () => new Promise<string>((ok) => { const mine = ++n; setTimeout(() => ok(`answer ${mine}`), 30); });
    function Live() {
      const l = useLoad(slow);
      return <div><span>{l.data ?? "loading"}</span><button onClick={() => l.reload()}>event</button></div>;
    }
    render(<Live />);
    fireEvent.click(screen.getByText("event"));
    fireEvent.click(screen.getByText("event"));
    expect(await screen.findByText("answer 1")).toBeTruthy();   // the first answer is not thrown away
    expect(await screen.findByText("answer 2")).toBeTruthy();   // and the events get one fresh load, not one each
    expect(n).toBe(2);
  });
});

describe("ErrorBoundary", () => {
  it("shows what went wrong and a Reload button instead of a blank page", () => {
    const Boom = (): JSX.Element => { throw new Error("render exploded"); };
    const quiet = console.error;
    console.error = () => {};               // React logs the caught error; keep the test output readable
    try { render(<ErrorBoundary><Boom /></ErrorBoundary>); } finally { console.error = quiet; }
    expect(screen.getByRole("alert")).toBeTruthy();
    expect(screen.getByText(/render exploded/)).toBeTruthy();
    expect(screen.getByText("Reload")).toBeTruthy();
  });
});

describe("NotFound", () => {
  it("names the unknown address and offers a way back", () => {
    render(
      <MemoryRouter initialEntries={["/no-such-screen"]}>
        <Routes><Route path="/today" element={<div>today</div>} /><Route path="*" element={<NotFound />} /></Routes>
      </MemoryRouter>,
    );
    expect(screen.getByText("Nothing at this address")).toBeTruthy();
    expect(screen.getByText("/no-such-screen")).toBeTruthy();
    expect(screen.getByText("Back to the brain")).toBeTruthy();
  });
});
