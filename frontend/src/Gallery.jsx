import { useCallback, useEffect, useState } from "react";
import { createPortal } from "react-dom";
import "./Gallery.css";

/* Product ki pictures. Pehli picture foran dikhti hai, baqi API se aati hain
   (/api/product-images/{id}). Na aayen to wahi ek picture rehti hai. */
export default function ImageGallery({ product, apiBase, onClose }) {
  const [images, setImages] = useState(product.image_url ? [product.image_url] : []);
  const [index, setIndex] = useState(0);
  const [loading, setLoading] = useState(Boolean(product.id));
  const count = images.length;

  useEffect(() => {
    if (!product.id) return undefined;
    let cancelled = false;
    fetch(`${apiBase}/api/product-images/${encodeURIComponent(product.id)}`)
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (!cancelled && data && Array.isArray(data.images) && data.images.length) {
          setImages(data.images);
        }
      })
      .catch(() => {})
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [apiBase, product.id]);

  const go = useCallback(
    (step) => setIndex((i) => (count ? (i + step + count) % count : 0)),
    [count]
  );

  useEffect(() => {
    const onKey = (event) => {
      if (event.key === "Escape") onClose();
      else if (event.key === "ArrowRight") go(1);
      else if (event.key === "ArrowLeft") go(-1);
    };
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = previous;
    };
  }, [go, onClose]);

  const dropImage = (src) => {
    setImages((list) => list.filter((url) => url !== src));
    setIndex(0);
  };

  const current = images[Math.min(index, Math.max(count - 1, 0))];

  return createPortal(
    <div className="gallery-backdrop" onClick={onClose}>
      <div
        className="gallery-dialog"
        role="dialog"
        aria-modal="true"
        aria-label={product.title}
        onClick={(event) => event.stopPropagation()}
      >
        <button type="button" className="gallery-close" onClick={onClose} aria-label="Close">
          ×
        </button>

        <div className="gallery-stage">
          {current ? (
            <img
              key={current}
              src={current}
              alt={product.title}
              referrerPolicy="no-referrer"
              onError={() => dropImage(current)}
            />
          ) : (
            <span>No image available</span>
          )}
          {count > 1 && (
            <>
              <button type="button" className="gallery-nav prev" onClick={() => go(-1)} aria-label="Previous photo">
                ‹
              </button>
              <button type="button" className="gallery-nav next" onClick={() => go(1)} aria-label="Next photo">
                ›
              </button>
            </>
          )}
        </div>

        {count > 1 && (
          <div className="gallery-thumbs">
            {images.map((url, i) => (
              <button
                type="button"
                key={url}
                className={i === index ? "active" : ""}
                onClick={() => setIndex(i)}
                aria-label={`Photo ${i + 1}`}
              >
                <img src={url} alt="" loading="lazy" referrerPolicy="no-referrer" />
              </button>
            ))}
          </div>
        )}

        {loading && <p className="gallery-note">Loading more photos…</p>}

        <div className="gallery-meta">
          <strong>{product.title}</strong>
          <a href={product.product_url} target="_blank" rel="noreferrer">
            View on {product.brand || "brand"} →
          </a>
        </div>
      </div>
    </div>,
    document.body
  );
}
