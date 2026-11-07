import { useEffect, useRef, useState } from "react";
import "./CombineOrder.css";

/**
 * Combine order overlay (simple, no animation).
 * Add-to-cart starts when the overlay opens; on success we go to the cart,
 * on failure the user can try again or go back to the wishlist.
 */
export default function CombineOrder({ open, brand, count, addToCart, onSuccess, onClose }) {
  const [failed, setFailed] = useState(false);
  const [runId, setRunId] = useState(0);
  const cbRef = useRef({ addToCart, onSuccess, onClose });
  cbRef.current = { addToCart, onSuccess, onClose };

  useEffect(() => {
    if (open) setRunId((n) => n + 1);
  }, [open]);

  useEffect(() => {
    if (!runId || !open) return;
    let cancelled = false;
    setFailed(false);
    Promise.resolve()
      .then(() => cbRef.current.addToCart())
      .then(
        () => { if (!cancelled) cbRef.current.onSuccess?.(); },
        () => { if (!cancelled) setFailed(true); }
      );
    return () => { cancelled = true; };
  }, [runId, open]);

  if (!open) return null;

  return (
    <div className="co2" role="dialog" aria-modal="true" aria-label={`Combining your ${brand} order`}>
      <div className="co2-box">
        {failed ? (
          <>
            <p className="co2-text"><b>Couldn&apos;t add your items.</b><br />Please try again.</p>
            <div className="co2-btns">
              <button className="co2-primary" type="button" onClick={() => setRunId((n) => n + 1)}>Try again</button>
              <button className="co2-ghost" type="button" onClick={() => cbRef.current.onClose?.()}>Back to wishlist</button>
            </div>
          </>
        ) : (
          <>
            <div className="co2-spin" aria-hidden="true" />
            <p className="co2-text">Taking you to <b>{brand}&apos;s cart</b>…</p>
          </>
        )}
      </div>
    </div>
  );
}
