import { useEffect, useState } from "react";
import { Smartphone } from "lucide-react";
import { api } from "../lib/api";

const QUIET = 2;   // light border around the code, in cells, so cameras find its edges

/** The QR code drawn by React from the server's grid of cells: data in, elements out, no markup from anywhere. */
function QrCode({ cells, label }: { cells: string[]; label: string }) {
  const size = cells.length + QUIET * 2;
  return (
    <svg className="pair-qr" viewBox={`0 0 ${size} ${size}`} role="img" aria-label={label} shapeRendering="crispEdges">
      <rect width={size} height={size} fill="#ffffff" />
      {cells.flatMap((row, y) => [...row].map((c, x) => c === "1"
        ? <rect key={`${x}-${y}`} x={x + QUIET} y={y + QUIET} width={1} height={1} fill="#0b0d12" /> : null))}
    </svg>
  );
}

/** Scan to open KBOS on your phone (M33). The code holds your tailnet address only, never a token: your Tailscale
 *  login is what lets the phone in. Hidden until `kbos remote tailscale` has opened the phone door. */
export function PairPhone() {
  const [pair, setPair] = useState<{ url: string; cells: string[] } | null>(null);
  const [off, setOff] = useState("");
  useEffect(() => { api<{ url: string; cells: string[] }>("/api/pocket/pair").then(setPair).catch((e) => setOff(e.message)); }, []);
  return (
    <div className="card">
      <h3><Smartphone size={15} /> Your phone</h3>
      {pair ? (
        <div className="pair-phone">
          <QrCode cells={pair.cells} label={"QR code for " + pair.url} />
          <div className="col small pair-text">
            <span>Scan with the phone's camera, with Tailscale on and signed in to the same account.</span>
            <code>{pair.url}</code>
            <span className="muted">Then Share → Add to Home Screen. The code holds the address only, no token.</span>
          </div>
        </div>
      ) : <div className="small muted">{off.includes("phone door") ? "Run `kbos remote tailscale` on this PC to use KBOS from your phone." : "Phone pairing isn't available here."}</div>}
    </div>
  );
}
