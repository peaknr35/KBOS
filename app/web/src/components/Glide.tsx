import { useRef, type CSSProperties } from "react";
import { useGlideBar, useGlideNumber } from "../lib/motion";

/** A live number that glides to each new value (anime.js) instead of jumping. */
export function GlideNum({ value, format }: { value: number; format?: (n: number) => string }) {
  const ref = useRef<HTMLSpanElement>(null);
  useGlideNumber(ref, value, format);
  return <span ref={ref} className="glide-num" />;
}

/** A progress or level bar (0–1) whose fill eases to each new value; moves as a transform, so it stays smooth even
 *  when it updates many times a second. */
export function GlideBar({ value, className, style }: { value: number; className?: string; style?: CSSProperties }) {
  const ref = useRef<HTMLSpanElement>(null);
  useGlideBar(ref, value);
  return <span ref={ref} className={`glide-bar ${className || ""}`} style={style} />;
}
