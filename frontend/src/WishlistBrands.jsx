import { useRef, useState } from "react";
import { createPortal } from "react-dom";
import CombineOrder from "./components/CombineOrder/CombineOrder.jsx";

function isShopifyUrl(url) {
  const value = String(url || "");
  return value.includes("/products/") && !/\.html(\?|$)/i.test(value);
}

function money(value) {
  return "Rs. " + Math.round(value).toLocaleString("en-US");
}

const SAPPHIRE_CODES = { XS: "XSM", S: "SML", M: "MDM", L: "LRG", XL: "XLG" };
const SAPPHIRE_MAX_ITEMS = 10;
const SAPPHIRE_GAP_MS = 1000;

function isSapphireUrl(url) {
  return /sapphireonline\./i.test(String(url || ""));
}

function sapphirePid(url, size) {
  const clean = String(url || "").split("?")[0].split("#")[0];
  const file = clean.split("/").pop() || "";
  const rtw = file.match(/^(.+)_999\.html$/i);
  if (rtw) {
    const code = SAPPHIRE_CODES[String(size || "").toUpperCase()];
    return code ? `${rtw[1]}-${code}-999` : null;
  }
  const plain = file.replace(/\.html$/i, "");
  return plain || null;
}

function availableSizes(product) {
  const list = Array.isArray(product.sizes) ? product.sizes : [];
  return list
    .map((item) => (typeof item === "string" ? { size: item, available: true } : item))
    .filter((item) => item && item.size && item.available !== false)
    .map((item) => String(item.size));
}

