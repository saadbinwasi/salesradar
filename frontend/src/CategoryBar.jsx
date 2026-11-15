import { useRef } from "react";

/* Shein jaisi category bar: Women | Men | Kids  ->  categories  ->  sub-categories.
   Mobile par swipe, desktop par arrows. */

function Row({ children, className = "" }) {
  const ref = useRef(null);
  const scroll = (dx) => ref.current && ref.current.scrollBy({ left: dx, behavior: "smooth" });
  return (
    <div className={`cbar-rowwrap ${className}`}>
      <button type="button" className="cbar-arrow l" aria-label="Scroll left" onClick={() => scroll(-240)}>‹</button>
      <div className="cbar-row" ref={ref}>{children}</div>
      <button type="button" className="cbar-arrow r" aria-label="Scroll right" onClick={() => scroll(240)}>›</button>
    </div>
  );
}

export default function CategoryBar({ tree, gender, category, rtwType, onSelect }) {
  const genders = tree && Array.isArray(tree.genders) ? tree.genders.filter((g) => g.count > 0) : [];
  if (!genders.length) return null;

  const active = genders.find((g) => g.id === gender) || null;
  const cats = active && Array.isArray(active.categories) ? active.categories : [];
  const activeCat =
    cats.find((c) => c.name === category) ||
    cats.find(
      (c) => Array.isArray(c.children) && c.children.some((ch) => ch.as === "category" && ch.name === category),
    ) ||
    null;
  const kids = activeCat && Array.isArray(activeCat.children) ? activeCat.children : [];

  return (
    <nav className="cbar" aria-label="Browse by category">
      <Row className="cbar-tabs">
        <button type="button" className={`cbar-tab ${!active ? "on" : ""}`} onClick={() => onSelect("All", "All", "All")}>
          All
        </button>
        {genders.map((g) => (
          <button
            key={g.id}
            type="button"
            className={`cbar-tab ${active && active.id === g.id ? "on" : ""}`}
            onClick={() => onSelect(g.id, "All", "All")}
          >
            {g.label}
          </button>
        ))}
      </Row>

      {active && (
        <Row className="cbar-cats">
          <button
            type="button"
            className={`cbar-pill ${category === "All" ? "on" : ""}`}
            onClick={() => onSelect(active.id, "All", "All")}
          >
            All {active.label}
          </button>
          {cats.map((cat) => (
            <button
              key={cat.name}
              type="button"
              className={`cbar-pill ${activeCat && activeCat.name === cat.name ? "on" : ""}`}
              onClick={() => onSelect(active.id, cat.name, "All")}
            >
              {cat.name}
            </button>
          ))}
        </Row>
      )}

      {active && activeCat && kids.length > 0 && (
        <Row className="cbar-subs">
          <button
            type="button"
            className={`cbar-pill sub ${category === activeCat.name && rtwType === "All" ? "on" : ""}`}
            onClick={() => onSelect(active.id, activeCat.name, "All")}
          >
            All {activeCat.name}
          </button>
          {kids.map((child) => {
            const isCat = child.as === "category";
            const on = isCat ? category === child.name : category === activeCat.name && rtwType === child.name;
            return (
              <button
                key={child.name}
                type="button"
                className={`cbar-pill sub ${on ? "on" : ""}`}
                onClick={() =>
                  isCat ? onSelect(active.id, child.name, "All") : onSelect(active.id, activeCat.name, child.name)
                }
              >
                {child.name}
              </button>
            );
          })}
        </Row>
      )}
    </nav>
  );
}
