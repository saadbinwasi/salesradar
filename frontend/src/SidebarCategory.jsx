import { useState } from "react";

/* Desktop: Shein jaisa left "Filter" panel + breadcrumb. */

function findActive(tree, gender, category) {
  const genders = tree && Array.isArray(tree.genders) ? tree.genders.filter((g) => g.count > 0) : [];
  const g = genders.find((x) => x.id === gender) || null;
  const cats = g && Array.isArray(g.categories) ? g.categories : [];
  const c =
    cats.find((x) => x.name === category) ||
    cats.find((x) => Array.isArray(x.children) && x.children.some((ch) => ch.as === "category" && ch.name === category)) ||
    null;
  return { genders, g, cats, c };
}

export function FilterSection({ title, defaultOpen = true, children }) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <section className={`fsec ${open ? "open" : ""}`}>
      <button type="button" className="fsec-head" aria-expanded={open} onClick={() => setOpen(!open)}>
        <span>{title}</span>
        <span className="fsec-ico" aria-hidden="true">{open ? "−" : "+"}</span>
      </button>
      {open && <div className="fsec-body">{children}</div>}
    </section>
  );
}

export function Crumbs({ tree, gender, category, rtwType, onSelect }) {
  const { g, c } = findActive(tree, gender, category);
  const parts = [{ label: "Home", go: () => onSelect("All", "All", "All") }];
  if (g) parts.push({ label: g.label, go: () => onSelect(g.id, "All", "All") });
  if (g && c) parts.push({ label: c.name, go: () => onSelect(g.id, c.name, "All") });
  if (g && c && rtwType && rtwType !== "All") parts.push({ label: rtwType });
  else if (g && category && category !== "All" && !c) parts.push({ label: category });
  return (
    <nav className="crumbs" aria-label="Breadcrumb">
      {parts.map((p, i) => (
        <span key={i} className="crumb-item">
          {i > 0 && <span className="crumb-sep">/</span>}
          {p.go && i < parts.length - 1 ? (
            <button type="button" onClick={p.go}>{p.label}</button>
          ) : (
            <span className="crumb-cur">{p.label}</span>
          )}
        </span>
      ))}
    </nav>
  );
}

export default function SidebarCategory({ tree, gender, category, rtwType, onSelect }) {
  const { genders, g, cats, c } = findActive(tree, gender, category);
  const [open, setOpen] = useState({});
  if (!genders.length) return null;

  const isOpen = (name) => (name in open ? open[name] : !!(c && c.name === name));
  const toggle = (name) => setOpen({ ...open, [name]: !isOpen(name) });

  const Row = ({ on, label, count, onClick, sub, expander }) => (
    <div className={`sc-row ${sub ? "sub" : ""} ${on ? "on" : ""}`}>
      <button type="button" className="sc-pick" onClick={onClick} aria-pressed={on}>
        <span className="sc-radio" aria-hidden="true" />
        <span className="sc-label">{label}</span>
        {typeof count === "number" && <span className="sc-count">{count}</span>}
      </button>
      {expander}
    </div>
  );

  return (
    <FilterSection title="Category">
      <div className="sc-list">
        <Row on={!g} label="All" onClick={() => onSelect("All", "All", "All")} />
        {!g &&
          genders.map((x) => (
            <Row key={x.id} label={x.label} count={x.count} onClick={() => onSelect(x.id, "All", "All")} />
          ))}
        {g && (
          <>
            <Row on={category === "All"} label={`All ${g.label}`} count={g.count} onClick={() => onSelect(g.id, "All", "All")} />
            {cats.map((cat) => {
              const kids = Array.isArray(cat.children) ? cat.children : [];
              const open_ = isOpen(cat.name);
              const catOn = c && c.name === cat.name;
              return (
                <div key={cat.name}>
                  <Row
                    on={catOn && rtwType === "All" && category === cat.name}
                    label={cat.name}
                    count={cat.count}
                    onClick={() => onSelect(g.id, cat.name, "All")}
                    expander={
                      kids.length > 0 && (
                        <button type="button" className="sc-exp" aria-label={open_ ? "Collapse" : "Expand"} aria-expanded={open_} onClick={() => toggle(cat.name)}>
                          {open_ ? "−" : "+"}
                        </button>
                      )
                    }
                  />
                  {open_ &&
                    kids.map((ch) => {
                      const asCat = ch.as === "category";
                      const on = asCat ? category === ch.name : catOn && rtwType === ch.name;
                      return (
                        <Row
                          key={ch.name}
                          sub
                          on={on}
                          label={ch.name}
                          count={ch.count}
                          onClick={() => (asCat ? onSelect(g.id, ch.name, "All") : onSelect(g.id, cat.name, ch.name))}
                        />
                      );
                    })}
                </div>
              );
            })}
          </>
        )}
      </div>
    </FilterSection>
  );
}
