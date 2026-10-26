import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import "./Gallery.css";
import { loadGallery, sized } from "./galleryApi";

/* Full-screen photo viewer: swipe, pinch / double-tap zoom, drag when zoomed,
   swipe down (or x / Esc) to close. Pictures /api/product-images/{id} se aati
   hain; na aayen to card ki apni picture rehti hai. */

const MAX_SCALE = 5;
const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
const mid = (a, b) => ({ x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 });
const dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
const RESET = { s: 1, x: 0, y: 0 };

export default function ImageGallery({ product, apiBase, onClose }) {
  const [images, setImages] = useState(product.image_url ? [product.image_url] : []);
  const [index, setIndex] = useState(0);
  const [loading, setLoading] = useState(Boolean(product.id || product.product_url));
  const [view, setViewState] = useState(RESET);
  const [drag, setDrag] = useState({ x: 0, y: 0 });
  const [animate, setAnimate] = useState(false);
  const [hint, setHint] = useState(true);
  const [hi, setHi] = useState(() => new Set());
  const [raw, setRaw] = useState(() => new Set());

  const stageRef = useRef(null);
  const closeRef = useRef(null);
  const viewRef = useRef(RESET);
  const indexRef = useRef(0);
  const countRef = useRef(images.length);
  const ptrs = useRef(new Map());
  const gest = useRef(null);
  const lastTap = useRef({ t: 0, x: 0, y: 0 });
  const onCloseRef = useRef(onClose);
  const count = images.length;

  const baseW = useMemo(() => {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    return clamp(Math.round(window.innerHeight * 0.85 * dpr), 800, 2000);
  }, []);
  const hiW = Math.min(3000, baseW * 2);

  useEffect(() => {
    onCloseRef.current = onClose;
  }, [onClose]);

  useEffect(() => {
    countRef.current = images.length;
  }, [images]);

  useEffect(() => {
    if (!(product.id || product.product_url)) return undefined;
    let cancelled = false;
    loadGallery(apiBase, product.id || product.product_url).then((data) => {
      if (cancelled) return;
      if (data && Array.isArray(data.images) && data.images.length) setImages(data.images);
      setLoading(false);
    });
    return () => {
      cancelled = true;
    };
  }, [apiBase, product.id, product.product_url]);

  const setView = useCallback((next, anim = false) => {
    viewRef.current = next;
    setViewState(next);
    setAnimate(anim);
  }, []);

  const size = () => {
    const el = stageRef.current;
    return { w: el ? el.clientWidth : 0, h: el ? el.clientHeight : 0 };
  };

  const clampPan = (v) => {
    const { w, h } = size();
    const mx = ((v.s - 1) * w) / 2;
    const my = ((v.s - 1) * h) / 2;
    return { s: v.s, x: clamp(v.x, -mx, mx), y: clamp(v.y, -my, my) };
  };

  const zoomAt = useCallback(
    (nextScale, cx, cy, anim) => {
      const el = stageRef.current;
      if (!el) return;
      const ns = clamp(nextScale, 1, MAX_SCALE);
      const v = viewRef.current;
      const r = el.getBoundingClientRect();
      const rx = cx - r.left - r.width / 2;
      const ry = cy - r.top - r.height / 2;
      const ratio = ns / v.s;
      let next = { s: ns, x: (v.x - rx) * ratio + rx, y: (v.y - ry) * ratio + ry };
      if (next.s <= 1.01) next = RESET;
      else {
        const mx = ((next.s - 1) * r.width) / 2;
        const my = ((next.s - 1) * r.height) / 2;
        next = { s: next.s, x: clamp(next.x, -mx, mx), y: clamp(next.y, -my, my) };
      }
      setView(next, anim);
    },
    [setView]
  );

  const zoomCenter = useCallback(
    (factor) => {
      const el = stageRef.current;
      if (!el) return;
      const r = el.getBoundingClientRect();
      zoomAt(viewRef.current.s * factor, r.left + r.width / 2, r.top + r.height / 2, true);
    },
    [zoomAt]
  );

  const go = useCallback(
    (i) => {
      const next = clamp(i, 0, Math.max(countRef.current - 1, 0));
      indexRef.current = next;
      setIndex(next);
      setDrag({ x: 0, y: 0 });
      setView(RESET, true);
    },
    [setView]
  );

  /* keyboard + scroll lock + focus */
  useEffect(() => {
    const onKey = (event) => {
      if (event.key === "Escape") onCloseRef.current();
      else if (event.key === "ArrowRight") go(indexRef.current + 1);
      else if (event.key === "ArrowLeft") go(indexRef.current - 1);
      else if (event.key === "+" || event.key === "=") zoomCenter(1.6);
      else if (event.key === "-") zoomCenter(1 / 1.6);
      else if (event.key === "0") zoomCenter(0.0001);
    };
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    window.addEventListener("keydown", onKey);
    if (closeRef.current) closeRef.current.focus();
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = previous;
    };
  }, [go, zoomCenter]);

  /* mouse wheel zoom (needs a non-passive listener) */
  useEffect(() => {
    const el = stageRef.current;
    if (!el) return undefined;
    const onWheel = (event) => {
      event.preventDefault();
      setHint(false);
      zoomAt(viewRef.current.s * Math.exp(-event.deltaY * 0.0025), event.clientX, event.clientY, false);
    };
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => el.removeEventListener("wheel", onWheel);
  }, [zoomAt]);

  /* hint fades by itself */
  useEffect(() => {
    const timer = setTimeout(() => setHint(false), 3800);
    return () => clearTimeout(timer);
  }, []);

  const safeIndex = Math.min(index, Math.max(count - 1, 0));
  const current = images[safeIndex];
  const needHi = view.s > 1.3;

  /* zoom par bari (HD) picture pehle chupke se load, phir swap: flicker nahi */
  useEffect(() => {
    if (!needHi || !current || hi.has(current) || raw.has(current)) return undefined;
    let alive = true;
    const probe = new Image();
    probe.referrerPolicy = "no-referrer";
    probe.onload = () => {
      if (alive) setHi((prev) => new Set(prev).add(current));
    };
    probe.src = sized(current, hiW);
    return () => {
      alive = false;
    };
  }, [needHi, current, hi, raw, hiW]);

  const onPointerDown = (event) => {
    if (event.target.closest(".gallery-nav")) return;
    setHint(false);
    try {
      event.currentTarget.setPointerCapture(event.pointerId);
    } catch {
      /* ignore */
    }
    ptrs.current.set(event.pointerId, { x: event.clientX, y: event.clientY });
    const v = viewRef.current;
    if (ptrs.current.size === 2) {
      const [a, b] = Array.from(ptrs.current.values());
      gest.current = { mode: "pinch", d0: dist(a, b) || 1, s0: v.s, x0: v.x, y0: v.y, m0: mid(a, b) };
    } else if (ptrs.current.size === 1) {
      gest.current = {
        mode: null, px: event.clientX, py: event.clientY, x0: v.x, y0: v.y,
        t0: performance.now(), moved: 0,
      };
    }
  };

  const onPointerMove = (event) => {
    const p = ptrs.current.get(event.pointerId);
    const g = gest.current;
    if (!p || !g) return;
    p.x = event.clientX;
    p.y = event.clientY;

    if (g.mode === "pinch" && ptrs.current.size === 2) {
      const [a, b] = Array.from(ptrs.current.values());
      const m = mid(a, b);
      const ns = clamp((g.s0 * dist(a, b)) / g.d0, 1, MAX_SCALE);
      const r = stageRef.current.getBoundingClientRect();
      const rx = g.m0.x - r.left - r.width / 2;
      const ry = g.m0.y - r.top - r.height / 2;
      const ratio = ns / g.s0;
      setView(
        clampPan({
          s: ns,
          x: (g.x0 - rx) * ratio + rx + (m.x - g.m0.x),
          y: (g.y0 - ry) * ratio + ry + (m.y - g.m0.y),
        })
      );
      return;
    }
    if (ptrs.current.size !== 1) return;

    const dx = event.clientX - g.px;
    const dy = event.clientY - g.py;
    g.moved = Math.max(g.moved, Math.hypot(dx, dy));

    if (viewRef.current.s > 1.01) {
      setView(clampPan({ s: viewRef.current.s, x: g.x0 + dx, y: g.y0 + dy }));
      return;
    }
    if (g.mode === null && g.moved > 8) {
      g.mode = Math.abs(dx) > Math.abs(dy) ? "swipe" : dy > 0 ? "dismiss" : "none";
    }
    if (g.mode === "swipe") {
      const atEdge =
        (indexRef.current === 0 && dx > 0) || (indexRef.current === countRef.current - 1 && dx < 0);
      setDrag({ x: atEdge ? dx * 0.3 : dx, y: 0 });
      setAnimate(false);
    } else if (g.mode === "dismiss") {
      setDrag({ x: 0, y: dy });
      setAnimate(false);
    }
  };

  const endPointer = (event) => {
    const map = ptrs.current;
    if (!map.delete(event.pointerId) || !gest.current) return;

    if (map.size === 1) {
      const q = Array.from(map.values())[0];
      let v = viewRef.current;
      if (v.s < 1.05) {
        v = RESET;
        setView(v, true);
      }
      gest.current = {
        mode: v.s > 1 ? null : "none", px: q.x, py: q.y, x0: v.x, y0: v.y,
        t0: performance.now(), moved: 99,
      };
      return;
    }
    if (map.size > 0) return;

    const cur = gest.current;
    gest.current = null;
    const dx = event.clientX - (cur.px || 0);
    const dy = event.clientY - (cur.py || 0);
    const dt = Math.max(performance.now() - (cur.t0 || 0), 1);

    if (cur.mode === "pinch") {
      if (viewRef.current.s < 1.05) setView(RESET, true);
      return;
    }
    if (cur.mode === "swipe") {
      const { w } = size();
      let next = indexRef.current;
      if ((Math.abs(dx) > w * 0.2 || Math.abs(dx) / dt > 0.5) && Math.abs(dx) > 30) {
        next += dx < 0 ? 1 : -1;
      }
      go(next);
      return;
    }
    if (cur.mode === "dismiss") {
      if (dy > 110) onCloseRef.current();
      else {
        setDrag({ x: 0, y: 0 });
        setAnimate(true);
      }
      return;
    }
    if (cur.moved < 8 && dt < 350 && event.type === "pointerup") {
      const now = performance.now();
      const last = lastTap.current;
      if (now - last.t < 320 && Math.hypot(event.clientX - last.x, event.clientY - last.y) < 30) {
        lastTap.current = { t: 0, x: 0, y: 0 };
        zoomAt(viewRef.current.s > 1.05 ? 1 : 2.5, event.clientX, event.clientY, true);
      } else {
        lastTap.current = { t: now, x: event.clientX, y: event.clientY };
      }
    }
  };

  /* sized URL na chale to pehle asli URL try karo, phir hi picture hatao */
  const imageFailed = (url) => {
    if (!raw.has(url)) {
      setRaw((prev) => new Set(prev).add(url));
      return;
    }
    setImages((list) => list.filter((u) => u !== url));
    indexRef.current = 0;
    setIndex(0);
    setView(RESET);
  };

  const slideSrc = (url, i) => {
    if (raw.has(url)) return url;
    if (i === safeIndex && hi.has(url)) return sized(url, hiW);
    return sized(url, baseW);
  };

  const veil = 1 - Math.min(Math.abs(drag.y) / 420, 0.65);
  const zoomed = view.s > 1.02;

  return createPortal(
    <div className="gallery-viewer" style={{ "--veil": veil }} role="dialog" aria-modal="true" aria-label={product.title}>
      <div className="gallery-bar">
        <div className="gallery-meta">
          <b>{product.title}</b>
          <span>{count > 1 ? `${safeIndex + 1} / ${count}` : product.brand || ""}</span>
        </div>
        <button type="button" className="gallery-ctl" onClick={() => zoomCenter(1 / 1.6)} aria-label="Zoom out">−</button>
        <button type="button" className="gallery-ctl" onClick={() => zoomCenter(1.6)} aria-label="Zoom in">+</button>
        <button type="button" className="gallery-ctl" ref={closeRef} onClick={onClose} aria-label="Close">×</button>
      </div>

      <div
        className="gallery-stage"
        ref={stageRef}
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={endPointer}
        onPointerCancel={endPointer}
      >
        {hint && count > 0 && (
          <div className="gallery-hint">
            {count > 1 ? "Swipe · " : ""}pinch or double-tap to zoom · swipe down to close
          </div>
        )}
        <div
          className="gallery-track"
          style={{
            transform: `translate3d(calc(${-safeIndex * 100}% + ${drag.x}px), ${drag.y}px, 0)`,
            transition: animate ? "transform .28s cubic-bezier(.2,.8,.2,1)" : "none",
          }}
        >
          {images.map((url, i) => (
            <div
              className="gallery-slide"
              key={url}
              style={i === 0 && product.image_url ? { backgroundImage: `url("${product.image_url}")` } : undefined}
            >
              {Math.abs(i - safeIndex) <= 1 && (
                <img
                  src={slideSrc(url, i)}
                  alt={i === safeIndex ? product.title : ""}
                  draggable={false}
                  referrerPolicy="no-referrer"
                  onError={() => imageFailed(url)}
                  style={
                    i === safeIndex
                      ? {
                          transform: `translate3d(${view.x}px, ${view.y}px, 0) scale(${view.s})`,
                          transition: animate ? "transform .22s cubic-bezier(.2,.8,.2,1)" : "none",
                        }
                      : undefined
                  }
                />
              )}
            </div>
          ))}
          {!current && <div className="gallery-slide"><span>No image available</span></div>}
        </div>

        {count > 1 && (
          <>
            <button type="button" className="gallery-ctl gallery-nav prev" onClick={() => go(safeIndex - 1)} aria-label="Previous photo">‹</button>
            <button type="button" className="gallery-ctl gallery-nav next" onClick={() => go(safeIndex + 1)} aria-label="Next photo">›</button>
          </>
        )}
        {zoomed && <div className="gallery-zoomtag">{Math.round(view.s * 100)}%</div>}
      </div>

      <div className="gallery-foot">
        {count > 1 && (
          <div className="gallery-thumbs">
            {images.map((url, i) => (
              <button
                type="button"
                key={url}
                aria-current={i === safeIndex ? "true" : "false"}
                onClick={() => go(i)}
                aria-label={`Photo ${i + 1}`}
              >
                <img src={raw.has(url) ? url : sized(url, 160)} alt="" loading="lazy" referrerPolicy="no-referrer" />
              </button>
            ))}
          </div>
        )}
        <div className="gallery-links">
          {loading && <span>Loading more photos…</span>}
          <a href={product.product_url} target="_blank" rel="noreferrer">
            View on {product.brand || "brand"} →
          </a>
        </div>
      </div>
    </div>,
    document.body
  );
}
