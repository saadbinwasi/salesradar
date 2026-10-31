import { useEffect, useRef, useState } from "react";
import scooterUrl from "./scooter.svg";
import "./ScooterLoader.css";

/**
 * Salesman scooter loader.
 *
 *   <ScooterLoader loading={isLoading} />
 *
 * - While `loading` is true, the scooter keeps riding across the screen and
 *   writes "salesman." behind it.
 * - When `loading` turns false, the current ride finishes, the tagline shows,
 *   and the loader fades out and removes itself.
 * - If data arrives in under 300 ms, the loader never appears (no flash).
 */
const RIDE = 3000;
const HOLD = 2200;
const FADE = 450;
const CYCLE = RIDE + HOLD + FADE;
const SHOW_DELAY = 0;

// quick pull-away, then a steady cruise
function easeRide(t) {
  const k = 0.15;
  return t < k ? (t * t) / (2 * k) : (t - k / 2) / (1 - k / 2);
}

export default function ScooterLoader({
  loading,
  name = "salesman",
  tagline = (
    <>
      <b>Pakistan&apos;s top brand sales</b>, on one platform
    </>
  ),
  onDone,
}) {
  const [phase, setPhase] = useState(loading ? "waiting" : "gone"); // waiting | riding | out | gone
  const rootRef = useRef(null);
  const scooterRef = useRef(null);
  const wordRef = useRef(null);
  const finishingRef = useRef(false);
  const onDoneRef = useRef(onDone);
  onDoneRef.current = onDone;

  // start / restart when loading begins
  useEffect(() => {
    if (loading) {
      finishingRef.current = false;
      setPhase("waiting");
      const t = setTimeout(() => setPhase((p) => (p === "waiting" ? "riding" : p)), SHOW_DELAY);
      return () => clearTimeout(t);
    }
    // loading finished
    finishingRef.current = true;
    setPhase((p) => {
      if (p === "waiting") {
        onDoneRef.current?.();
        return "gone"; // data was fast: skip the loader entirely
      }
      return p;
    });
  }, [loading]);

  // animation loop
  useEffect(() => {
    if (phase !== "riding") return;
    const root = rootRef.current;
    const scooter = scooterRef.current;
    const word = wordRef.current;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    if (reduce) {
      root.classList.add("show-tag");
      word.style.clipPath = "none";
      if (finishingRef.current) {
        const t = setTimeout(() => setPhase("out"), 600);
        return () => clearTimeout(t);
      }
      const id = setInterval(() => finishingRef.current && setPhase("out"), 200);
      return () => clearInterval(id);
    }

    let raf = 0;
    const t0 = performance.now();

    // Ek hi ride: jab tak data load ho raha hai scooter dheere aage badhta hai
    // (90% tak, kabhi wapas shuru nahi hota). Data aate hi bachi hui doori
    // jaldi poori karta hai, tagline dikhata hai, phir fade out.
    const WAIT_MAX = 0.9;
    const WAIT_TAU = 2400;
    const FIN_MS = 750;
    const FIN_HOLD = 1100;
    let finishStart = null;
    let p0 = 0;
    let lastP = 0;

    const frame = (now) => {
      const W = root.clientWidth;
      const sw = scooter.offsetWidth;
      let p;

      if (!finishingRef.current) {
        const t = now - t0;
        const ramp = Math.min(1, t / 250);
        p = WAIT_MAX * (1 - Math.exp(-t / WAIT_TAU)) * (ramp * ramp * (3 - 2 * ramp));
        lastP = p;
      } else {
        if (finishStart === null) {
          finishStart = now;
          p0 = lastP;
        }
        const u = Math.min(1, (now - finishStart) / FIN_MS);
        p = p0 + (1 - p0) * (1 - Math.pow(1 - u, 2));
        if (u >= 1) {
          root.classList.add("show-tag");
          if (now - finishStart > FIN_MS + FIN_HOLD) {
            setPhase("out");
            return;
          }
        }
      }

      const x = -sw * 1.1 + p * (W + sw * 1.2);
      scooter.style.transform = `translateX(${x}px)`;
      const r = word.getBoundingClientRect();
      const rear = x + sw * 0.2;
      const shown = Math.max(0, Math.min(1, (rear - r.left) / r.width));
      word.style.clipPath = `inset(-10% ${(1 - shown) * 100}% -10% 0)`;
      raf = requestAnimationFrame(frame);
    };

    raf = requestAnimationFrame(frame);
    return () => cancelAnimationFrame(raf);
  }, [phase]);

  // fade out, then unmount
  useEffect(() => {
    if (phase !== "out") return;
    onDoneRef.current?.();
    const t = setTimeout(() => setPhase("gone"), 800);
    return () => clearTimeout(t);
  }, [phase]);

  if (phase === "gone" || phase === "waiting") return null;

  return (
    <div
      ref={rootRef}
      className={`sl-root${phase === "out" ? " is-out" : ""}`}
      role="status"
      aria-live="polite"
      aria-label={`Loading ${name}`}
    >
      <div className="sl-road">
        <p ref={wordRef} className="sl-word">
          {name}
          <span className="sl-dot">.</span>
        </p>
        <div ref={scooterRef} className="sl-scooter">
          <img src={scooterUrl} alt="" draggable="false" />
        </div>
      </div>
      <p className="sl-tag">{tagline}</p>
    </div>
  );
}