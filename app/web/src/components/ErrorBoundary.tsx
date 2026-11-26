import { Component, type ErrorInfo, type ReactNode } from "react";

/** Wraps the whole app (main.tsx): a render error shows what broke and a Reload button instead of a blank page. */
export class ErrorBoundary extends Component<{ children: ReactNode }, { error: Error | null; stack: string }> {
  state = { error: null as Error | null, stack: "" };
  static getDerivedStateFromError(error: Error) { return { error }; }
  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("KBOS dashboard crashed:", error, info.componentStack);
    this.setState({ stack: info.componentStack || "" });
  }
  render() {
    const { error, stack } = this.state;
    if (!error) return this.props.children;
    return (
      <div role="alert" style={{ maxWidth: 720, margin: "10vh auto", padding: 16 }}>
        <div className="card col" style={{ gap: 10 }}>
          <h2 style={{ margin: 0 }}>The dashboard hit an error</h2>
          <div>Your data is safe on the server; only this page stopped. Reload to carry on.</div>
          <div className="error-box" style={{ wordBreak: "break-word" }}>{error.name}: {error.message}</div>
          {stack && (
            <details className="small muted">
              <summary>Where it happened (for a bug report)</summary>
              <pre style={{ whiteSpace: "pre-wrap", margin: "6px 0 0" }}>{stack.trim()}</pre>
            </details>
          )}
          <div className="row">
            <button className="btn btn-primary" onClick={() => window.location.reload()}>Reload</button>
            <button className="btn" onClick={() => window.location.assign("/")}>Go to the home screen</button>
          </div>
        </div>
      </div>
    );
  }
}
