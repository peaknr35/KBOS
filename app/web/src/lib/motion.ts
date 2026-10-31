import { useEffect, useLayoutEffect, useRef, type RefObject } from "react";
import { animate, createAnimatable, spring, stagger } from "animejs";

/** One motion system for the whole dashboard (anime.js v4). Calm and quick: things ease out in 150–350 ms, what you
 *  touch settles on a soft spring, and only transform and opacity move (no layout work, so it stays smooth).
 *  Anyone who asks their system for less motion gets none: every helper here jumps straight to the end state. */

export const MOTION = {
  fast: 150,
  base: 240,
  slow: 350,
  ease: "out(3)",
  settle: spring({ bounce: 0.12, duration: 360 }),     // drags, folds, panels going home: settles, barely bounces
  step: 28,                                            // stagger between list items
  maxStagger: 10,                                      // items after the 10th arrive together: lists never feel slow
} as const;

const query = typeof window !== "undefined" ? window.matchMedia?.("(prefers-reduced-motion: reduce)") : undefined;
/** The system's "reduce motion" setting decides, unless this browser says otherwise: localStorage `kbos.motion` =
 *  "on" (always animate) or "off" (never). */
export const reducedMotion = () => {
  let pref: string | null = null;
  try { pref = localStorage.getItem("kbos.motion"); } catch { /* private mode */ }
  return pref === "off" ? true : pref === "on" ? false : !!query?.matches;
};
const ms = (d: number) => (reducedMotion() ? 0 : d);

/** The rise uses the CSS `translate` property, not `transform`: panels that centre themselves with a transform stay
 *  centred, and an element already offset by `translate` (a panel you dragged) only fades. Cleared when done. */
const canRise = (el: Element) => {
  const t = getComputedStyle(el).translate;
  return !t || t === "none" || t === "0px";
};
const clearRise = (els: Element[]) => () => els.forEach((el) => { if (el instanceof HTMLElement) el.style.translate = ""; });

/** Fade in and rise a few pixels. */
export function enter(el: Element, delay = 0) {
  const base = { opacity: { from: 0 }, duration: ms(MOTION.base), delay: ms(delay), ease: MOTION.ease };
  return canRise(el)
    ? animate(el, { ...base, translate: { from: "0px 6px", to: "0px 0px" }, onComplete: clearRise([el]) })
    : animate(el, base);
}

/** Fade out and sink a little; resolves when it's gone (then remove it from the page). */
export function exit(el: Element): Promise<unknown> {
  const base = { opacity: 0, duration: ms(MOTION.fast), ease: "in(2)" };
  return (canRise(el) ? animate(el, { ...base, translate: "0px 4px" }) : animate(el, base)).then(() => undefined);
}

/** New items in a list flow in one after another. Items seen before stay put, so a refresh never re-animates. */
const seen = new WeakSet<Element>();
export function listIn(root: Element | null, selector: string) {
  if (!root) return;
  const fresh = [...root.querySelectorAll(selector)].filter((el) => !seen.has(el));
  fresh.forEach((el) => seen.add(el));
  if (!fresh.length || reducedMotion()) return;
  const rising = fresh.filter(canRise);
  animate(fresh, {
    opacity: { from: 0 }, duration: MOTION.base, ease: MOTION.ease,
    delay: stagger(MOTION.step, { modifier: (v: number) => Math.min(v, MOTION.step * MOTION.maxStagger) }),
  });
  if (rising.length) {
    animate(rising, {
      translate: { from: "0px 8px", to: "0px 0px" }, duration: MOTION.base, ease: MOTION.ease, onComplete: clearRise(rising),
      delay: stagger(MOTION.step, { modifier: (v: number) => Math.min(v, MOTION.step * MOTION.maxStagger) }),
    });
  }
}

export function useListIn(ref: RefObject<Element | null>, selector: string, deps: unknown[]) {
  useLayoutEffect(() => listIn(ref.current, selector), deps); // eslint-disable-line react-hooks/exhaustive-deps
}

/** Watch the page: anything that appears with the `fade` class eases in (screens, cards, panels, toasts). One place
 *  for it, so every screen opens the same way. Runs before paint, so nothing flashes. */
const ENTERS = ".fade, .tl-item, .worker, .modal-bg, .toast, .menu-pop, .thought";
export function startAutoEnter(root: HTMLElement = document.body) {
  const go = (el: Element) => {
    if (seen.has(el)) return;
    seen.add(el);
    if (el.classList.contains("modal-bg")) animate(el, { opacity: { from: 0 }, duration: ms(MOTION.fast), ease: MOTION.ease });
    else enter(el);
  };
  root.querySelectorAll(ENTERS).forEach(go);
  const mo = new MutationObserver((records) => {
    for (const r of records) for (const n of r.addedNodes) {
      if (!(n instanceof Element)) continue;
      if (n.matches(ENTERS)) go(n);
      n.querySelectorAll?.(ENTERS).forEach(go);
    }
  });
  mo.observe(root, { childList: true, subtree: true });
  return () => mo.disconnect();
}

/** A number that glides to its new value instead of jumping. The element must be rendered EMPTY (`<span ref={r} />`):
 *  this hook owns its text and writes it directly, before paint, with no React render per frame. */
export function useGlideNumber(ref: RefObject<HTMLElement | null>, value: number, format: (n: number) => string = (n) => Math.round(n).toLocaleString()) {
  const shown = useRef<{ v: number } | null>(null);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (shown.current === null || reducedMotion() || !Number.isFinite(value)) {
      shown.current = { v: value };
      el.textContent = format(value);
      return;
    }
    const anim = animate(shown.current, {
      v: value, duration: MOTION.slow, ease: MOTION.ease,
      onUpdate: () => { if (shown.current) el.textContent = format(shown.current.v); },
    });
    return () => { anim.pause(); };
  }, [value]); // eslint-disable-line react-hooks/exhaustive-deps
}

/** A bar (0–1) that eases to each new value; driven as scaleX, so frequent updates (firing levels) stay cheap. */
export function useGlideBar(ref: RefObject<HTMLElement | null>, value: number) {
  const a = useRef<ReturnType<typeof createAnimatable> | null>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.transformOrigin = "left center";
    a.current = createAnimatable(el, { scaleX: ms(MOTION.slow), ease: MOTION.ease });
    return () => { a.current?.revert(); a.current = null; };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const v = Math.max(0, Math.min(1, value || 0));
    (a.current?.scaleX as ((n: number) => void) | undefined)?.(v);
  }, [value]);
}

/** Glide an element's CSS `translate` back to zero on a soft spring (Reset layout). */
export function settleHome(el: Element) {
  return animate(el, { translate: "0px 0px", duration: ms(MOTION.slow), ease: reducedMotion() ? "linear" : MOTION.settle });
}

/** Open / close a fold (chat history): height from its natural size, then back to auto so content can grow. */
// Transform and opacity only (never height): the panel's size comes from its layout, and transforms stay smooth.
export function unfold(el: HTMLElement) {
  if (reducedMotion()) return;
  animate(el, { opacity: { from: 0 }, translate: { from: "0px 14px", to: "0px 0px" }, duration: MOTION.slow, ease: MOTION.settle,
                onComplete: clearRise([el]) });
}
export function fold(el: HTMLElement): Promise<unknown> {
  if (reducedMotion()) return Promise.resolve();
  return animate(el, { opacity: 0, translate: "0px 14px", duration: MOTION.base, ease: "in(2)" }).then(() => undefined);
}
