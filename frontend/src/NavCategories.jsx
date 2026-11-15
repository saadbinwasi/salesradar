import { useEffect, useRef, useState } from "react";

/* Desktop navbar ki doosri row (Shein jaisi): Categories ▾ | All Sale | Women | Men | Kids.
   "Categories" par poora mega-menu khulta hai. Mobile par chhupi rehti hai. */

const fmt = (n) => Number(n || 0).toLocaleString();

export default function NavCategories({ tree, active, page, onSelect, onGo, onOpenGrid }) {
  const [open, setOpen] = useState(false);
  const ref = useRef(null);
  const rowRef = useRef(null);
  const slide = (dx) => rowRef.current && rowRef.current.scrollBy({ left: dx, behavior: "smooth" });

  useEffect(() => {
    if (!open) return undefined;
    const onDown = (event) => {
      if (ref.current && !ref.current.contains(event.target)) setOpen(false);
    };
    const onKey = (event) => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const genders = tree && Array.isArray(tree.genders) ? tree.genders.filter((g) => g.count > 0) : [];
  if (!genders.length) return null;

  const pick = (g, c, t) => {
    setOpen(false);
    onSelect(g, c, t);
  };

  return (
    <div className="navcats" ref={ref}>
      <div className="navcats-wrap">
      <div className="navcats-row" ref={rowRef}>
        <button type="button" className={`navcats-btn ${open ? "open" : ""}`} aria-expanded={open} onClick={() => (onOpenGrid && window.matchMedia("(max-width:900px)").matches ? onOpenGrid() : setOpen((v) => !v))}>
          Categories <span aria-hidden="true">▾</span>
        </button>
        <button type="button" className={`navcats-btn ${page === "home" ? "on" : ""}`} onClick={() => { setOpen(false); onGo("home"); }}>
          Home
        </button>
        <button type="button" className={`navcats-btn ${active === "All" ? "on" : ""}`} onClick={() => pick("All", "All", "All")}>
          All Sale
        </button>
        {genders.map((g) => (
          <button key={g.id} type="button" className={`navcats-btn ${active === g.id ? "on" : ""}`} onClick={() => pick(g.id, "All", "All")}>
            {g.label}
          </button>
        ))}
        <button type="button" className={`navcats-btn ${page === "brands" ? "on" : ""}`} onClick={() => { setOpen(false); onGo("brands"); }}>
          Live Sale Brands
        </button>
      </div>
      <button type="button" className="navcats-arrow" aria-label="Scroll left" onClick={() => slide(-200)}>‹</button>
      <button type="button" className="navcats-arrow" aria-label="Scroll right" onClick={() => slide(200)}>›</button>
      </div>

      {open && (
        <div className="navcats-mega" role="menu">
          {genders.map((g) => (
            <div key={g.id} className="navcats-col">
              <button type="button" className="navcats-head" onClick={() => pick(g.id, "All", "All")}>
                {g.label} <span>{fmt(g.count)}</span>
              </button>
              <div className="navcats-list">
                {(g.categories || []).map((cat) => (
                  <div key={cat.name}>
                    <button type="button" className="navcats-link" onClick={() => pick(g.id, cat.name, "All")}>
                      {cat.name}
                    </button>
                    {Array.isArray(cat.children) &&
                      cat.children.map((child) => (
                        <button
                          key={child.name}
                          type="button"
                          className="navcats-link sub"
                          onClick={() =>
                            child.as === "category" ? pick(g.id, child.name, "All") : pick(g.id, cat.name, child.name)
                          }
                        >
                          {child.name}
                        </button>
                      ))}
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
