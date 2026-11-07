import { useEffect, useRef, useState } from "react";
import "./SplashLoader.css";

const MIN_MS = 900;   // logo at least this long, so it never just flashes
const FADE_MS = 350;

export default function SplashLoader({ loading, onDone }) {
  const [mounted, setMounted] = useState(!!loading);
  const [leaving, setLeaving] = useState(false);
  const startRef = useRef(Date.now());

  useEffect(() => {
    if (loading) setMounted(true);
  }, [loading]);

  useEffect(() => {
    if (loading || !mounted) return undefined;
    const wait = Math.max(0, MIN_MS - (Date.now() - startRef.current));
    const t1 = setTimeout(() => setLeaving(true), wait);
    const t2 = setTimeout(() => {
      setMounted(false);
      if (onDone) onDone();
    }, wait + FADE_MS);
    return () => {
      clearTimeout(t1);
      clearTimeout(t2);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [loading, mounted]);

  if (!mounted) return null;
  return (
    <div className={`splash${leaving ? " splash-out" : ""}`} role="status" aria-label="Loading">
      <img className="splash-logo" src="/saleradar-logo.png" alt="SaleRadar" />
      <div className="splash-bar" aria-hidden="true"><span /></div>
    </div>
  );
}