function defaultSize(product) {
  const avail = availableSizes(product);
  const pref = String(product.selected_variant || "");
  return avail.includes(pref) ? pref : avail[0] || "";
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function isKhaadiUrl(url) {
  return /khaadi\.com/i.test(String(url || ""));
}

function groupByBrand(products) {
  const map = new Map();
  products.forEach((product) => {
    const name = product.brand || "Other";
    if (!map.has(name)) map.set(name, []);
    map.get(name).push(product);
  });
  return [...map.entries()]
    .map(([name, items]) => {
      const total = items.reduce((sum, p) => sum + (Number(p.price) || 0), 0);
      const was = items.reduce(
        (sum, p) => sum + (Number(p.original_price) || Number(p.price) || 0),
        0
      );
      return {
        name,
        items,
        total,
        save: Math.max(0, was - total),
        shopify: items.every((p) => isShopifyUrl(p.product_url)),
        sapphire: items.every((p) => isSapphireUrl(p.product_url)),
        khaadi: items.every((p) => isKhaadiUrl(p.product_url)),
      };
    })
    .sort((a, b) => b.save - a.save);
}

function useSizePicks(items) {
  const [sizes, setSizes] = useState({});
  const sizeFor = (p) => {
    if (sizes[p.product_url] !== undefined) return sizes[p.product_url];
    const avail = availableSizes(p);
    return avail.length === 1 ? avail[0] : "";
  };
  const missing = items.filter((p) => availableSizes(p).length > 1 && !sizeFor(p)).length;
  return { setSizes, sizeFor, missing };
}

function SizePicker({ items, sizeFor, setSizes }) {
  if (items.length === 0) return null;
  const multi = items.filter((p) => availableSizes(p).length > 1);
  const chosen = multi.filter((p) => sizeFor(p)).length;
  return (
    <div className="wl-sizes">
      <div className="wl-sizes-head">
        <strong>{multi.length > 0 ? "Choose your sizes" : "Your sizes"}</strong>
        {multi.length > 0 && (
          <span>
            {chosen}/{multi.length} selected
          </span>
        )}
      </div>
      {items.map((p) => {
        const avail = availableSizes(p);
        const current = sizeFor(p);
        const needsPick = avail.length > 1;
        return (
          <div className={`wl-size-item${needsPick && !current ? " todo" : ""}`} key={p.product_url}>
            {p.image_url && <img className="wl-size-img" src={p.image_url} alt="" loading="lazy" />}
            <div className="wl-size-body">
              <span className="wl-size-title">{p.title}</span>
              {needsPick ? (
                <div className="wl-chips" role="radiogroup" aria-label={`Size for ${p.title}`}>
                  {avail.map((size) => (
                    <button
                      type="button"
                      role="radio"
                      aria-checked={current === size}
                      key={size}
                      className={`wl-chip${current === size ? " on" : ""}`}
                      onClick={() => setSizes((cur) => ({ ...cur, [p.product_url]: size }))}
                    >
                      {size}
                    </button>
                  ))}
                </div>
              ) : (
                <div className="wl-chips">
                  {avail.length === 1 ? (
                    <span className="wl-chip on static">{avail[0]}</span>
                  ) : (
                    <span className="wl-size-note">Size nahi hai</span>
                  )}
                </div>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}

function CartBar({ group, apiBase }) {
  const [combining, setCombining] = useState(false);
  const [note, setNote] = useState("");
  const { setSizes, sizeFor, missing } = useSizePicks(group.items);
  const cartUrlRef = useRef("");
  const failNoteRef = useRef("");
  const busy = combining;

  function openCart() {
    if (busy || missing > 0) return;
    setNote("");
    setCombining(true);
  }

  // overlay yahi chalata hai: cart-link banao; fail hua to overlay "Try again" dikhata hai
  async function addToCart() {
    try {
      const params = new URLSearchParams();
      group.items.forEach((p) => {
        params.append("u", p.product_url);
        params.append("s", sizeFor(p));
      });
      const res = await fetch(`${apiBase}/api/cart-link?${params.toString()}`);
      if (!res.ok) throw new Error("cart-link failed");
      const data = await res.json();
      if (!data.cart_url) {
        const soldOut = new Error("sold out");
        soldOut.soldOut = true;
        throw soldOut;
      }
      cartUrlRef.current = data.cart_url;
    } catch (error) {
      failNoteRef.current = error && error.soldOut
        ? "Sab items sold out hain, cart nahi ban saka."
        : "Cart nahi ban saka. Dobara koshish karo.";
      throw error;
    }
  }

  function onCombineSuccess() {
    window.location.href = cartUrlRef.current;
  }

  function onCombineClose() {
    setCombining(false);
    setNote(failNoteRef.current);
  }

  return (
    <div className="wl-bar">
      {combining &&
        createPortal(
          <CombineOrder
            open
            brand={group.name}
            count={group.items.length}
            addToCart={addToCart}
            onSuccess={onCombineSuccess}
            onClose={onCombineClose}
          />,
          document.body
        )}
      <div className="wl-totals">
        <span className="wl-total-label">Total</span>
        <div className="wl-total-row">
          <strong className="wl-total">{money(group.total)}</strong>
          {group.save > 0 && <span className="wl-save">You save {money(group.save)}</span>}
        </div>
      </div>
      <SizePicker items={group.items} sizeFor={sizeFor} setSizes={setSizes} />
      <button type="button" className="wl-cart-btn" onClick={openCart} disabled={busy || missing > 0}>
        {busy ? "Opening…" : missing > 0 ? "Pehle size chuno" : `Combine order · all ${group.items.length} products`}
      </button>
      {note && (
        <p className="wl-note" role="status">
          {note}
        </p>
      )}
      <p className="wl-disclaimer">
        Please check the price before ordering. Delivery charges are set by the brand and added at checkout.
      </p>
    </div>
  );
}

// chhoti alag window: brand ki site yahan add-to-cart karti hai, asli page par overlay chalta hai
function openHelperWindow(name) {
  const w = 120;
  const h = 100;
  const left = Math.max(0, (window.screenX || 0) + (window.outerWidth || 1000) - w - 4);
  const top = Math.max(0, (window.screenY || 0) + (window.outerHeight || 700) - h - 4);
  const win = window.open("", name, `popup=yes,width=${w},height=${h},left=${left},top=${top}`);
  try {
    if (win) {
      win.blur();
      window.focus();
    }
  } catch (error) {
    // ignore
  }
  return win;
}

function closeHelper(ref) {
  try {
    if (ref.current && !ref.current.closed) ref.current.close();
  } catch (error) {
    // ignore
  }
  ref.current = null;
}

function writeWait(tab, text) {
  try {
    tab.document.write(
      `<title>SaleRadar</title><body style='font-family:sans-serif;padding:24px'>${text}</body>`
    );
  } catch (error) {
    // ignore
  }
}

function writeWaitPage(tab, brand) {
  const safe = String(brand || "your").replace(/[<>&"']/g, "");
  try {
    tab.document.write(
      `<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Salesman · ${safe} cart</title>` +
        `<body style="margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;font-family:system-ui,-apple-system,sans-serif;background:#fff;color:#2a1b5c;text-align:center;padding:24px;box-sizing:border-box">` +
        `<div><div style="width:48px;height:48px;border:5px solid #e6e0ef;border-top-color:#ff6b3d;border-radius:50%;margin:0 auto 22px;animation:s 1s linear infinite"></div>` +
        `<h2 style="margin:0 0 10px;font-size:26px">Please wait…</h2>` +
        `<p style="margin:0;color:#6b6780;font-size:16px;line-height:1.5">We are adding your products to your ${safe} cart.<br>Please don't close this tab.</p></div>` +
        `<style>@keyframes s{to{transform:rotate(360deg)}}</style></body>`
    );
    tab.document.close();
  } catch (error) {
    // ignore
  }
}

function BarShell({ group, items, sizeFor, setSizes, missing, combining, onClick, note, overlay }) {
  return (
    <div className="wl-bar">
      {overlay}
      <div className="wl-totals">
        <span className="wl-total-label">Total</span>
        <div className="wl-total-row">
          <strong className="wl-total">{money(group.total)}</strong>
          {group.save > 0 && <span className="wl-save">You save {money(group.save)}</span>}
        </div>
      </div>
      <SizePicker items={items} sizeFor={sizeFor} setSizes={setSizes} />
      <button type="button" className="wl-cart-btn" onClick={onClick} disabled={combining || missing > 0}>
        {combining ? "Opening…" : missing > 0 ? "Pehle size chuno" : `Combine order · all ${items.length} products`}
      </button>
      {note && (
        <p className="wl-note" role="status">
          {note}
        </p>
      )}
      <p className="wl-disclaimer">
        Please check the price before ordering. Delivery charges are set by the brand and added at checkout.
      </p>
    </div>
  );
}

function SapphireBar({ group }) {
  const [combining, setCombining] = useState(false);
  const [note, setNote] = useState("");
  const items = group.items.slice(0, SAPPHIRE_MAX_ITEMS);
  const { setSizes, sizeFor, missing } = useSizePicks(items);
  const tabRef = useRef(null);
  const planRef = useRef(null);
  const waitRef = useRef(null);
  const failNoteRef = useRef("");

  function startCombine() {
    if (combining || missing > 0) return;
    let origin = "";
    try {
      origin = new URL(items[0].product_url).origin;
    } catch (error) {
      setNote("Link theek nahi hai. Products ek ek karke kholo.");
      return;
    }
    const steps = [];
    const manual = [];
    items.forEach((p) => {
      const pid = sapphirePid(p.product_url, sizeFor(p));
      if (pid) {
        steps.push(
          `${origin}/on/demandware.store/Sites-Sapphire-Site/default/Cart-AddProduct?pid=${encodeURIComponent(pid)}&quantity=1`
        );
      } else {
        manual.push(p.title);
      }
    });
    if (steps.length === 0) {
      setNote("Is size ke liye auto add nahi ho sakta. Product kholo aur khud add karo.");
      return;
    }
    const tab = openHelperWindow("");
    if (!tab) {
      setNote("Browser ne tab roka. Pop-ups allow karo aur dobara dabao.");
      return;
    }
    writeWait(tab, "Adding... band mat karo");
    tabRef.current = tab;
    // user ko dikhne wali alag tab; browser dusri tab roke to purana tareeqa chalega
    waitRef.current = null;
    try {
      const waitTab = window.open("", `saleradar_wait_${Date.now()}`);
      if (waitTab) {
        waitRef.current = waitTab;
        writeWaitPage(waitTab, group.name);
      }
    } catch (error) {
      // ignore
    }
    planRef.current = { origin, steps, manual, next: 0 };
    failNoteRef.current = "";
    setNote("");
    setCombining(true);
  }

  async function addToCart() {
    const plan = planRef.current;
    try {
      while (plan.next < plan.steps.length) {
        const tab = tabRef.current;
        if (!tab || tab.closed) throw new Error("window closed");
        tab.location.href = plan.steps[plan.next];
        await sleep(SAPPHIRE_GAP_MS);
        plan.next += 1;
      }
      if (!tabRef.current || tabRef.current.closed) throw new Error("window closed");
    } catch (error) {
      failNoteRef.current = "Add karne wali window beech mein band ho gayi. Sapphire cart check kar lo.";
      throw error;
    }
  }

  async function addToCartWait() {
    try {
      await addToCart();
    } catch (error) {
      closeHelper(waitRef); // overlay ka error / Try again dikhe
      throw error;
    }
    const w = waitRef.current;
    if (w && !w.closed) {
      try {
        w.location.href = `${planRef.current.origin}/cart`;
        planRef.current.waitDone = true;
        waitRef.current = null;
        closeHelper(tabRef);
      } catch (error) {
        // ignore
      }
    }
  }

  function onSuccess() {
    const { origin, manual } = planRef.current;
    if (planRef.current.waitDone) {
      setCombining(false);
      setNote(
        manual.length > 0
          ? `Cart nayi tab mein khul gaya. ${manual.length} item khud add karo (size auto add nahi hua).`
          : "Cart nayi tab mein khul gaya. Ek baar check kar lo ke sab items hain."
      );
      return;
    }
    if (manual.length > 0) {
      const tab = tabRef.current;
      if (tab && !tab.closed) tab.location.href = `${origin}/cart`;
      setCombining(false);
      setNote(`Cart khul gaya. ${manual.length} item khud add karo (size auto add nahi hua). Cart check kar lo.`);
      return;
    }
    closeHelper(tabRef);
    window.location.href = `${origin}/cart`;
  }

  function onClose() {
    closeHelper(tabRef);
    closeHelper(waitRef);
    setCombining(false);
    setNote(failNoteRef.current);
  }

  return (
    <BarShell
      group={group}
      items={items}
      sizeFor={sizeFor}
      setSizes={setSizes}
      missing={missing}
      combining={combining}
      onClick={startCombine}
      note={note}
      overlay={
        combining &&
        createPortal(
          <CombineOrder open brand={group.name} count={items.length} addToCart={addToCartWait} onSuccess={onSuccess} onClose={onClose} />,
          document.body
        )
      }
    />
  );
}

function KhaadiBar({ group, apiBase }) {
  const [combining, setCombining] = useState(false);
  const [note, setNote] = useState("");
  const items = group.items.slice(0, SAPPHIRE_MAX_ITEMS);
  const { setSizes, sizeFor, missing } = useSizePicks(items);
  const tabRef = useRef(null);
  const planRef = useRef(null);
  const waitRef = useRef(null);
  const failNoteRef = useRef("");

  function startCombine() {
    if (combining || missing > 0) return;
    let origin = "";
    try {
      origin = new URL(items[0].product_url).origin;
    } catch (error) {
      setNote("Link theek nahi hai. Products ek ek karke kholo.");
      return;
    }
    const tab = openHelperWindow("saleradar_khaadi");
    if (!tab) {
      setNote("Browser ne tab roka. Pop-ups allow karo aur dobara dabao.");
      return;
    }
    writeWait(tab, "Adding... band mat karo");
    tabRef.current = tab;
    // user ko dikhne wali alag tab; browser dusri tab roke to purana tareeqa chalega
    waitRef.current = null;
    try {
      const waitTab = window.open("", `saleradar_wait_${Date.now()}`);
      if (waitTab) {
        waitRef.current = waitTab;
        writeWaitPage(waitTab, group.name);
      }
    } catch (error) {
      // ignore
    }
    planRef.current = { origin, found: null, next: 0 };
    failNoteRef.current = "";
    setNote("");
    setCombining(true);
  }

  async function addToCart() {
    const plan = planRef.current;
    let form = null;
    try {
      if (!plan.found) {
        let found = [];
        try {
          const params = new URLSearchParams();
          items.forEach((p) => {
            params.append("u", p.product_url);
            params.append("s", sizeFor(p));
          });
          const res = await fetch(`${apiBase}/api/khaadi-pids?${params.toString()}`);
          if (!res.ok) throw new Error("lookup failed");
          const data = await res.json();
          found = (data.items || []).filter((item) => item && item.pid);
        } catch (error) {
          failNoteRef.current = "Khaadi se size ki details nahi mil saki. Dobara koshish karo.";
          throw error;
        }
        if (found.length === 0) {
          failNoteRef.current = "Sab items sold out hain ya size available nahi, cart nahi ban saka.";
          throw new Error("nothing available");
        }
        plan.found = found;
      }
      form = document.createElement("form");
      form.method = "POST";
      form.action = `${plan.origin}/on/demandware.store/Sites-Khaadi_PK-Site/en_PK/Cart-AddProduct`;
      form.target = "saleradar_khaadi";
      form.style.display = "none";
      const fields = {};
      [["pid", ""], ["quantity", "1"], ["options", "[]"]].forEach(([name, value]) => {
        const input = document.createElement("input");
        input.type = "hidden";
        input.name = name;
        input.value = value;
        form.appendChild(input);
        fields[name] = input;
      });
      document.body.appendChild(form);
      while (plan.next < plan.found.length) {
        const tab = tabRef.current;
        if (!tab || tab.closed) throw new Error("window closed");
        fields.pid.value = plan.found[plan.next].pid;
        form.submit();
        await sleep(SAPPHIRE_GAP_MS);
        plan.next += 1;
      }
      if (!tabRef.current || tabRef.current.closed) throw new Error("window closed");
    } catch (error) {
      if (!failNoteRef.current) {
        failNoteRef.current = "Add karne wali window beech mein band ho gayi. Khaadi cart check kar lo.";
      }
      throw error;
    } finally {
      if (form) form.remove();
    }
  }

  async function addToCartWait() {
    try {
      await addToCart();
    } catch (error) {
      closeHelper(waitRef); // overlay ka error / Try again dikhe
      throw error;
    }
    const w = waitRef.current;
    if (w && !w.closed) {
      try {
        w.location.href = `${planRef.current.origin}/cart`;
        planRef.current.waitDone = true;
        waitRef.current = null;
        closeHelper(tabRef);
      } catch (error) {
        // ignore
      }
    }
  }

  function onSuccess() {
    const { origin, found } = planRef.current;
    if (planRef.current.waitDone) {
      const skippedN = items.length - found.length;
      setCombining(false);
      setNote(
        skippedN > 0
          ? `Cart nayi tab mein khul gaya. ${skippedN} item sold out ya size available nahi tha.`
          : "Cart nayi tab mein khul gaya. Ek baar check kar lo ke sab items hain."
      );
      return;
    }
    const skipped = items.length - found.length;
    if (skipped > 0) {
      const tab = tabRef.current;
      if (tab && !tab.closed) tab.location.href = `${origin}/cart`;
      setCombining(false);
      setNote(`Cart khul gaya. ${skipped} item sold out ya size available nahi tha. Cart check kar lo.`);
      return;
    }
    closeHelper(tabRef);
    window.location.href = `${origin}/cart`;
  }

  function onClose() {
    closeHelper(tabRef);
    closeHelper(waitRef);
    setCombining(false);
    setNote(failNoteRef.current);
  }

  return (
    <BarShell
      group={group}
      items={items}
      sizeFor={sizeFor}
      setSizes={setSizes}
      missing={missing}
      combining={combining}
      onClick={startCombine}
      note={note}
      overlay={
        combining &&
        createPortal(
          <CombineOrder open brand={group.name} count={items.length} addToCart={addToCartWait} onSuccess={onSuccess} onClose={onClose} />,
          document.body
        )
      }
    />
  );
}

export default function WishlistBrands({ products, apiBase, renderCard }) {
  const groups = groupByBrand(products);
  return (
    <div className="wl-brands">
      {groups.map((group) => (
        <section className="wl-section" key={group.name} aria-label={`${group.name} wishlist`}>
          <div className="wl-head">
            <h2>{group.name}</h2>
            <span className="wl-count">
              {group.items.length} {group.items.length === 1 ? "item" : "items"}
            </span>
          </div>
          <div className="product-grid">
            {group.items.map((product, index) => renderCard(product, index))}
          </div>
          {group.items.length > 1 && group.shopify && <CartBar group={group} apiBase={apiBase} />}
          {group.items.length > 1 && !group.shopify && group.sapphire && <SapphireBar group={group} />}
          {group.items.length > 1 && !group.shopify && !group.sapphire && group.khaadi && (
            <KhaadiBar group={group} apiBase={apiBase} />
          )}
          {group.items.length > 1 && !group.shopify && !group.sapphire && !group.khaadi && (
            <p className="wl-unavailable">
              Combine add to cart option is not available, working on it.
            </p>
          )}
        </section>
      ))}
    </div>
  );
}
