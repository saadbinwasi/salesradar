import { useEffect, useRef, useState } from "react";
import scooterUrl from "./scooter-empty.svg";
import "./CombineOrder.css";

/**
 * Combine order overlay.
 *
 *   <CombineOrder
 *     open={!!combining}                 // show + play when true
 *     brand="Khaadi"
 *     count={3}
 *     addToCart={() => fetch(...)}       // must return a Promise
 *     onSuccess={() => (window.location.href = cartUrl)}
 *     onClose={() => setCombining(null)} // "Back to wishlist" (error state)
 *   />
 *
 * The add-to-cart request starts the moment the overlay opens. The scooter only
 * leaves once that request has succeeded; on failure the box reopens with a
 * "Try again" button.
 */

const RACK_X = 0.221; // where the rack sits inside the scooter art (fraction of width)
const RACK_Y = 0.477; // rack surface (fraction of height from the top)
const PACK_SCALE = 2.1;

const easeOut = (t) => 1 - Math.pow(1 - t, 3);
const easeIn = (t) => t * t * t;

export default function CombineOrder({ open, brand, count, addToCart, onSuccess, onClose }) {
  const [visible, setVisible] = useState(false);
  const [boxState, setBoxState] = useState(""); // "" | closed | tagged | error
  const [caption, setCaption] = useState("packing"); // packing | leaving | error
  const [runId, setRunId] = useState(0);

  const stageRef = useRef(null);
  const roadRef = useRef(null);
  const boxRef = useRef(null);
  const scooterRef = useRef(null);
  const cardsRef = useRef(null);
  const cbRef = useRef({ addToCart, onSuccess, onClose });
  cbRef.current = { addToCart, onSuccess, onClose };

  // open / retry starts a new run
  useEffect(() => {
    if (open) setRunId((n) => n + 1);
    else setVisible(false);
  }, [open]);

  useEffect(() => {
    if (!runId || !open) return;
    let cancelled = false;
    let raf = 0;
    const timers = [];
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    const wait = (ms) => new Promise((r) => timers.push(setTimeout(r, ms)));
    const tween = (ms, fn, ease) =>
      new Promise((res) => {
        const t0 = performance.now();
        const step = (now) => {
          if (cancelled) return res();
          const t = Math.min(1, (now - t0) / ms);
          fn(ease ? ease(t) : t);
          if (t < 1) raf = requestAnimationFrame(step);
          else res();
        };
        raf = requestAnimationFrame(step);
      });

    async function run() {
      setBoxState("");
      setCaption("packing");
      setVisible(true);

      // the real work starts right away, in parallel with the animation
      const ok = Promise.resolve()
        .then(() => cbRef.current.addToCart())
        .then(() => true, () => false);

      await wait(40);
      if (cancelled) return;

      const stage = stageRef.current, road = roadRef.current, box = boxRef.current, scooter = scooterRef.current;
      const W = stage.clientWidth;
      const sw = scooter.offsetWidth, sh = scooter.offsetHeight;
      const bw = box.offsetWidth, bh = box.offsetHeight;
      const roadTop = road.offsetTop;
      const stopX = W / 2 - RACK_X * sw;
      const rackTop = roadTop + RACK_Y * sh;
      const packX = W / 2 - bw / 2;
      const packY = roadTop - 6 - bh;
      const placeBox = (x, y, s) => { box.style.transform = `translate(${x}px, ${y}px) scale(${s})`; };

      scooter.style.transform = "translateX(-120%)";
      placeBox(packX, packY, PACK_SCALE);

      // 1. cards fly into the box
      if (!reduce) {
        const sRect = stage.getBoundingClientRect();
        const mouthX = packX + bw / 2;
        const mouthY = packY + bh - PACK_SCALE * bh * 0.6;
        [...cardsRef.current.children].forEach((c, i) => {
          c.style.transform = "";
          c.style.opacity = "";
          timers.push(setTimeout(() => {
            const r = c.getBoundingClientRect();
            const dx = mouthX - (r.left - sRect.left + r.width / 2);
            const dy = mouthY - (r.top - sRect.top + r.height / 2);
            c.style.transform = `translate(${dx}px, ${dy}px) scale(.35) rotate(${i % 2 ? 14 : -14}deg)`;
            c.style.opacity = "0";
          }, i * 200));
        });
        await wait(cardsRef.current.children.length * 200 + 420);
        if (cancelled) return;
      }

      // 2. close the box
      setBoxState("closed");
      await wait(320);
      if (cancelled) return;

      // 3. wait for the real request; never send the scooter if it failed
      if (!(await ok)) {
        if (cancelled) return;
        setBoxState("error");
        setCaption("error");
        return;
      }
      if (cancelled) return;

      setBoxState("tagged");
      setCaption("leaving");
      if (reduce) {
        await wait(700);
        if (!cancelled) cbRef.current.onSuccess?.();
        return;
      }
      await wait(250);

      // 4. scooter pulls in under the box
      await tween(620, (t) => {
        scooter.style.transform = `translateX(${-sw * 1.1 + t * (stopX + sw * 1.1)}px)`;
      }, easeOut);

      // 5. box drops onto the rack
      const toX = stopX + RACK_X * sw - bw / 2;
      const toY = rackTop - bh;
      await tween(380, (t) => {
        placeBox(packX + (toX - packX) * t, packY + (toY - packY) * t * t, PACK_SCALE + (1 - PACK_SCALE) * t);
      });
      box.animate?.([{ scale: "1.08 .9" }, { scale: "1 1" }], { duration: 220, easing: "ease-out" });
      await wait(160);

      // 6. ride off together
      await tween(720, (t) => {
        const x = stopX + t * (W - stopX + 40);
        scooter.style.transform = `translateX(${x}px)`;
        placeBox(x + RACK_X * sw - bw / 2, toY, 1);
      }, easeIn);

      if (!cancelled) cbRef.current.onSuccess?.();
    }

    run();
    return () => {
      cancelled = true;
      timers.forEach(clearTimeout);
      cancelAnimationFrame(raf);
    };
  }, [runId, open]);

  const items = `${count} ${count === 1 ? "item" : "items"}`;

  return (
    <div
      className={`co${visible ? " is-open" : ""}${caption === "error" ? " has-error" : ""}`}
      role="dialog"
      aria-modal="true"
      aria-label={`Combining your ${brand} order`}
      aria-hidden={!visible}
    >
      <div className="co-stage" ref={stageRef}>
        <div className="co-cards" ref={cardsRef} key={runId}>
          {Array.from({ length: Math.min(count, 4) }, (_, i) => (
            <div className="co-card" key={i}><i /><b /><em /></div>
          ))}
        </div>

        <div ref={boxRef} className={`co-box${boxState ? ` is-${boxState}` : ""}${boxState === "tagged" ? " is-closed" : ""}`}>
          <svg viewBox="0 0 120 112" aria-hidden="true">
            <g stroke="#6a0d13" strokeWidth="3.5" strokeLinejoin="round" strokeLinecap="round">
              <g className="flap-l"><path d="M10 44 h50 l-6 -30 h-40 z" fill="#F2B866" /></g>
              <g className="flap-r"><path d="M110 44 h-50 l6 -30 h40 z" fill="#F2B866" /></g>
              <path d="M10 44 h100 v62 h-100 z" fill="#F6C886" />
              <path d="M10 44 h100 v9 h-100 z" fill="#E9AE5E" stroke="none" />
              <path d="M10 44 h100" fill="none" />
              <rect className="tape" x="52" y="38" width="16" height="22" rx="2" fill="#FF6B3D" stroke="none" />
              <path d="M28 88 C20 82 22 74 28 79 C34 74 36 82 28 88 Z" fill="#FF6B3D" strokeWidth="2.5" />
              <g className="tag">
                <path d="M86 52 v8" fill="none" strokeWidth="2.5" />
                <rect x="66" y="60" width="44" height="30" rx="6" fill="#fff" />
                <circle cx="88" cy="65" r="2.2" fill="#6a0d13" stroke="none" />
                <text x="88" y="78" textAnchor="middle" stroke="none" fill="#6a0d13"
                  fontFamily="Outfit, system-ui, sans-serif" fontWeight="800" fontSize="10">{brand}</text>
                <text x="88" y="87" textAnchor="middle" stroke="none" fill="#6B6780"
                  fontFamily="Outfit, system-ui, sans-serif" fontWeight="600" fontSize="7">{items}</text>
              </g>
            </g>
          </svg>
        </div>

        <div className="co-caption" aria-live="polite">
          <p className={caption === "packing" ? "on" : ""}><b>Packing</b> your {brand} order…</p>
          <p className={caption === "leaving" ? "on" : ""}>Taking you to <b>{brand}&apos;s cart</b>…</p>
          <p className={`err${caption === "error" ? " on" : ""}`}><b>Couldn&apos;t add your items.</b> Please try again.</p>
        </div>

        <div className="co-retry">
          <button className="primary" type="button" onClick={() => setRunId((n) => n + 1)}>Try again</button>
          <button className="ghost" type="button" onClick={() => cbRef.current.onClose?.()}>Back to wishlist</button>
        </div>

        <div className="co-road" ref={roadRef}>
          <div className="co-scooter" ref={scooterRef}>
            <img src={scooterUrl} alt="" draggable="false" />
          </div>
        </div>
      </div>
    </div>
  );
}
