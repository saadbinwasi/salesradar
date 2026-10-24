import { useEffect, useState } from "react";
import { createPortal } from "react-dom";

/* Mobile ka full-screen navbar menu: Men / Women / Kids tabs -> categories. */

const fmt = (n) => Number(n || 0).toLocaleString();

export default function MobileNav({ tree, onSelect, onGo, onClose }) {
  const [gid, setGid] = useState(null);
  const [openCat, setOpenCat] = useState(null);

  useEffect(() => {
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = previous;
    };
  }, []);

  const genders = tree && Array.isArray(tree.genders) ? tree.genders.filter((g) => g.count > 0) : [];
  const active = genders.find((g) => g.id === gid) || genders[0] || null;

  return createPortal(
    <div className="mnav" role="dialog" aria-modal="true" aria-label="Menu">
      <div className="mnav-top">
        <button type="button" className="mnav-x" aria-label="Close menu" onClick={onClose}>
          <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden="true">
            <path d="M5 5l14 14M19 5L5 19" />
          </svg>
        </button>
        <span className="mnav-logo">
          Sale<span>Radar</span>
        </span>
      </div>

      {tree === null && <p className="mnav-note">Menu load ho raha hai…</p>}
      {tree === false && <p className="mnav-note">Menu load nahi ho saka.</p>}

      {active && (
        <>
          <div className="mnav-tabs" role="tablist">
            {genders.map((g) => (
              <button
                key={g.id}
                type="button"
                role="tab"
                aria-selected={g.id === active.id}
                className={`mnav-tab ${g.id === active.id ? "on" : ""}`}
                onClick={() => {
                  setGid(g.id);
                  setOpenCat(null);
                }}
              >
                {g.label}
              </button>
            ))}
          </div>

          <div className="mnav-list">
            <button type="button" className="mnav-row" onClick={() => onSelect(active.id, "All", "All")}>
              <span>All {active.label}</span>
              <span className="mnav-cnt">{fmt(active.count)}</span>
            </button>

            {active.categories.map((cat) => {
              const kids = Array.isArray(cat.children) ? cat.children : [];
              if (kids.length === 0) {
                return (
                  <button
                    key={cat.name}
                    type="button"
                    className="mnav-row"
                    onClick={() => onSelect(active.id, cat.name, "All")}
                  >
                    <span>{cat.name}</span>
                    <span className="mnav-cnt">{fmt(cat.count)}</span>
                  </button>
                );
              }
              const isOpen = openCat === cat.name;
              return (
                <div key={cat.name}>
                  <button
                    type="button"
                    className="mnav-row"
                    aria-expanded={isOpen}
                    onClick={() => setOpenCat(isOpen ? null : cat.name)}
                  >
                    <span>{cat.name}</span>
                    <span className="mnav-cnt" style={{ display: "inline-flex", alignItems: "center", gap: 10 }}>
                      {fmt(cat.count)}
                      <span
                        aria-hidden="true"
                        style={{
                          display: "inline-flex",
                          alignItems: "center",
                          justifyContent: "center",
                          width: 26,
                          height: 26,
                          borderRadius: "50%",
                          border: "1.5px solid var(--accent, #3b4bc8)",
                          background: isOpen ? "var(--accent, #3b4bc8)" : "transparent",
                          color: isOpen ? "#fff" : "var(--accent, #3b4bc8)",
                          fontSize: 18,
                          fontWeight: 700,
                          lineHeight: 1,
                        }}
                      >
                        {isOpen ? "−" : "+"}
                      </span>
                    </span>
                  </button>
                  {isOpen && (
                    <>
                      <button
                        type="button"
                        className="mnav-row sub"
                        onClick={() => onSelect(active.id, cat.name, "All")}
                      >
                        <span>All {cat.name}</span>
                        <span className="mnav-cnt">{fmt(cat.count)}</span>
                      </button>
                      {kids.map((child) => (
                        <button
                          key={child.name}
                          type="button"
                          className="mnav-row sub"
                          onClick={() =>
                            child.as === "category"
                              ? onSelect(active.id, child.name, "All")
                              : onSelect(active.id, cat.name, child.name)
                          }
                        >
                          <span>{child.name}</span>
                          <span className="mnav-cnt">{fmt(child.count)}</span>
                        </button>
                      ))}
                    </>
                  )}
                </div>
              );
            })}
          </div>
        </>
      )}

      <div className="mnav-links">
        <button type="button" className="mnav-link" onClick={() => onGo("home")}>
          Home
        </button>
        <button type="button" className="mnav-link" onClick={() => onGo("brands")}>
          Live Sale Brands
        </button>
        <button type="button" className="mnav-cta" onClick={() => onGo("brands")}>
          Explore sales ↗
        </button>
      </div>
    </div>,
    document.body
  );
}
