import { useEffect, useState } from "react";

/* Browse menu: Men / Women / Kids -> categories -> (Ready To Wear ke) types.
   Counts /api/menu-tree se aate hain (list ke filter jaisi hi ginti).
   Desktop par baayen taraf panel; mobile par hamburger se poori screen ka menu. */

const fmt = (n) => Number(n || 0).toLocaleString();
const same = (a, b) => String(a).toLowerCase() === String(b).toLowerCase();

export default function MenuTree({ tree, gender, category, rtwType, resultCount, onSelect, inline = false }) {
  const [panelOpen, setPanelOpen] = useState(false);
  const [expanded, setExpanded] = useState(() => new Set());

  // menu khula ho to peeche ka page scroll na ho
  useEffect(() => {
    if (!panelOpen) return undefined;
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = previous;
    };
  }, [panelOpen]);

  function toggle(key) {
    setExpanded((current) => {
      const next = new Set(current);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  }

  function pick(nextGender, nextCategory, nextType, closePanel = true) {
    onSelect(nextGender, nextCategory, nextType);
    if (closePanel) setPanelOpen(false);
  }

  const noFilter = gender === "All" && category === "All";
  const genderLabel =
    tree && tree.genders ? (tree.genders.find((g) => same(g.id, gender)) || {}).label : null;
  const selectionLabel = noFilter
    ? "Browse categories"
    : [
        genderLabel || (gender !== "All" ? gender : null),
        category !== "All" ? category : null,
        category !== "All" && rtwType !== "All" ? rtwType : null,
      ]
        .filter(Boolean)
        .join(" / ");

  return (
    <nav className={`menu-nav${inline ? " inline" : ""}`} aria-label="Browse by category">
      <button
        type="button"
        className="menu-toggle"
        aria-label="Open categories menu"
        aria-expanded={panelOpen}
        onClick={() => setPanelOpen(true)}
      >
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
          <path d="M4 7h16M4 12h16M4 17h16" />
        </svg>
        <span className="menu-toggle-text">{selectionLabel}</span>
      </button>

      <div className={`menu-panel ${panelOpen ? "open" : ""}`}>
        <div className="menu-drawer-head">
          <button
            type="button"
            className="menu-close"
            aria-label="Close menu"
            onClick={() => setPanelOpen(false)}
          >
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
              <path d="M5 5l14 14M19 5L5 19" />
            </svg>
          </button>
          <span>Browse</span>
        </div>

        <div className="menu-scroll">
          <div className="menu-title">Browse</div>

          {tree === null && <p className="menu-note">Menu load ho raha hai…</p>}
          {tree === false && <p className="menu-note">Menu load nahi ho saka.</p>}

          {tree && (
            <>
              <button
                type="button"
                className={`menu-row m1 ${noFilter ? "on" : ""}`}
                onClick={() => pick("All", "All", "All")}
              >
                <span>All products</span>
                <span className="menu-cnt">{fmt(tree.total)}</span>
              </button>

              <div className="menu-sep" />

              {tree.genders
                .filter((g) => g.count > 0)
                .map((g) => {
                  const gOpen = expanded.has(g.id);
                  return (
                    <div key={g.id}>
                      <button
                        type="button"
                        className="menu-row m1"
                        aria-expanded={gOpen}
                        onClick={() => toggle(g.id)}
                      >
                        <span>{g.label}</span>
                        <span className="menu-end">
                          <span className="menu-cnt">{fmt(g.count)}</span>
                          <span className={`menu-chev ${gOpen ? "open" : ""}`} />
                        </span>
                      </button>

                      {gOpen && (
                        <>
                          <button
                            type="button"
                            className={`menu-row m2 ${same(gender, g.id) && category === "All" ? "on" : ""}`}
                            onClick={() => pick(g.id, "All", "All")}
                          >
                            <span>All {g.label}</span>
                            <span className="menu-cnt">{fmt(g.count)}</span>
                          </button>

                          {g.categories.map((cat) => {
                            const key = `${g.id}|${cat.name}`;
                            const kids = Array.isArray(cat.children) ? cat.children : [];
                            const catSelected =
                              same(gender, g.id) && category !== "All" && same(category, cat.name);

                            if (kids.length === 0) {
                              return (
                                <button
                                  key={key}
                                  type="button"
                                  className={`menu-row m2 ${catSelected ? "on" : ""}`}
                                  onClick={() => pick(g.id, cat.name, "All")}
                                >
                                  <span>{cat.name}</span>
                                  <span className="menu-cnt">{fmt(cat.count)}</span>
                                </button>
                              );
                            }

                            const cOpen = expanded.has(key);
                            return (
                              <div key={key}>
                                <button
                                  type="button"
                                  className={`menu-row m2 ${catSelected && rtwType === "All" ? "on" : ""}`}
                                  aria-expanded={cOpen}
                                  onClick={() => {
                                    pick(g.id, cat.name, "All", false);
                                    toggle(key);
                                  }}
                                >
                                  <span>{cat.name}</span>
                                  <span className="menu-end">
                                    <span className="menu-cnt">{fmt(cat.count)}</span>
                                    <span className={`menu-chev ${cOpen ? "open" : ""}`} />
                                  </span>
                                </button>

                                {cOpen &&
                                  kids.map((child) => (
                                    <button
                                      key={`${key}|${child.name}`}
                                      type="button"
                                      className={`menu-row m3 ${
                                        (child.as === "category"
                                          ? same(gender, g.id) && same(category, child.name)
                                          : catSelected && rtwType === child.name)
                                          ? "on"
                                          : ""
                                      }`}
                                      onClick={() =>
                                        child.as === "category"
                                          ? pick(g.id, child.name, "All")
                                          : pick(g.id, cat.name, child.name)
                                      }
                                    >
                                      <span>{child.name}</span>
                                      <span className="menu-cnt">{fmt(child.count)}</span>
                                    </button>
                                  ))}
                              </div>
                            );
                          })}
                        </>
                      )}
                    </div>
                  );
                })}
            </>
          )}
        </div>

        <div className="menu-drawer-foot">
          <button type="button" className="menu-show" onClick={() => setPanelOpen(false)}>
            Show {fmt(resultCount)} products
          </button>
        </div>
      </div>
    </nav>
  );
}
