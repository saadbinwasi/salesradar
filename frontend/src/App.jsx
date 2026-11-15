import { useEffect, useMemo, useRef, useState } from "react";
import AdminPage from "./AdminPage.jsx";

import MenuTree from "./MenuTree.jsx";
import MobileNav from "./MobileNav.jsx";
import CategoryBar from "./CategoryBar.jsx";
import { MobileCategories, CategoryStrip, CatHeader, MobileFilterBar } from "./MobileCategories.jsx";
import SidebarCategory, { FilterSection, Crumbs } from "./SidebarCategory.jsx";
import NavCategories from "./NavCategories.jsx";
import BrandChips from "./BrandChips.jsx";
import ImageGallery from "./Gallery";
import { cancelPrefetch, schedulePrefetch } from "./galleryApi";
import WishlistBrands from "./WishlistBrands";
import WishlistLoader from "./components/WishlistLoader/WishlistLoader.jsx";
import "./WishlistBrands.css";

const PAGE_SIZE = 24;

const API_BASE = (
  import.meta.env.VITE_API_URL || "http://127.0.0.1:8000"
).replace(/\/$/, "");

/* ------------------------------------------------------------------ */
/*  Helpers                                                            */
/* ------------------------------------------------------------------ */

function getBrandName(brand) {
  if (typeof brand === "string") return brand;
  return (
    brand?.name ||
    brand?.brand_name ||
    brand?.store_name ||
    brand?.brand ||
    brand?.title ||
    "Brand"
  );
}

// Key = brand name in lowercase. Naye logos yahan add karte jao.
const BRAND_LOGOS = {
  furor: "/images/images (2).png",
  outfitters: "/images/images (1).png",
  sapphire: "/images/sapphire-logo.png",
};

function getBrandLogo(brand) {
  const key = String(brand || "").trim().toLowerCase();
  return BRAND_LOGOS[key] || null;
}

// Hero collage ka pin kiya hua teesra card (haath se)
const PINNED_HERO_DEAL = {
  "brand": "Sapphire",
  "title": "3 Piece - Embroidered Lawn Suit",
  "price": 2495,
  "original_price": 4990,
  "gender": "Women",
  "category": "Unstitched",
  "product_url": "https://pk.sapphireonline.pk/collections/sale/products/PESGS26V164B.html",
  "image_url": "https://pk.sapphireonline.pk/dw/image/v2/BKSB_PRD/on/demandware.static/-/Sites-sapphire-master-catalog/default/dw75f3c40c/images/feb26/11thFeb26/PESGS26V164B_3.JPG?sw=700&sh=933"
};

function logoSlug(brand) {
  return String(brand || "")
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
}

function hostFromUrl(url) {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return null;
  }
}

// Brand ki website ka domain: homepage -> pehla sale link
function getBrandDomain(brand) {
  const homepage = getHomepage(brand);
  if (homepage) return hostFromUrl(homepage);

  const links = getSaleLinks(brand);
  return links[0] ? hostFromUrl(links[0].url) : null;
}

// Google ki favicon service se brand ka icon
function faviconUrl(domain) {
  return `https://www.google.com/s2/favicons?domain=${encodeURIComponent(
    domain
  )}&sz=128`;
}

function productKey(product) {
  return String(
    product.product_url || `${product.brand}-${product.id ?? product.title}`
  );
}

function getSaleLinks(brand) {
  const possibleLinks =
    brand?.sale_links ||
    brand?.sales ||
    brand?.links ||
    brand?.sale_urls ||
    [];

  if (!Array.isArray(possibleLinks)) return [];

  return possibleLinks
    .map((item) => {
      if (typeof item === "string") {
        return { url: item, title: item };
      }

      if (item && typeof item === "object") {
        const url = item.url || item.href || item.link;
        return url
          ? { url, title: item.title || item.name || url, gender: item.gender }
          : null;
      }

      return null;
    })
    .filter(Boolean)
    .filter((item) => /^https?:\/\//i.test(item.url));
}

// Outfitters jaise brands ke links Men / Women ki heading ke neeche dikhane ke liye
function groupLinksByGender(links) {
  const groups = ["Men", "Women"]
    .map((gender) => ({
      gender,
      items: links.filter((link) => link.gender === gender),
    }))
    .filter((group) => group.items.length > 0);

  return groups.length ? groups : null;
}

// Link title agar URL hai to usse readable label banata hai
function getLinkLabel(link) {
  const raw = String(link.title || "").trim();

  if (raw && !/^https?:\/\//i.test(raw)) {
    return raw.length > 22 ? `${raw.slice(0, 22)}…` : raw;
  }

  try {
    const url = new URL(link.url);
    const parts = url.pathname.split("/").filter(Boolean);
    const last = parts[parts.length - 1];

    if (last) {
      const label = decodeURIComponent(last)
        .replace(/\.(html?|php)$/i, "")
        .replace(/[-_]+/g, " ")
        .replace(/\b\w/g, (c) => c.toUpperCase());

      return label.length > 22 ? `${label.slice(0, 22)}…` : label;
    }

    return url.hostname.replace(/^www\./, "");
  } catch {
    return "Sale link";
  }
}

function getDiscountText(brand) {
  if (brand?.discount_text) return String(brand.discount_text);

  const value = brand?.max_discount ?? brand?.discount_percentage;
  if (value != null && Number(value) > 0) {
    return `Up to ${Math.round(Number(value))}% off`;
  }

  return null;
}

function getHomepage(brand) {
  const homepage =
    brand?.homepage || brand?.website || brand?.url || brand?.base_url;

  return typeof homepage === "string" && /^https?:\/\//i.test(homepage)
    ? homepage
    : null;
}

// Brand ke sale-links ke text se category detect hoti hai
const SALE_CATEGORIES = [
  {
    id: "clothing",
    label: "Clothing",
    keywords: [
      "ready to wear", "pret", "wear", "kurta", "shirt", "dress",
      "western", "clothing", "kids", "kidswear", "women", "men", "lawn",
      "sale-collection", "collection",
    ],
  },
  {
    id: "unstitched",
    label: "Unstitched",
    keywords: ["unstitched", "fabric", "fabrics", "lawn"],
  },
  {
    id: "accessories",
    label: "Accessories",
    keywords: ["accessor", "bag", "jewel", "scarf", "wallet", "belt", "watch"],
  },
  {
    id: "footwear",
    label: "Footwear",
    keywords: ["shoe", "foot", "sandal", "slipper", "khussa", "heel"],
  },
  {
    id: "fragrances",
    label: "Fragrances",
    keywords: ["fragrance", "perfume", "attar", "mist", "deodorant"],
  },
  {
    id: "beauty",
    label: "Beauty",
    keywords: ["beauty", "makeup", "skincare", "cosmetic", "lipstick"],
  },
];

function brandMatchesCategory(brand, categoryId) {
  if (categoryId === "all") return true;

  const rule = SALE_CATEGORIES.find((item) => item.id === categoryId);
  if (!rule) return true;

  const text = getSaleLinks(brand)
    .map((link) => `${link.title} ${link.url}`)
    .join(" ")
    .toLowerCase();

  return rule.keywords.some((keyword) => text.includes(keyword));
}

function normalizeGender(value) {
  const gender = String(value || "").trim().toLowerCase();

  const aliases = {
    men: "men",
    male: "men",
    man: "men",
    mens: "men",
    "men's": "men",
    "men clothing": "men",
    women: "women",
    female: "women",
    woman: "women",
    womens: "women",
    "women's": "women",
    "women clothing": "women",
    unisex: "unisex",
    kids: "kids",
    kid: "kids",
    children: "kids",
    child: "kids",
    boys: "kids",
    girls: "kids",
    "boys & girls": "kids",
  };

  return aliases[gender] || gender;
}

function normalizeCategory(value) {
  return String(value || "").trim().toLowerCase();
}

function formatPrice(price) {
  return new Intl.NumberFormat("en-PK", {
    style: "currency",
    currency: "PKR",
    maximumFractionDigits: 0,
  }).format(Number(price) || 0);
}

function getDiscount(product) {
  if (product.discount_percentage != null) {
    return Math.round(Number(product.discount_percentage) || 0);
  }

  const original = Number(product.original_price);
  const price = Number(product.price);

  if (original > 0 && original > price) {
    return Math.round(((original - price) / original) * 100);
  }

  return 0;
}

/* ------------------------------------------------------------------ */
/*  Components                                                         */
/* ------------------------------------------------------------------ */

function HeartIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1-1.1a5.5 5.5 0 0 0-7.8 7.8l1 1.1L12 21.2l7.8-7.7 1-1.1a5.5 5.5 0 0 0 0-7.8z" />
    </svg>
  );
}

// Logo order: local logo (BRAND_LOGOS) -> Google favicon -> fallback
function BrandLogo({ name, domain, size = "md", fallback = "initial", localOnly = false }) {
  const sources = useMemo(() => {
    const list = [];
    const local = getBrandLogo(name);
    const textOnly = localOnly && String(name || "").trim().toLowerCase() === "sapphire";
    if (local && !textOnly) list.push(local);
    if (localOnly) list.push(`/images/logos/${logoSlug(name)}.png`);
    if (domain && !localOnly) list.push(faviconUrl(domain));
    return list;
  }, [name, domain, localOnly]);

  const sourceKey = sources.join("|");
  const [index, setIndex] = useState(0);

  useEffect(() => {
    setIndex(0);
  }, [sourceKey]);

  const src = sources[index];

  if (fallback === "text" && !src) {
    return <span className="brand-text">{name}</span>;
  }

  return (
    <div className={`logo-tile ${size}`} title={name}>
      {src ? (
        <img
          src={src}
          alt={`${name} logo`}
          loading="lazy"
          onError={() => setIndex((value) => value + 1)}
        />
      ) : (
        <span>{String(name).charAt(0).toUpperCase()}</span>
      )}
    </div>
  );
}

function ProductCard({ product, domain, saved, onToggleSave }) {
  const [galleryOpen, setGalleryOpen] = useState(false);
  const discount = getDiscount(product);
  const tags = [product.gender, product.category].filter(Boolean);

  return (
    <article className="product-card">
      {galleryOpen && (
        <ImageGallery
          product={product}
          apiBase={API_BASE}
          onClose={() => setGalleryOpen(false)}
        />
      )}
      <div className="product-media">
        <a
          className="product-image"
          href={product.product_url}
          target="_blank"
          rel="noreferrer"
          aria-label={`View ${product.title} on ${product.brand}`}
          onPointerEnter={() => schedulePrefetch(API_BASE, product)}
          onPointerLeave={cancelPrefetch}
          onClick={(event) => {
            if (event.metaKey || event.ctrlKey || event.shiftKey || !(product.id || product.product_url)) return;
            event.preventDefault();
            setGalleryOpen(true);
          }}
        >
          {product.image_url ? (
            <img src={product.image_url} alt={product.title} loading="lazy" />
          ) : (
            <div className="image-placeholder">No image available</div>
          )}

          {discount > 0 && (
            <span className="discount-badge">{discount}% OFF</span>
          )}
        </a>

        <button
          type="button"
          className={`heart-btn ${saved ? "saved" : ""}`}
          onClick={onToggleSave}
          aria-pressed={saved}
          aria-label={saved ? "Remove from wishlist" : "Add to wishlist"}
        >
          <HeartIcon />
        </button>
      </div>

      <div className="product-info">
        <div className="product-brand">
          <span className="brand-text">{String(product.brand || "Brand")}</span>
        </div>

        <h3>{product.title}</h3>

        <p className="product-tags">
          <span className="tag-pill">
            {tags.length === 0
              ? "Clothing"
              : tags.map((tag, i) => (
                  <span key={`${tag}-${i}`} className="tag-part">
                    {i > 0 && <i className="dot" aria-hidden="true" />}
                    {tag}
                  </span>
                ))}
          </span>
        </p>

        <div className="price-row">
          {Number(product.original_price) > Number(product.price) && (
            <del>{formatPrice(product.original_price)}</del>
          )}
          <strong>{formatPrice(product.price)}</strong>
        </div>

        {Array.isArray(product.sizes) && product.sizes.length > 0 && (
          <ul className="size-row" aria-label="Sizes">
            {product.sizes.map((item) => (
              <li
                key={item.size}
                className={`size-box ${item.available ? "" : "sold-out"}`}
                title={item.available ? `${item.size} available` : `${item.size} sold out`}
              >
                {item.size}
              </li>
            ))}
          </ul>
        )}

        <a
          className="product-link"
          href={product.product_url}
          target="_blank"
          rel="noreferrer"
        >
          Shop deal <span aria-hidden="true">↗</span>
        </a>
      </div>
    </article>
  );
}

// Brand card chips: sirf bilkul same URL dedupe hota hai. Same label wale alag links
// (jaise Women / Men Accessories) dono rehte hain, bas label mein Women / Men likh diya jata hai.
function tidyLabel(text) {
  const t = String(text || "").trim();
  if (t && t === t.toUpperCase()) {
    return t.toLowerCase().replace(/\b\w/g, (c) => c.toUpperCase());
  }
  return t;
}

function linkGenderTag(link) {
  const g = String(link.gender || "").toLowerCase();
  if (g === "women") return "Women";
  if (g === "men") return "Men";
  const text = `${link.title || ""} ${link.url || ""}`.toLowerCase();
  const isWomen = /(?<![a-z])(wom[ae]ns?|ladies|girls?)(?![a-z])/.test(text);
  const isMen = /(?<![a-z])(mens?|boys?)(?![a-z])/.test(text);
  if (isWomen && !isMen) return "Women";
  if (isMen && !isWomen) return "Men";
  return "";
}

function buildChipLinks(links) {
  const seen = new Set();
  const unique = links.filter((link) => {
    const key = String(link.url).trim().toLowerCase();
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
  const base = unique.map((link) => tidyLabel(getLinkLabel(link)));
  const counts = {};
  base.forEach((label) => {
    const key = label.toLowerCase();
    counts[key] = (counts[key] || 0) + 1;
  });
  const used = {};
  return unique.map((link, i) => {
    let label = base[i];
    if (counts[label.toLowerCase()] > 1) {
      const tag = linkGenderTag(link);
      if (tag) label = `${label} · ${tag}`;
      const k = label.toLowerCase();
      used[k] = (used[k] || 0) + 1;
      if (used[k] > 1) label = `${label} ${used[k]}`;
    }
    return { ...link, label };
  });
}

// "Recently active": backend live_since bhejta hai (22 Oct 2026 ke baad wale brands ke liye).
// Kitne ghante tak tag + top position rahe, sirf yahan se badlo.
const RECENT_ACTIVE_HOURS = 48;

function recentSinceMs(brand) {
  const t = Date.parse(brand?.live_since || "");
  return Number.isFinite(t) ? t : null;
}

function isRecentlyActive(brand) {
  const t = recentSinceMs(brand);
  if (t === null) return false;
  const age = Date.now() - t;
  return age >= 0 && age < RECENT_ACTIVE_HOURS * 3600 * 1000;
}

function startedAgo(brand) {
  const t = recentSinceMs(brand);
  if (t === null) return "";
  const hours = Math.floor((Date.now() - t) / 3600000);
  if (hours < 1) return "Started just now";
  return `Started ${hours}h ago`;
}

// Recently active brands sab se upar (naya pehle), baaki ka order wahi jo pehle tha.
function sortRecentFirst(list) {
  return [...list].sort((a, b) => {
    const ra = isRecentlyActive(a);
    const rb = isRecentlyActive(b);
    if (ra && rb) return recentSinceMs(b) - recentSinceMs(a);
    if (ra) return -1;
    if (rb) return 1;
    return 0;
  });
}

function BrandCard({
  brand,
  index = 0,
  productCount = 0,
  catalogLoading = false,
  maxDiscount = null,
  onViewProducts,
  domain,
}) {
  const name = getBrandName(brand);
  const discountText =
    getDiscountText(brand) ||
    (maxDiscount > 0 ? `Up to ${maxDiscount}% off` : null);
  const recent = isRecentlyActive(brand);
  const hasProducts = productCount > 0;
  const unverified = !catalogLoading && !hasProducts;
  const countText = productCount.toLocaleString("en-US");
  const goBrowse = () => {
    if (hasProducts) onViewProducts?.(name);
  };

  return (
    <article
      className={`brand-card${recent ? " is-recent" : ""}`}
      style={{
        animationDelay: `${Math.min(index, 8) * 45}ms`,
        cursor: hasProducts ? "pointer" : "default",
      }}
      onClick={goBrowse}
    >
      {recent && (
        <span className="recent-ribbon" aria-hidden="true">✦ NEW SALE</span>
      )}
      <div className="brand-card-top">
        <BrandLogo name={name} domain={domain || getBrandDomain(brand)} />

        <div className="brand-meta">
          <div className="brand-title-row">
            <h3>{name}</h3>
            {discountText && <span className="discount-pill">{discountText}</span>}
          </div>

          <p
            className="brand-status"
            title={
              unverified
                ? "Sale jaise links mile, lekin catalog mein is brand ka koi verified discounted product nahi."
                : undefined
            }
          >
            <span
              className={unverified ? "unverified-dot" : "live-dot"}
              aria-hidden="true"
            />
            <span className={unverified ? "unverified-text" : "live-text"}>
              {unverified ? "Unverified sale" : "Live sale"}
            </span>
          </p>

          {recent && (
            <div className="recent-row">
              <span className="recent-tag">✦ Recently active</span>
              <span className="recent-ago">{startedAgo(brand)}</span>
            </div>
          )}
        </div>
      </div>

      <p
        className="brand-count"
        style={{ margin: "6px 0 14px", fontSize: "0.95rem", opacity: 0.85 }}
      >
        {catalogLoading ? (
          "Loading…"
        ) : hasProducts ? (
          <>
            <strong style={{ fontSize: "1.5rem" }}>{countText}</strong> sale products
          </>
        ) : (
          "No sale products yet"
        )}
      </p>

      <div className="card-actions">
        {hasProducts && (
          <button type="button" className="view-btn">
            Browse sale products <span aria-hidden="true">→</span>
          </button>
        )}
      </div>
    </article>
  );
}

function RecentlyAdded({ brands, onPick }) {
  const recent = []; // fake strip band
  if (recent.length === 0) return null;

  return (
    <section className="recent-strip" aria-label="Recently added sales">
      <div className="recent-title">
        <span className="recent-icon" aria-hidden="true">✦</span>
        <div>
          <strong>Recently added sales</strong>
          <p>New sales just added from top brands</p>
        </div>
      </div>

      <div className="recent-list">
        {recent.map((brand, index) => {
          const name = getBrandName(brand);

          return (
            <button
              key={`${name}-${index}`}
              type="button"
              className="recent-item"
              onClick={() => onPick(name)}
            >
              <span className="recent-name">{name}</span>
              <span className="new-badge">New</span>
            </button>
          );
        })}
      </div>

      <button
        type="button"
        className="explore-btn"
        onClick={() => onPick("")}
      >
        Explore more <span aria-hidden="true">→</span>
      </button>
    </section>
  );
}

/* ------------------------------------------------------------------ */
/*  App                                                                */
/* ------------------------------------------------------------------ */

import SplashLoader from "./components/SplashLoader/SplashLoader";

const CLOTHING_SIZES = ["XS", "S", "M", "L", "XL", "XXL", "Other"];
const SHOE_SIZES_KIDS = Array.from({ length: 12 }, (_, i) => `EU ${24 + i}`);
const SHOE_SIZES_ADULT = Array.from({ length: 12 }, (_, i) => `EU ${35 + i}`);
const SHOE_SIZES_ALL = Array.from({ length: 23 }, (_, i) => `EU ${24 + i}`);

function isShoeCategory(category) {
  return /shoe|footwear|sandal|slide|boot|sneaker|pump|heel|wedge|stiletto|slingback|lace/i.test(String(category || ""));
}

function sizeChipsFor(gender, category) {
  if (!isShoeCategory(category)) return CLOTHING_SIZES;
  const g = String(gender || "").toLowerCase();
  if (g === "kids") return SHOE_SIZES_KIDS;
  if (g === "men" || g === "women") return SHOE_SIZES_ADULT;
  return SHOE_SIZES_ALL;
}

export default function App() {
  const [page, setPage] = useState("home");
  const [isAdminRoute, setIsAdminRoute] = useState(
    () => window.location.hash.startsWith("#/admin")
  );

  useEffect(() => {
    const onHashChange = () =>
      setIsAdminRoute(window.location.hash.startsWith("#/admin"));
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);
  const [summary, setSummary] = useState({
    total_products: 0,
    categories: [],
    brands: [],
    featured: [],
  });
  const products = summary.featured;
  const [brands, setBrands] = useState([]);
  const [heroSearch, setHeroSearch] = useState("");
  const [heroDeals, setHeroDeals] = useState([]);

  const [maxDiscount, setMaxDiscount] = useState(0);

  // hero collage: women + men + women (sab se bade discount, alag brands ko tarjeeh)
  useEffect(() => {
    let cancelled = false;

    const load = (extra) =>
      fetch(`${API_BASE}/api/sale-products?limit=36&offset=0&sort=discount-desc${extra}`)
        .then((res) => (res.ok ? res.json() : { products: [] }))
        .then((data) =>
          (Array.isArray(data.products) ? data.products : []).filter(
            (item) => item.image_url
          )
        )
        .catch(() => []);

    async function loadHeroDeals() {
      const [womenAll, menAll, topAll] = await Promise.all([
        load("&gender=Women"),
        load("&gender=Men"),
        load(""),
      ]);

      const women = womenAll.filter((item) => normalizeGender(item.gender) === "women");
      const men = menAll.filter((item) => normalizeGender(item.gender) === "men");

      const firstWoman = women[0];
      const secondWoman =
        women.find(
          (item) =>
            item !== firstWoman &&
            String(item.brand).toLowerCase() !== String(firstWoman?.brand).toLowerCase()
        ) || women.find((item) => item !== firstWoman);

      if (cancelled) return;
      setHeroDeals([firstWoman, men[0], PINNED_HERO_DEAL].filter(Boolean));
      setMaxDiscount(topAll[0] ? getDiscount(topAll[0]) : 0);
    }

    loadHeroDeals();

    return () => {
      cancelled = true;
    };
  }, []);

  const [topMen, setTopMen] = useState([]);
  const [topWomen, setTopWomen] = useState([]);
  const [loadingTop, setLoadingTop] = useState(true);

  // Home: Top sale products for Men / Women (har ek ke 4, sab se bade discount wale)
  useEffect(() => {
    let cancelled = false;

    // Top picks: sirf kapre (accessories nahi). Women: 2 x 2-piece + 2 x 3-piece.
    // Men: shirt, t-shirt, shalwar kameez x2. Kam mile to baqi jagah kapron se bhar jati hai.
    const itemText = (item) =>
      Object.keys(item)
        .filter((k) => k !== "image_url" && k !== "images")
        .map((k) => (typeof item[k] === "string" ? item[k] : ""))
        .join(" ")
        .toLowerCase();
    const NOT_CLOTHES =
      /\b(accessor\w*|scrunch\w*|hair|clip|headband|bags?|jewel\w*|earrings?|bracelet|necklace|watch|socks?|wallet|belt|perfume|fragrance|cap|hat|mask|pouch|keychain|sunglasses?|bottle|towel)\b/;
    const TSHIRT = /t[\s-]?shirt|\btees?\b/;
    const SLOT = {
      "2pc": (t) => /\b(2|two)[\s-]*(piece|pcs?)\b|\b2pc\b/.test(t),
      "3pc": (t) => /\b(3|three)[\s-]*(piece|pcs?)\b|\b3pc\b/.test(t),
      tshirt: (t) => TSHIRT.test(t),
      shirt: (t) => /shirt/.test(t) && !TSHIRT.test(t),
      sk: (t) => /shalwa+r|kameez|kurta/.test(t),
    };
    const brandKey = (i) => String(i.brand || "").toLowerCase();
    const itemKey = (i) => i.product_url || i.title;
    // Har slot ki candidate list se aise chuno ke 4 alag brand ke product aayen
    const pickDistinct = (slotLists, spare) => {
      const out = [];
      const used = new Set();
      const brands = new Set();
      const take = (item) => {
        used.add(itemKey(item));
        brands.add(brandKey(item));
        out.push(item);
      };
      slotLists.forEach((cands) => {
        const hit =
          cands.find((i) => !used.has(itemKey(i)) && !brands.has(brandKey(i))) ||
          cands.find((i) => !used.has(itemKey(i)));
        if (hit) take(hit);
      });
      const rest = spare || [];
      while (out.length < 4) {
        const hit =
          rest.find((i) => !used.has(itemKey(i)) && !brands.has(brandKey(i))) ||
          rest.find((i) => !used.has(itemKey(i)));
        if (!hit) break;
        take(hit);
      }
      return out.slice(0, 4);
    };
    const clothesOf = (list, want) =>
      list.filter(
        (item) =>
          item.image_url &&
          normalizeGender(item.gender) === want &&
          !NOT_CLOTHES.test(itemText(item))
      );
    const pickTop = (list, want) => {
      const clothes = clothesOf(list, want);
      const plan = ["shirt", "tshirt", "sk", "sk"];
      return pickDistinct(
        plan.map((slot) => clothes.filter((item) => SLOT[slot](itemText(item)))),
        clothes
      );
    };

    const load = (genderName, want) => {
      const base = (n, extra) =>
        `${API_BASE}/api/sale-products?limit=${n}&offset=0&sort=discount-desc&gender=${genderName}${extra || ""}`;
      const getList = (u) =>
        fetch(u)
          .then((res) => (res.ok ? res.json() : { products: [] }))
          .then((data) => (Array.isArray(data.products) ? data.products : []))
          .catch(() => []);
      const getAll = () =>
        fetch(base(300))
          .then((res) => (res.ok ? res : fetch(base(100))))
          .then((res) => (res.ok ? res.json() : { products: [] }))
          .then((data) => (Array.isArray(data.products) ? data.products : []))
          .catch(() => []);

      const isWomen = String(want).toLowerCase().startsWith("w");
      if (!isWomen) return getAll().then((list) => pickTop(list, want));

      // Women: Ready To Wear se 2 x "2 Piece Suits" + 2 x "3 Piece Suits", 4 alag brand
      const piece = (type) =>
        getList(base(60, `&rtw_type=${encodeURIComponent(type)}`)).then((list) =>
          clothesOf(list, want)
        );
      return Promise.all([piece("2 Piece Suits"), piece("3 Piece Suits"), getAll()])
        .then(([two, three, all]) => pickDistinct([two, two, three, three], clothesOf(all, want)))
        .catch(() => []);
    };

    async function loadTop() {
      const [men, women] = await Promise.all([
        load("Men", "men"),
        load("Women", "women"),
      ]);
      if (cancelled) return;
      setTopMen(men);
      setTopWomen(women);
      setLoadingTop(false);
    }

    loadTop();

    return () => {
      cancelled = true;
    };
  }, []);

  // product filters
  const [search, setSearch] = useState("");
  const [gender, setGender] = useState("All");
  const [category, setCategory] = useState("All");
  const _shoeMode = isShoeCategory(category);
  useEffect(() => {
    setSelectedSizes("All");
  }, [_shoeMode]);
  const [rtwType, setRtwType] = useState("All");
  const rtwActive = ["ready to wear", "bags", "modest wear"].includes(String(category).toLowerCase());
  const rtwTypeParam = rtwActive ? rtwType : "All";
  const [selectedBrand, setSelectedBrand] = useState("All");
  const [selectedSizes, setSelectedSizes] = useState("All");
  const [gridOpen, setGridOpen] = useState(false);
  const [navSearch, setNavSearch] = useState("");
  useEffect(() => {
    setNavSearch(search);
  }, [search]);
  const [minPrice, setMinPrice] = useState("");
  const [maxPrice, setMaxPrice] = useState("");
  const [sort, setSort] = useState("discount-desc");
  const wishlistOnly = page === "wishlist";
  const setWishlistOnly = () => {};
  const [menuTree, setMenuTree] = useState(null);

  useEffect(() => {
    let cancelled = false;
    fetch(`${API_BASE}/api/menu-tree`)
      .then((response) => (response.ok ? response.json() : null))
      .then((data) => {
        if (cancelled) return;
        setMenuTree(data && Array.isArray(data.genders) ? data : false);
      })
      .catch(() => {
        if (!cancelled) setMenuTree(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);
  const [wishlist, setWishlist] = useState(() => {
    try {
      const saved = JSON.parse(localStorage.getItem("saleradar-wishlist"));
      return Array.isArray(saved) ? saved : [];
    } catch {
      return [];
    }
  });

  // brand page filters
  const [brandSearch, setBrandSearch] = useState("");
  const [brandCategory, setBrandCategory] = useState("all");
  const [brandSort, setBrandSort] = useState("products-desc");

  const [loadingProducts, setLoadingProducts] = useState(true);
  const [loadingBrands, setLoadingBrands] = useState(true);

  // Salesman scooter loader: pehli baar home ka data aur fonts aane tak dikhta hai,
  // phir ek hi baar swipe-up. Baad ki loadings par dobara nahi aata.
  const [fontsReady, setFontsReady] = useState(false);
  const [bootDone, setBootDone] = useState(false);
  const homeLoading = loadingTop || loadingProducts || loadingBrands;

  useEffect(() => {
    let alive = true;
    const done = () => {
      if (alive) setFontsReady(true);
    };
    const fonts = typeof document !== "undefined" ? document.fonts : null;
    if (fonts && fonts.load) {
      Promise.race([
        Promise.all([fonts.load('800 40px "Bricolage Grotesque"'), fonts.load('600 16px "Outfit"')]),
        new Promise((resolve) => setTimeout(resolve, 2500)),
      ]).then(done, done);
    } else {
      done();
    }
    return () => {
      alive = false;
    };
  }, []);

  useEffect(() => {
    if (!homeLoading && fontsReady) setBootDone(true);
  }, [homeLoading, fontsReady]);

  useEffect(() => {
    // backend atak jaye to bhi 10 second baad loader hat jaye
    const t = setTimeout(() => setBootDone(true), 10000);
    return () => clearTimeout(t);
  }, []);
  const [productError, setProductError] = useState("");
  const [brandError, setBrandError] = useState("");

  useEffect(() => {
    let cancelled = false;

    async function loadProducts() {
      setLoadingProducts(true);
      setProductError("");

      try {
        const response = await fetch(`${API_BASE}/api/catalog-summary`);

        if (!response.ok) {
          throw new Error(`Catalog summary API returned ${response.status}`);
        }

        const data = await response.json();

        if (!cancelled) {
          setSummary({
            total_products: Number(data.total_products) || 0,
            categories: Array.isArray(data.categories) ? data.categories : [],
            brands: Array.isArray(data.brands) ? data.brands : [],
            featured: Array.isArray(data.featured) ? data.featured : [],
          });
        }
      } catch (error) {
        console.error("Products loading failed:", error);

        if (!cancelled) {
          setProductError(
            "Products load nahi ho sake. Check karo ke FastAPI backend chal raha hai."
          );
        }
      } finally {
        if (!cancelled) setLoadingProducts(false);
      }
    }

    async function loadBrands() {
      setLoadingBrands(true);
      setBrandError("");

      try {
        const response = await fetch(`${API_BASE}/api/live-sale-brands`);

        if (!response.ok) {
          throw new Error(`Live brands API returned ${response.status}`);
        }

        const data = await response.json();
        const items = Array.isArray(data)
          ? data
          : Array.isArray(data.brands)
            ? data.brands
            : [];

        if (!cancelled) setBrands(sortRecentFirst(items));
      } catch (error) {
        console.error("Brands loading failed:", error);

        if (!cancelled) {
          setBrandError(
            "Brands load nahi ho sake. Backend aur API endpoint check karo."
          );
        }
      } finally {
        if (!cancelled) setLoadingBrands(false);
      }
    }

    loadProducts();
    loadBrands();

    return () => {
      cancelled = true;
    };
  }, []);

  const categories = useMemo(
    () => ["All", ...summary.categories],
    [summary.categories]
  );

  const productBrands = useMemo(
    () => ["All", ...summary.brands.map((item) => String(item.brand))],
    [summary.brands]
  );

  // brand name -> kitne products catalog mein hain
  const productCountByBrand = useMemo(() => {
    const map = {};
    summary.brands.forEach((item) => {
      const key = String(item.brand || "").toLowerCase();
      if (key) map[key] = (map[key] || 0) + (Number(item.count) || 0);
    });
    return map;
  }, [summary.brands]);

  const maxDiscountByBrand = useMemo(() => {
    const map = {};
    summary.brands.forEach((item) => {
      const key = String(item.brand || "").toLowerCase();
      const value = Number(item.max_discount) || 0;
      if (key && value > (map[key] || 0)) map[key] = value;
    });
    return map;
  }, [summary.brands]);

  useEffect(() => {
    try {
      localStorage.setItem("saleradar-wishlist", JSON.stringify(wishlist));
    } catch {
      /* storage blocked, ignore */
    }
  }, [wishlist]);

  function toggleWishlist(key) {
    setWishlist((current) =>
      current.includes(key)
        ? current.filter((item) => item !== key)
        : [...current, key]
    );
  }

  // brand name -> website domain (logo ke liye)
  const brandDomains = useMemo(() => {
    const map = {};

    brands.forEach((brand) => {
      const domain = getBrandDomain(brand);
      if (domain) map[getBrandName(brand).toLowerCase()] = domain;
    });

    summary.brands.forEach((product) => {
      const key = String(product.brand || "").toLowerCase();
      if (!key || map[key]) return;
      const domain = hostFromUrl(product.sample_url);
      if (domain) map[key] = domain;
    });

    return map;
  }, [brands, summary.brands]);

  // ---- Server-side listing: backend se 24-24 products ----
  const [query, setQuery] = useState({ search: "", min: "", max: "" });
  const [listItems, setListItems] = useState([]);
  // splash 12 ghante mein sirf ek baar (wapas aane wale ko seedha site)
  const [skipSplash] = useState(() => {
    try {
      const last = Number(localStorage.getItem("salesman-splash-at"));
      return Boolean(last) && Date.now() - last < 12 * 60 * 60 * 1000;
    } catch (error) {
      return false;
    }
  });
  function markSplashSeen() {
    try {
      localStorage.setItem("salesman-splash-at", String(Date.now()));
    } catch (error) {
      // ignore
    }
  }
  const [wishItems, setWishItems] = useState([]);
  const [wishLoading, setWishLoading] = useState(false);
  const [wishError, setWishError] = useState("");
  const savedScrollRef = useRef(0);
  const backPageRef = useRef("deals");
  const [wishSort, setWishSort] = useState("discount-desc");
  const [listTotal, setListTotal] = useState(0);
  const [navOpen, setNavOpen] = useState(false);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [listLoading, setListLoading] = useState(true);
  const [listLoadingMore, setListLoadingMore] = useState(false);
  const [listError, setListError] = useState("");
  const sentinelRef = useRef(null);
  const requestIdRef = useRef(0);
  const loadingMoreRef = useRef(false);

  // search/price typing ke liye debounce (har key par request nahi)
  useEffect(() => {
    const timer = setTimeout(
      () => setQuery({ search, min: minPrice, max: maxPrice }),
      350
    );
    return () => clearTimeout(timer);
  }, [search, minPrice, maxPrice]);

  const priceRangeInvalid =
    query.min !== "" && query.max !== "" && Number(query.min) > Number(query.max);

  function buildListParams(limit, offset, ignoreFilters = false, sortOverride = "") {
    const params = new URLSearchParams({
      limit: String(limit),
      offset: String(offset),
      sort,
    });
    if (ignoreFilters) {
      if (sortOverride) params.set("sort", sortOverride);
      return params;
    }
    if (query.search.trim()) params.set("search", query.search.trim());
    if (gender !== "All") params.set("gender", gender);
    if (category !== "All") params.set("category", category);
    if (rtwTypeParam !== "All") params.set("rtw_type", rtwTypeParam);
    if (selectedBrand !== "All") params.set("brand", selectedBrand);
    if (selectedSizes !== "All") params.set("size", selectedSizes);
    if (query.min !== "") params.set("min_price", query.min);
    if (query.max !== "") params.set("max_price", query.max);
    return params;
  }

  // filters badalne par list dobara shuru
  useEffect(() => {
    const requestId = ++requestIdRef.current;
    loadingMoreRef.current = false;
    setListLoadingMore(false);

    if (priceRangeInvalid) {
      setListItems([]);
      setListTotal(0);
      setListLoading(false);
      return;
    }

    async function loadFirst() {
      setListLoading(true);
      setListError("");

      try {
        if (false) {
          // wishlist local hai, isliye matching sab products laa kar filter karte hain
          let all = [];
          let offset = 0;
          let total = Infinity;
          const wanted = new Set(wishlist);
          let hits = 0;
          while (wanted.size > 0 && offset < total) {
            const res = await fetch(
              `${API_BASE}/api/sale-products?${buildListParams(500, offset, true, wishSort)}`
            );
            if (!res.ok) throw new Error(`Products API returned ${res.status}`);
            const data = await res.json();
            const items = Array.isArray(data.products) ? data.products : [];
            total = Number(data.total_products ?? items.length);
            all = [...all, ...items];
            if (requestId !== requestIdRef.current) return;
            for (const item of items) if (wanted.has(productKey(item))) hits += 1;
            if (wanted.size > 0 && hits >= wanted.size) break;
            if (items.length === 0) break;
            offset += items.length;
          }
          if (requestId !== requestIdRef.current) return;
          setListItems(all);
          setListTotal(all.length);
        } else {
          const res = await fetch(
            `${API_BASE}/api/sale-products?${buildListParams(PAGE_SIZE, 0)}`
          );
          if (!res.ok) throw new Error(`Products API returned ${res.status}`);
          const data = await res.json();
          if (requestId !== requestIdRef.current) return;
          const items = Array.isArray(data.products) ? data.products : [];
          setListItems(items);
          setListTotal(Number(data.total_products ?? items.length));
        }
      } catch (error) {
        console.error("Products listing failed:", error);
        if (requestId === requestIdRef.current) {
          setListError(
            "Products load nahi ho sake. Check karo ke FastAPI backend chal raha hai."
          );
        }
      } finally {
        if (requestId === requestIdRef.current) setListLoading(false);
      }
    }

    loadFirst();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sort, gender, category, rtwTypeParam, selectedBrand, selectedSizes, query]);

  // wishlist: apna alag data laata hai, asli list aur scroll ko nahi chhedta
  useEffect(() => {
    if (!wishlistOnly) return undefined;
    let cancelled = false;
    async function loadWish() {
      setWishLoading(true);
      setWishError("");
      try {
        const wanted = new Set(wishlist);
        let all = [];
        let offset = 0;
        let total = Infinity;
        let hits = 0;
        while (wanted.size > 0 && offset < total) {
          const res = await fetch(
            `${API_BASE}/api/sale-products?${buildListParams(500, offset, true, wishSort)}`
          );
          if (!res.ok) throw new Error(`Products API returned ${res.status}`);
          const data = await res.json();
          if (cancelled) return;
          const items = Array.isArray(data.products) ? data.products : [];
          total = Number(data.total_products ?? items.length);
          const mine = items.filter((item) => wanted.has(productKey(item)));
          all = all.concat(mine);
          hits += mine.length;
          if (hits >= wanted.size || items.length === 0) break;
          offset += items.length;
        }
        if (!cancelled) setWishItems(all);
      } catch (error) {
        console.error("Wishlist load failed:", error);
        if (!cancelled) setWishError("Wishlist load nahi ho saki. Dobara koshish karo.");
      } finally {
        if (!cancelled) setWishLoading(false);
      }
    }
    loadWish();
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [wishlistOnly, wishSort]);

  // wishlist se wapis aane par scroll wahin
  useEffect(() => {
    if (wishlistOnly) return;
    const y = savedScrollRef.current;
    savedScrollRef.current = 0;
    if (y > 0 && page === backPageRef.current) {
      window.requestAnimationFrame(() => window.scrollTo({ top: y }));
    }
  }, [wishlistOnly]);

  const displayedProducts = useMemo(
    () =>
      wishlistOnly
        ? wishItems.filter((product) => wishlist.includes(productKey(product)))
        : listItems,
    [listItems, wishItems, wishlistOnly, wishlist]
  );

  const displayedTotal = wishlistOnly ? displayedProducts.length : listTotal;
  const hasMore = !wishlistOnly && listItems.length < listTotal;

  async function loadMore() {
    if (loadingMoreRef.current || !hasMore) return;
    loadingMoreRef.current = true;
    setListLoadingMore(true);
    const requestId = requestIdRef.current;

    try {
      const res = await fetch(
        `${API_BASE}/api/sale-products?${buildListParams(PAGE_SIZE, listItems.length)}`
      );
      if (!res.ok) throw new Error(`Products API returned ${res.status}`);
      const data = await res.json();
      if (requestId !== requestIdRef.current) return;
      const items = Array.isArray(data.products) ? data.products : [];
      setListItems((current) => [...current, ...items]);
      setListTotal(Number(data.total_products ?? listTotal));
    } catch (error) {
      console.error("Load more failed:", error);
    } finally {
      if (requestId === requestIdRef.current) {
        loadingMoreRef.current = false;
        setListLoadingMore(false);
      }
    }
  }

  // sentinel dikhte hi agle 24 laao
  useEffect(() => {
    const node = sentinelRef.current;
    if (!node || !hasMore || typeof IntersectionObserver === "undefined") return;

    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) loadMore();
      },
      { rootMargin: "600px 0px" }
    );

    observer.observe(node);
    return () => observer.disconnect();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [hasMore, listItems.length]);

  // Category tabs ke saath counts
  const categoryCounts = useMemo(() => {
    const counts = { all: brands.length };
    SALE_CATEGORIES.forEach((cat) => {
      counts[cat.id] = brands.filter((brand) =>
        brandMatchesCategory(brand, cat.id)
      ).length;
    });
    return counts;
  }, [brands]);

  const filteredBrands = useMemo(() => {
    const term = brandSearch.trim().toLowerCase();

    const result = brands.filter((brand) => {
      const matchesTerm =
        !term || getBrandName(brand).toLowerCase().includes(term);
      return matchesTerm && brandMatchesCategory(brand, brandCategory);
    });

    return sortRecentFirst([...result].sort((a, b) => {
      if (brandSort === "name-asc") {
        return getBrandName(a).localeCompare(getBrandName(b));
      }
      const key = (brand) => getBrandName(brand).toLowerCase();
      if (brandSort === "discount-desc") {
        return (maxDiscountByBrand[key(b)] || 0) - (maxDiscountByBrand[key(a)] || 0);
      }
      return (productCountByBrand[key(b)] || 0) - (productCountByBrand[key(a)] || 0);
    }));
  }, [brands, brandSearch, brandCategory, brandSort, productCountByBrand, maxDiscountByBrand]);

  const brandFiltersActive =
    brandSearch.trim() !== "" ||
    brandCategory !== "all" ||
    brandSort !== "products-desc";

  function goToProducts(brandName = "All") {
    setSelectedBrand(brandName);
    setPage("deals");
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function openWishlist() {
    setNavOpen(false);
    if (page === "wishlist") {
      setPage(backPageRef.current || "deals");
      return;
    }
    backPageRef.current = page;
    savedScrollRef.current = window.scrollY;
    setWishLoading(true);
    setPage("wishlist");
    window.scrollTo({ top: 0 });
  }

  function mobileActiveChips() {
    const chips = [];
    const brands = selectedBrand === "All" ? [] : String(selectedBrand).split(",").filter(Boolean);
    const sizes = selectedSizes === "All" ? [] : String(selectedSizes).split(",").filter(Boolean);
    brands.forEach((name) =>
      chips.push({ key: `b:${name}`, label: name, remove: () => {
        const next = brands.filter((b) => b !== name);
        setSelectedBrand(next.length ? next.join(",") : "All");
      } }),
    );
    sizes.forEach((name) =>
      chips.push({ key: `s:${name}`, label: name, remove: () => {
        const next = sizes.filter((x) => x !== name);
        setSelectedSizes(next.length ? next.join(",") : "All");
      } }),
    );
    if (minPrice !== "" || maxPrice !== "") {
      chips.push({
        key: "price",
        label: `Rs ${minPrice || 0} – ${maxPrice || "∞"}`,
        remove: () => { setMinPrice(""); setMaxPrice(""); },
      });
    }
    return chips;
  }

  function resetFilters() {
    setSearch("");
    setGender("All");
    setCategory("All");
    setSelectedBrand("All");
    setSelectedSizes("All");
    setMinPrice("");
    setMaxPrice("");
    setSort("discount-desc");
    setWishlistOnly(false);
  }

  function clearBrandFilters() {
    setBrandSearch("");
    setBrandCategory("all");
    setBrandSort("products-desc");
  }

  function pickRecentBrand(name) {
    setBrandCategory("all");
    setBrandSearch(name);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  if (isAdminRoute) {
    return <AdminPage apiBase={API_BASE} />;
  }

  return (
    <div className={`app-shell${page === "home" ? "" : " sticky-foot"}`}>
      <style>{`
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@600;700;800&display=swap');

        :root {
          --ink: #101828;
          --ink-2: #344054;
          --muted: #667085;
          --line: #e4e7ec;
          --line-2: #eef0f4;
          --paper: #f6f7fb;
          --card: #ffffff;
          --accent: #d01a26;
          --accent-dark: #a3141e;
          --accent-soft: #eef0fc;
          --live: #d92d20;
          --live-soft: #fef3f2;
          --ok: #067647;
          --shadow-sm: 0 1px 2px rgba(16,24,40,.06);
          --shadow-md: 0 10px 24px -8px rgba(16,24,40,.14);
          font-family: 'Inter', system-ui, sans-serif;
          color: var(--ink);
          background: var(--paper);
          font-synthesis: none;
        }
        *{box-sizing:border-box}
        body{margin:0;background:var(--paper)}
        button,input,select{font:inherit}
        button,a{-webkit-tap-highlight-color:transparent}
        a{color:inherit;text-decoration:none}
        button:focus-visible,a:focus-visible,input:focus-visible,select:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
        h1,h2,h3,p{margin-top:0}
        .app-shell{min-height:100vh}
        .container{width:min(1160px,90%);margin:auto}

        /* brand marquee (announcement bar ke upar) */
        .brand-marquee{overflow:hidden;background:#111;color:#fff;font-size:13px;font-weight:600;white-space:nowrap}
        .marquee-track{display:flex;width:max-content;animation:marquee linear infinite}
        .brand-marquee:hover .marquee-track{animation-play-state:paused}
        .marquee-group{display:flex;align-items:center;gap:28px;padding:5px 28px 5px 0}
        .marquee-label{opacity:.8;text-transform:uppercase;letter-spacing:1px;font-size:11px}
        .marquee-item{display:inline-flex;align-items:center;gap:8px;border:0;background:transparent;color:#fff;font:inherit;cursor:pointer;padding:0}
        .marquee-item::before{content:"";width:6px;height:6px;border-radius:50%;background:#fff}
        .marquee-item:hover{text-decoration:underline}
        @keyframes marquee{to{transform:translateX(-50%)}}

        /* top strip + navbar */
        .top-strip{padding:9px 16px;text-align:center;background:var(--ink);color:#d0d5dd;font-size:12px}
        .navbar{display:flex;align-items:center;justify-content:space-between;gap:24px;padding:16px max(5%,calc((100% - 1160px)/2));background:rgba(255,255,255,.92);backdrop-filter:blur(8px);border-bottom:1px solid var(--line);position:sticky;top:0;z-index:20}
        .logo{font:800 23px 'Plus Jakarta Sans',sans-serif;letter-spacing:-.8px;color:var(--ink);white-space:nowrap}
        .logo span{color:var(--accent)}
        .nav-links{display:flex;align-items:center;gap:4px}
        .nav-btn{border:0;background:transparent;padding:9px 14px;border-radius:8px;color:var(--muted);font-weight:600;font-size:14px;cursor:pointer;transition:background .15s,color .15s}
        .nav-btn:hover{color:var(--ink);background:var(--line-2)}
        .nav-btn.active{color:#e4161f;background:#fde7e8}
        .nav-cta{border:0;color:#fff;background:var(--ink);border-radius:8px;padding:10px 16px;font-weight:600;font-size:14px;cursor:pointer;transition:background .15s}
        .nav-cta:hover{background:var(--accent)}
        .nav-actions{display:flex;align-items:center;gap:10px}
        .nav-wish{position:relative;display:inline-flex;align-items:center;justify-content:center;width:42px;height:42px;border:1px solid var(--line);background:#fff;border-radius:10px;color:var(--ink-2);cursor:pointer;transition:all .15s;padding:0}
        .nav-wish svg{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
        .nav-wish:hover{border-color:#fecdca;background:var(--live-soft);color:var(--live)}
        .nav-wish.on{border-color:#fecdca;background:var(--live-soft);color:var(--live)}
        .nav-wish.on svg{fill:var(--live)}
        .nav-wish-n{position:absolute;top:-6px;right:-6px;min-width:18px;height:18px;padding:0 5px;border-radius:9px;background:var(--live);color:#fff;font-size:11px;font-weight:700;line-height:18px;text-align:center;box-sizing:border-box}
        .nav-wish-m{display:none}

        /* hero */
        .hero{background:linear-gradient(90deg,#fff 0%,#fbf9f2 45%,#f7f3e8 100%);padding:76px 0 68px;border-bottom:1px solid var(--line)}
        .hero-inner{display:grid;grid-template-columns:1.2fr .8fr;gap:42px;align-items:center}
        h1{font:800 clamp(36px,5vw,58px)/1.08 'Plus Jakarta Sans',sans-serif;letter-spacing:-2px;margin:0 0 18px;color:var(--ink)}
        h1 em{color:var(--accent);font-style:normal}
        .hero-copy{color:var(--ink-2);font-size:17px;line-height:1.75;max-width:540px}
        .hero-actions{display:flex;gap:12px;flex-wrap:wrap;margin-top:26px}
        .primary-btn,.secondary-btn{padding:13px 20px;border-radius:10px;font-weight:600;border:1px solid var(--accent);cursor:pointer;transition:transform .15s,background .15s,box-shadow .15s}
        .primary-btn{background:var(--accent);color:#fff}
        .primary-btn:hover{background:var(--accent-dark);box-shadow:var(--shadow-md);transform:translateY(-1px)}
        .secondary-btn{background:#fff;color:var(--accent)}
        .secondary-btn:hover{background:var(--accent-soft)}
        .stat-row{display:flex;flex-wrap:wrap;gap:10px;margin-top:28px}
        .stat-pill{border:1px solid var(--line);border-radius:10px;padding:11px 14px;background:#fff;color:var(--muted);font-size:13px;box-shadow:var(--shadow-sm)}
        .stat-pill strong{color:var(--ink)}
        .hero-art{min-height:270px;display:grid;place-items:center;position:relative}
        .sale-orb{width:min(270px,70vw);aspect-ratio:1;border-radius:28% 72% 60% 40%/42% 38% 62% 58%;background:linear-gradient(145deg,#e73e49,#861018);box-shadow:0 28px 60px rgba(163,20,30,.28);display:grid;place-items:center;transform:rotate(-6deg);color:#fff;text-align:center}
        .sale-orb div{transform:rotate(6deg)}
        .sale-orb strong{display:block;font:800 58px 'Plus Jakarta Sans',sans-serif;letter-spacing:-2px}
        .sale-orb span{font-size:12px;letter-spacing:2px;font-weight:600;opacity:.85}
        .float-tag{position:absolute;background:#fff;padding:11px 15px;border-radius:12px;box-shadow:var(--shadow-md);font-size:13px;font-weight:600;color:var(--ink-2)}
        .tag-one{top:17px;right:0}.tag-two{bottom:17px;left:0}

        .hero-search{display:flex;gap:8px;margin-top:22px;max-width:520px;background:#fff;border:1px solid var(--line);border-radius:14px;padding:6px;box-shadow:var(--shadow-sm);transition:border-color .15s,box-shadow .15s}
        .hero-search:focus-within{border-color:var(--accent);box-shadow:0 0 0 3px var(--accent-soft)}
        .hero-search input{flex:1;min-width:0;border:0;outline:0;background:transparent;padding:10px 12px;font-size:15px;color:var(--ink)}
        .hero-search button{border:0;background:var(--accent);color:#fff;border-radius:10px;padding:11px 18px;font-weight:600;cursor:pointer;transition:background .15s}
        .hero-search button:hover{background:var(--accent-dark)}
        .stat-grid{display:grid;grid-template-columns:repeat(4,auto);justify-content:start;gap:14px 28px;margin-top:30px}
        .stat-item{border-left:2px solid var(--line);padding-left:14px}
        .stat-item strong{display:block;font:800 26px 'Plus Jakarta Sans',sans-serif;letter-spacing:-.6px;color:var(--ink)}
        .stat-item span{font-size:12px;color:var(--muted)}

        .hero-collage,.hero-art{display:none !important}@media (min-width:1280px){.hero{position:relative;overflow:hidden;background:#f5e8dc;width:100%;box-sizing:border-box;aspect-ratio:1679/937;max-height:92vh;min-height:620px;display:grid;align-content:center}.hero::after{content:"";position:absolute;top:0;bottom:0;right:0;aspect-ratio:1679/937;background:url(/hero-banner.jpg) center/100% 100% no-repeat;-webkit-mask-image:linear-gradient(90deg,transparent 0,#000 22%);mask-image:linear-gradient(90deg,transparent 0,#000 22%);z-index:0}.hero .hero-inner{position:relative;z-index:1;top:-5vh;margin-left:clamp(24px,5vw,100px) !important;margin-right:auto !important}html body .hero h1{font-size:clamp(46px,3.9vw,78px) !important;line-height:1.02 !important}html body .hero .hero-copy{font-size:clamp(16px,1.05vw,20px) !important;max-width:clamp(430px,30vw,610px) !important;line-height:1.6 !important}html body .hero .hero-search{max-width:clamp(430px,30vw,610px) !important}html body .hero .hero-search input{font-size:clamp(14px,.9vw,17px) !important;padding:clamp(11px,.8vw,16px) 14px !important}html body .hero .hero-search button{font-size:clamp(14px,.9vw,16px) !important;padding:clamp(11px,.8vw,15px) clamp(18px,1.3vw,26px) !important}html body .hero .hero-actions .primary-btn,html body .hero .hero-actions .secondary-btn{font-size:clamp(14px,.9vw,16px) !important;padding:clamp(12px,.9vw,16px) clamp(20px,1.5vw,28px) !important}html body .hero .stat-item strong{font-size:clamp(23px,1.6vw,32px) !important}html body .hero .stat-item span{font-size:clamp(12px,.78vw,14px) !important}.hero h1,.hero-copy{text-shadow:none}}@media (max-width:1279px){.hero{padding:28px 0 0 !important;overflow-x:clip}.hero-inner::after{content:"";display:block;grid-column:1/-1;aspect-ratio:900/1031;width:100vw;margin-left:calc(50% - 50vw);margin-top:26px;border-radius:0;background:url(/hero-mobile.jpg) center/cover no-repeat}}@media (max-width:767px){html body .hero h1{font-size:clamp(36px,10.5vw,52px) !important;line-height:1.05 !important}html body .hero .hero-copy{font-size:17px !important;line-height:1.5 !important}html body .hero .hero-search,html body .hero .stat-grid,html body .hero .hero-actions .secondary-btn{display:none !important}html body .hero .hero-actions{margin-top:20px !important}html body .hero .hero-actions .primary-btn{width:100% !important;flex:1 1 100% !important;border-radius:999px !important;padding:15px 20px !important;font-weight:700 !important;letter-spacing:.04em !important;text-transform:uppercase !important}}
        .collage-card{position:absolute;display:block;width:50%;aspect-ratio:3/4;border-radius:18px;overflow:hidden;background:#fff;border:4px solid #fff;box-shadow:0 24px 50px -18px rgba(16,24,40,.35);transition:transform .25s}
        .collage-card img{width:100%;height:100%;object-fit:cover;object-position:center top;display:block}
        .collage-card.c0{left:0;top:0;transform:rotate(-4deg);z-index:1}
        .collage-card.c1{right:0;top:11%;transform:rotate(4deg);z-index:2}
        .collage-card.c2{left:27%;bottom:0;width:44%;transform:rotate(-1.5deg);z-index:3}
        .collage-card:hover{transform:rotate(0) scale(1.03);z-index:5}
        .collage-badge{position:absolute;top:10px;left:10px;background:var(--live);color:#fff;border-radius:8px;padding:5px 9px;font-size:12px;font-weight:700}
        .collage-meta{position:absolute;left:0;right:0;bottom:0;display:flex;flex-direction:column;gap:1px;padding:28px 11px 10px;background:linear-gradient(transparent,rgba(16,24,40,.82));color:#fff;font-size:12px}
        .collage-meta b{font-size:13px}
        .collage-meta em{font-style:normal;opacity:.9}
        .collage-card.c1 .collage-meta{align-items:flex-end;text-align:right}

        /* sections */
        .section{padding:52px 0}
        .section.alt{background:#fff;border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
        .section-heading{display:flex;align-items:end;justify-content:space-between;gap:20px;margin-bottom:24px}
        .section-heading h2{font:800 clamp(24px,3vw,32px) 'Plus Jakarta Sans',sans-serif;letter-spacing:-.8px;margin-bottom:6px}
        .section-heading p{color:var(--muted);margin-bottom:0;line-height:1.6}
        .text-btn{background:transparent;border:0;color:var(--accent);font-weight:600;cursor:pointer;white-space:nowrap}
        .text-btn:hover{text-decoration:underline}

        /* product filters */
        .toolbar{display:grid;grid-template-columns:minmax(180px,1.4fr) repeat(3,minmax(120px,1fr));gap:12px;margin:22px 0}
        .toolbar input,.toolbar select,.price-filters input{width:100%;min-width:0;padding:12px 14px;border:1px solid var(--line);background:#fff;color:var(--ink);border-radius:10px;outline:none;transition:border-color .15s,box-shadow .15s}
        .toolbar input:focus,.toolbar select:focus,.price-filters input:focus{border-color:var(--accent);box-shadow:0 0 0 3px var(--accent-soft)}
        .price-filters{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:0 0 20px}
        .price-filters label{display:grid;gap:6px;color:var(--muted);font-size:12px;font-weight:600}
        .reset-btn{border:1px solid var(--line);background:#fff;border-radius:10px;padding:10px 14px;color:var(--accent);font-weight:600;cursor:pointer}
        .reset-btn:hover{background:var(--accent-soft)}

        /* product cards */
        .product-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:20px}
        .load-more-wrap{display:flex;justify-content:center;padding:28px 0 8px}
        .load-more-btn{padding:11px 22px;border-radius:10px;border:1px solid #d6d9e0;background:#fff;color:#1f2430;font-weight:600;cursor:pointer}
        .load-more-btn:hover{background:#f3f4f7}
        .product-card{background:#fff;border:1px solid var(--line);border-radius:16px;overflow:hidden;transition:transform .18s,box-shadow .18s,border-color .18s}
        .product-card:hover{transform:translateY(-3px);box-shadow:var(--shadow-md);border-color:#d0d5dd}
        .product-media{position:relative}
        .product-image{aspect-ratio:3/4;background:#f2f4f7;display:block;position:relative;overflow:hidden}
        .product-image img{width:100%;height:100%;object-fit:cover;object-position:center top;display:block;transition:transform .3s}
        .product-card:hover .product-image img{transform:scale(1.04)}
        .discount-badge{position:absolute;top:12px;left:12px;background:var(--live);color:#fff;border-radius:8px;padding:6px 10px;font-size:12px;font-weight:700;letter-spacing:.2px}
        .image-placeholder{display:grid;place-items:center;height:100%;color:var(--muted);font-size:12px}
        .heart-btn{position:absolute;top:10px;right:10px;width:38px;height:38px;border:0;border-radius:50%;background:#fff;display:grid;place-items:center;cursor:pointer;box-shadow:0 2px 8px rgba(16,24,40,.18);transition:transform .15s}
        .heart-btn:hover{transform:scale(1.1)}
        .heart-btn svg,.wish-toggle svg{width:18px;height:18px;fill:none;stroke:var(--ink-2);stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
        .heart-btn.saved svg{fill:var(--live);stroke:var(--live)}
        .heart-btn.saved{animation:heartPop .35s}
        @keyframes heartPop{50%{transform:scale(1.28)}}
        .product-info{padding:16px 16px 14px}
        .product-brand{display:flex;align-items:center;min-height:48px;margin-bottom:10px}
        .brand-text{font:800 17px 'Plus Jakarta Sans',sans-serif;letter-spacing:1.8px;text-transform:uppercase;color:var(--ink);line-height:1.1}
        .product-info h3{font-size:15px;line-height:1.4;margin-bottom:10px;min-height:42px;font-weight:600}
        .product-tags{margin:0 0 14px}
        .tag-pill{display:inline-flex;align-items:center;gap:7px;background:var(--line-2);color:var(--ink-2);border-radius:999px;padding:4px 11px;font-size:12px;text-transform:capitalize}
        .tag-part{display:inline-flex;align-items:center;gap:7px}
        .tag-pill .dot{width:3px;height:3px;border-radius:50%;background:#98a2b3;display:inline-block}
        .price-row{display:flex;align-items:baseline;flex-wrap:nowrap;gap:4px clamp(6px,2vw,12px);margin-bottom:14px}
        .price-row strong{font-size:clamp(12px,3.3vw,18px);font-weight:700;color:var(--ink);font-family:'Plus Jakarta Sans',sans-serif;letter-spacing:-.3px;white-space:nowrap}
        .price-row del{font-size:clamp(12px,3.3vw,18px);font-weight:600;color:#d92d20;font-family:'Plus Jakarta Sans',sans-serif;letter-spacing:-.3px;text-decoration-thickness:1.5px;white-space:nowrap}
        .product-link{display:flex;justify-content:space-between;align-items:center;color:var(--accent);border-top:1px solid var(--line-2);padding-top:12px;font-size:14px;font-weight:600}
        .product-link:hover{color:var(--accent-dark)}
        .size-row{list-style:none;display:flex;flex-wrap:wrap;gap:6px;margin:0 0 14px;padding:0}
        /* Shop deal ko neeche chipka do taake sab cards mein ek line par aaye */
        .product-grid > article{display:flex;flex-direction:column}
        .product-grid > article .product-info{flex:1;display:flex;flex-direction:column}
        .product-grid > article .product-info .product-link{margin-top:auto}
        .size-box{min-width:34px;padding:5px 8px;border:1px solid #d0d5dd;border-radius:8px;font-size:12px;font-weight:600;text-align:center;color:var(--ink);background:#fff}
        .size-box.sold-out{color:#98a2b3;background:#f2f4f7;border-color:var(--line-2);text-decoration:line-through;opacity:.7}

        /* results bar (count + sort + wishlist) */
        .results-bar{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin:24px 0 18px}
        .results-bar .count{margin:0;color:var(--muted);font-size:14px}
        .results-actions{display:flex;align-items:center;gap:14px}
        .sort-select{padding:10px 14px;border:1px solid var(--line);background:#fff;border-radius:999px;color:var(--ink-2);font-weight:600;font-size:14px;cursor:pointer;outline:none}
        .sort-select:focus{border-color:var(--accent);box-shadow:0 0 0 3px var(--accent-soft)}
        .bar-divider{width:1px;height:22px;background:var(--line)}
        .wish-toggle{display:inline-flex;align-items:center;gap:8px;border:1px solid var(--line);background:#fff;border-radius:999px;padding:9px 15px;font-weight:600;font-size:14px;color:var(--ink-2);cursor:pointer;transition:all .15s}
        .wish-toggle:hover{border-color:#fecdca;background:var(--live-soft)}
        .wish-toggle.active{background:var(--live-soft);border-color:#fecdca;color:var(--live)}
        .wish-toggle.active svg{fill:var(--live);stroke:var(--live)}
        .wish-toggle svg{width:16px;height:16px}

        /* ---------- brand directory ---------- */
        .brand-toolbar{display:flex;flex-wrap:wrap;gap:12px;align-items:center;margin-bottom:16px}
        .search-wrap{position:relative;flex:1 1 240px;min-width:200px}
        .search-wrap input{width:100%;padding:12px 14px 12px 40px;border:1px solid var(--line);background:#fff;border-radius:10px;outline:none;transition:border-color .15s,box-shadow .15s}
        .search-wrap input:focus{border-color:var(--accent);box-shadow:0 0 0 3px var(--accent-soft)}
        .search-wrap::before{content:"";position:absolute;left:14px;top:50%;width:11px;height:11px;border:2px solid #98a2b3;border-radius:50%;transform:translateY(-62%)}
        .search-wrap::after{content:"";position:absolute;left:25px;top:50%;width:6px;height:2px;background:#98a2b3;transform:translateY(5px) rotate(45deg)}
        .brand-toolbar select{padding:12px 14px;border:1px solid var(--line);background:#fff;border-radius:10px;color:var(--ink-2);outline:none;cursor:pointer}
        .brand-toolbar select:focus{border-color:var(--accent);box-shadow:0 0 0 3px var(--accent-soft)}

        .tab-row{display:flex;align-items:center;gap:8px;overflow-x:auto;padding:4px 2px 12px;margin-bottom:8px;scrollbar-width:thin}
        .tab{flex-shrink:0;display:inline-flex;align-items:center;gap:8px;padding:9px 16px;border:1px solid var(--line);background:#fff;color:var(--ink-2);border-radius:999px;font-weight:600;font-size:14px;cursor:pointer;transition:all .15s}
        .tab:hover{border-color:#d9b8ba;background:#fafbff}
        .tab .count{font-size:11px;font-weight:700;color:var(--muted);background:var(--line-2);border-radius:999px;padding:2px 7px}
        .tab.active{background:var(--accent);border-color:var(--accent);color:#fff;box-shadow:0 6px 14px -6px rgba(208,26,38,.55)}
        .tab.active .count{background:rgba(255,255,255,.22);color:#fff}
        .tab-divider{flex-shrink:0;width:1px;height:26px;background:var(--line);margin:0 6px}
        .clear-btn{flex-shrink:0;display:inline-flex;align-items:center;gap:6px;border:0;background:transparent;color:var(--muted);font-weight:600;font-size:14px;cursor:pointer;padding:9px 10px;border-radius:8px}
        .clear-btn:hover:not(:disabled){color:var(--accent);background:var(--accent-soft)}
        .clear-btn:disabled{opacity:.45;cursor:default}
        .result-count{color:var(--muted);font-size:13px;margin:6px 0 16px}

        .brand-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px;align-items:start}
        .brand-card{background:#fff;border:1px solid var(--line);border-radius:16px;padding:20px;min-width:0;box-shadow:var(--shadow-sm);transition:transform .2s,box-shadow .2s,border-color .2s;animation:cardIn .4s ease both}
        .brand-card:hover{transform:translateY(-3px);box-shadow:var(--shadow-md);border-color:#c7cdf0}
        .brand-card.is-open{border-color:var(--accent)}
        @keyframes cardIn{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
        .brand-card-top{display:flex;gap:14px;align-items:flex-start;margin-bottom:16px}
        .logo-tile{flex-shrink:0;display:grid;place-items:center;background:var(--paper);border:1px solid var(--line-2);border-radius:14px;overflow:hidden;color:var(--accent);font:800 24px 'Plus Jakarta Sans',sans-serif}
        .logo-tile.md{width:62px;height:62px}
        .logo-tile.sm{width:92px;height:52px;border-radius:12px;font-size:20px;background:#fff}
        .logo-tile.sm img{padding:4px}
        .logo-tile.lg{display:flex;align-items:center;justify-content:flex-start;width:auto;height:48px;max-width:170px;background:transparent;border:0;border-radius:0;overflow:visible}
        .logo-tile.lg img{width:auto;height:100%;max-width:170px;padding:0;object-fit:contain}
        .logo-tile img{width:100%;height:100%;object-fit:contain;padding:8px}
        .brand-card:hover .logo-tile{background:var(--accent-soft)}
        .brand-meta{flex:1;min-width:0}
        .brand-title-row{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:6px}
        .brand-card h3{font:700 18px 'Plus Jakarta Sans',sans-serif;letter-spacing:-.3px;margin:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
        .discount-pill{flex-shrink:0;background:var(--live-soft);color:var(--live);border:1px solid #fecdca;border-radius:999px;padding:4px 10px;font-size:11px;font-weight:700}
        .chevron-btn{flex-shrink:0;width:28px;height:28px;border:0;background:transparent;border-radius:8px;cursor:pointer;display:grid;place-items:center}
        .chevron-btn:hover{background:var(--line-2)}
        .chevron{width:8px;height:8px;border-right:2px solid var(--muted);border-bottom:2px solid var(--muted);transform:rotate(-45deg);transition:transform .2s}
        .is-open .chevron{transform:rotate(45deg)}
        .brand-status{display:flex;align-items:center;flex-wrap:wrap;gap:6px;margin:0;font-size:13px;color:var(--muted)}
        .live-dot{width:8px;height:8px;border-radius:50%;background:var(--live);box-shadow:0 0 0 0 rgba(217,45,32,.5);animation:pulse 1.8s infinite}
        @keyframes pulse{70%{box-shadow:0 0 0 7px rgba(217,45,32,0)}100%{box-shadow:0 0 0 0 rgba(217,45,32,0)}}
        .live-text{color:var(--live);font-weight:700;font-size:12px}
        .unverified-dot{width:8px;height:8px;border-radius:50%;background:#f79009}
        .unverified-text{color:#b54708;font-weight:700;font-size:12px}
        .status-sep{opacity:.6}
        .brand-card.is-recent{position:relative;border-color:var(--accent);background:#fff;box-shadow:var(--shadow-sm)}
        .brand-card.is-recent .logo-tile{border-color:var(--accent);box-shadow:0 0 0 3px var(--accent-soft)}
        .recent-ribbon{position:absolute;top:-13px;right:16px;display:inline-flex;align-items:center;padding:5px 12px;border-radius:999px;background:var(--accent);color:#fff;font-size:11px;font-weight:800;letter-spacing:.04em;box-shadow:0 4px 12px rgba(228,33,46,.35)}
        .recent-row{display:flex;align-items:center;flex-wrap:wrap;gap:8px;margin-top:8px}
        .recent-tag{display:inline-flex;align-items:center;gap:4px;padding:4px 12px;border-radius:999px;background:var(--accent);color:#fff;font-size:11px;font-weight:700}
        .recent-ago{font-size:12px;color:var(--muted)}

        .deals-layout{display:grid;grid-template-columns:270px minmax(0,1fr);gap:28px;align-items:start;margin-top:22px}
        .container.container-wide{width:min(96vw,1800px);max-width:1800px}
        .side-filters{margin-top:16px;padding:16px;background:#fff;border:1px solid var(--line);border-radius:16px;display:grid;gap:14px}
        .side-filters .price-filters{margin:0}
        .side-filters .reset-btn{width:100%}
        .side-filters.mobile-filters{display:none}
        .mbar{display:none}
        .navcats{display:none}
        .nav-wish.nav-wish-d{width:auto;padding:0 16px;gap:8px}
        .nav-wish-t{font-size:14px;font-weight:700;color:var(--ink)}
        .cg,.cstrip{display:none}
        @media(max-width:900px){
          /* mobile-grid */
          .cg{display:flex;flex-direction:column;position:fixed;inset:0;z-index:3500;background:#fff}
          .cg-top{display:flex;align-items:center;gap:12px;padding:12px 14px;border-bottom:1px solid var(--line);font-size:17px}
          .cg-back{border:0;background:transparent;font-size:30px;line-height:1;color:var(--ink);padding:0 6px;cursor:pointer}
          .cg-tabs{display:flex;gap:26px;padding:0 16px;border-bottom:1px solid var(--line);overflow-x:auto;scrollbar-width:none}
          .cg-tabs button{flex:none;border:0;background:transparent;font:inherit;font-size:16px;font-weight:700;color:var(--muted);padding:13px 0 10px;border-bottom:3px solid transparent;cursor:pointer}
          .cg-tabs button.on{color:var(--ink);border-bottom-color:var(--ink)}
          .cg-grid{flex:1;overflow-y:auto;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px 4px;padding:16px 8px 40px;align-content:start}
          .cg-item{border:0;background:transparent;font:inherit;display:flex;flex-direction:column;align-items:center;gap:6px;cursor:pointer;color:var(--ink);font-size:12px;font-weight:600;text-align:center;min-width:0;padding:0 2px}
          .cg-item span:last-child{max-width:100%;overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;line-height:1.2}
          .cg-c{width:100%;max-width:92px;aspect-ratio:1;height:auto;border-radius:50%;overflow:hidden;background:linear-gradient(#f2f4f7,#d6dce8);display:grid;place-items:center;flex:none}
          .cg-c.sm{width:100%;max-width:84px;height:auto;aspect-ratio:1}
          .cg-c img{width:100%;height:100%;object-fit:cover;display:block}
          .cg-ph{font-size:28px;font-weight:800;color:var(--muted)}
          .cstrip{display:flex;gap:8px;overflow-x:auto;scrollbar-width:none;padding:12px 2px 8px;margin:0 0 6px}
          .cstrip::-webkit-scrollbar{display:none}
          .cs-item{flex:none;width:calc((100% - 24px) / 4);border:0;background:transparent;font:inherit;display:flex;flex-direction:column;align-items:center;gap:6px;cursor:pointer;color:var(--ink);font-size:12px;font-weight:600;text-align:center;padding:4px 2px}
          .cs-item span:last-child{max-width:100%;overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;line-height:1.2}
          .cs-item.on .cg-c{outline:3px solid var(--ink);outline-offset:2px}
          .cbar-cats{display:none}
          .cbar:not(:has(.cbar-subs)){display:none}
        }
        .navcats-arrow{display:none}
        .cath,.mfb,.mfs{display:none}
        @media(max-width:900px){
          /* mobile-catpage */
          .cath{display:flex;align-items:center;gap:14px;padding:8px 2px 10px;margin:0 0 4px}
          .cath-back{border:0;background:transparent;font-size:34px;line-height:1;color:var(--ink);padding:0 6px 4px 0;cursor:pointer}
          .cath b{display:block;font-size:19px;color:var(--ink)}
          .cath small{display:block;font-size:13px;color:var(--muted);margin-top:2px}
          .cath + .section-heading{display:none}
          .mbar,.side-filters.mobile-filters,.side-filters.mobile-filters.open{display:none!important}
          .cbar{margin:0;border:0;background:transparent;border-radius:0;overflow:visible}
          .cbar-tabs,.cbar-cats{display:none!important}
          .cbar{background:transparent!important;border:0!important;box-shadow:none!important;border-radius:0!important}
          .cbar-row{padding:0!important}
          .cbar-subs{padding:0 0 10px!important}
          .toolbar{display:none!important}
          .cbar-subs{padding:0 0 8px}
          .toolbar input[type="search"]{background:#eef1f6;border-color:transparent;border-radius:12px}
          .cstrip{gap:10px;padding:10px 0 8px}
          .cs-item{width:64px;font-size:11px;padding:0;gap:5px}
          .cg-c.sm{width:58px;max-width:58px}
          .mfb{display:flex;gap:8px;overflow-x:auto;scrollbar-width:none;padding:6px 0 12px}
          .mfb::-webkit-scrollbar{display:none}
          .mfb-chip{flex:none;border:1px solid #d0d5dd;background:#fff;border-radius:10px;padding:9px 13px;font:inherit;font-size:14px;font-weight:600;color:var(--ink);cursor:pointer;white-space:nowrap}
          .mfb-chip.on{border-color:var(--ink);background:var(--ink);color:#fff}
          .mfb-chip.reset{border-color:transparent;background:transparent;color:var(--accent)}
          .mfs{display:block;position:fixed;inset:0;z-index:4000}
          .mfs-bg{position:absolute;inset:0;background:rgba(16,24,40,.45)}
          .mfs-card{position:absolute;left:0;right:0;bottom:0;background:#fff;border-radius:18px 18px 0 0;max-height:80vh;display:flex;flex-direction:column}
          .mfs-head{display:flex;align-items:center;justify-content:space-between;padding:16px 18px;border-bottom:1px solid var(--line);font-size:17px}
          .mfs-head button{border:0;background:transparent;font-size:20px;color:var(--ink);cursor:pointer}
          .mfs-body{padding:16px 18px;overflow-y:auto}
          .mfs-done{margin:8px 18px 18px;border:0;border-radius:12px;background:var(--ink);color:#fff;font:inherit;font-size:16px;font-weight:700;padding:14px;cursor:pointer}
        }
        @media(max-width:900px){
          /* mobile-navbar */
          .navbar.has-cats{position:static;flex-wrap:wrap;align-items:center;gap:10px;padding:10px 4% 0}
          .navbar.has-cats .logo{order:1;margin-right:auto}
          .navbar.has-cats .nav-wish-m{order:2;margin-left:0}
          .navbar.has-cats .nav-burger{order:3;margin-left:0}
          .navbar.has-cats .nav-search{display:flex;order:4;flex-basis:100%}
          .navbar.has-cats .nav-search input{flex:1;min-width:0;height:42px;border:2px solid var(--ink);border-right:0;border-radius:10px 0 0 10px;padding:0 14px;font:inherit;font-size:14px;background:#fff;color:var(--ink);outline:none}
          .navbar.has-cats .nav-search button{width:52px;height:42px;border:2px solid var(--ink);border-radius:0 10px 10px 0;background:var(--ink);color:#fff;display:grid;place-items:center;cursor:pointer}
          .navbar.has-cats .navcats{display:block;position:relative;order:10;flex:0 0 auto;min-width:0;width:calc(100% + 8%);margin:0 -4%;border-top:1px solid var(--line)}
          .navcats-wrap{display:flex;align-items:center}
          .navcats-row{flex:1;min-width:0;display:flex;align-items:center;gap:22px;overflow-x:auto;scrollbar-width:none;padding:0 4%}
          .navcats-row::-webkit-scrollbar{display:none}
          .navcats-btn{flex:none;border:0;background:transparent;font:inherit;font-size:14px;font-weight:600;color:var(--ink);padding:12px 0 9px;border-bottom:3px solid transparent;cursor:pointer;white-space:nowrap}
          .navcats-btn.on,.navcats-btn.open{border-bottom-color:var(--ink)}
          .navcats-arrow{display:grid;place-items:center;flex:none;width:28px;height:36px;border:0;background:#fff;font-size:22px;line-height:1;color:var(--ink);cursor:pointer}
          .navcats-mega{position:absolute;left:0;right:0;top:100%;z-index:30;display:grid;grid-template-columns:1fr;gap:18px;background:#fff;border-top:1px solid var(--line);box-shadow:0 18px 40px rgba(16,24,40,.16);padding:16px 5%;max-height:65vh;overflow:auto}
          .navcats-head{display:flex;justify-content:space-between;width:100%;border:0;background:transparent;font:inherit;font-size:13px;font-weight:800;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);padding:0 0 8px;border-bottom:1px solid var(--line);cursor:pointer}
          .navcats-head span{font-weight:600;letter-spacing:0}
          .navcats-list{padding-top:6px}
          .navcats-link{display:block;width:100%;text-align:left;border:0;background:transparent;font:inherit;font-size:15px;font-weight:700;color:var(--ink);padding:8px 0;cursor:pointer}
          .navcats-link.sub{font-weight:500;color:var(--ink-2);padding:6px 0 6px 14px}
          .cbar-tabs{display:none}
        }
        .nav-search{display:none}
        @media(min-width:901px){
          /* navbar-light */
          .navbar.has-cats{justify-content:flex-start;gap:0 28px;padding-top:12px}
          .navbar.has-cats .logo{order:1;display:flex;align-items:center}
          .navbar.has-cats .nav-links{display:none}
          .navbar.has-cats .nav-cta{display:none}
          .navbar.has-cats .nav-search{display:flex;order:2;flex:1 1 auto;max-width:620px;margin:0 auto}
          .navbar.has-cats .nav-search input{flex:1;min-width:0;height:44px;border:2px solid var(--ink);border-right:0;border-radius:10px 0 0 10px;padding:0 16px;font:inherit;font-size:14px;background:#fff;color:var(--ink);outline:none}
          .navbar.has-cats .nav-search input:focus{border-color:var(--accent)}
          .navbar.has-cats .nav-search button{width:56px;height:44px;border:2px solid var(--ink);border-radius:0 10px 10px 0;background:var(--ink);color:#fff;display:grid;place-items:center;cursor:pointer}
          .navbar.has-cats .nav-search button:hover{background:var(--accent);border-color:var(--accent)}
          .navbar.has-cats .nav-actions{order:3}
          .menu-side{background:transparent;border:0;padding:0;box-shadow:none}
          .menu-side .side-filters{margin-top:0}
        }
        @media(min-width:901px){
          .navbar.has-cats{flex-wrap:wrap;padding-bottom:0}
          .navcats{display:block;position:relative;flex-basis:100%;order:10;border-top:1px solid var(--line);margin-top:12px}
          .navcats-row{display:flex;align-items:center;gap:26px}
          .navcats-btn{border:0;background:transparent;font:inherit;font-size:15px;font-weight:600;color:var(--ink);padding:13px 0 11px;border-bottom:3px solid transparent;cursor:pointer;white-space:nowrap}
          .navcats-btn:hover{color:var(--accent)}
          .navcats-btn.on,.navcats-btn.open{border-bottom-color:var(--ink)}
          .navcats-mega{position:absolute;left:0;right:0;top:100%;z-index:30;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:28px;background:#fff;border:1px solid var(--line);border-top:0;border-radius:0 0 16px 16px;box-shadow:0 18px 40px rgba(16,24,40,.14);padding:22px 26px;max-height:70vh;overflow:auto}
          .navcats-head{display:flex;justify-content:space-between;width:100%;border:0;background:transparent;font:inherit;font-size:13px;font-weight:800;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);padding:0 0 10px;border-bottom:1px solid var(--line);cursor:pointer}
          .navcats-head span{font-weight:600;letter-spacing:0}
          .navcats-head:hover{color:var(--accent)}
          .navcats-list{padding-top:8px}
          .navcats-link{display:block;width:100%;text-align:left;border:0;background:transparent;font:inherit;font-size:14px;font-weight:700;color:var(--ink);padding:6px 0;cursor:pointer}
          .navcats-link.sub{font-weight:500;color:var(--ink-2);padding:3px 0 3px 12px}
          .navcats-link:hover{color:var(--accent)}
        }
        .cbar{margin:18px 0 0;background:#fff;border:1px solid var(--line);border-radius:16px;overflow:hidden}
        .cbar-rowwrap{position:relative;display:flex;align-items:center}
        .cbar-row{flex:1;min-width:0;display:flex;gap:8px;overflow-x:auto;scrollbar-width:none;padding:0 16px}
        .cbar-row::-webkit-scrollbar{display:none}
        .cbar-arrow{display:none}
        .cbar-tabs{border-bottom:1px solid var(--line)}
        .cbar-tabs .cbar-row{gap:26px}
        .cbar-tab{flex:none;border:0;background:transparent;font:inherit;font-size:16px;font-weight:700;color:var(--muted);padding:14px 0 11px;border-bottom:3px solid transparent;cursor:pointer;white-space:nowrap}
        .cbar-tab:hover{color:var(--ink)}
        .cbar-tab.on{color:var(--ink);border-bottom-color:var(--ink)}
        .cbar-cats{padding:11px 0}
        .cbar-subs{padding:0 0 11px}
        .cbar-pill{flex:none;white-space:nowrap;border:1px solid var(--line);background:#f4f6fa;color:var(--ink-2);border-radius:999px;font:inherit;font-size:13px;font-weight:600;padding:8px 14px;cursor:pointer;transition:all .15s}
        .cbar-pill:hover{border-color:var(--ink);color:var(--ink)}
        .cbar-pill.on{background:var(--ink);border-color:var(--ink);color:#fff}
        .cbar-pill.sub{background:#fff}
        .cbar-pill.sub.on{background:var(--accent);border-color:var(--accent)}
        .crumbs,.side-title{display:none}
        .fsec{border-bottom:1px solid var(--line)}
        .fsec-head{width:100%;display:flex;align-items:center;justify-content:space-between;border:0;background:transparent;font:inherit;font-size:15px;font-weight:800;color:var(--ink);padding:16px 2px;cursor:pointer;text-align:left}
        .fsec-ico{font-size:20px;font-weight:400;line-height:1;color:var(--ink)}
        .fsec-body{padding:0 2px 16px}
        .sc-row{display:flex;align-items:center;justify-content:space-between}
        .sc-pick{flex:1;min-width:0;display:flex;align-items:center;gap:10px;border:0;background:transparent;font:inherit;font-size:14px;color:var(--ink-2);padding:8px 0;cursor:pointer;text-align:left}
        .sc-pick:hover{color:var(--ink)}
        .sc-radio{flex:none;width:16px;height:16px;border-radius:50%;border:1.5px solid #b9bfca;background:#fff;display:inline-block}
        .sc-row.on .sc-radio{border:5px solid var(--ink)}
        .sc-row.on .sc-pick{color:var(--ink);font-weight:800}
        .sc-label{flex:1;min-width:0}
        .sc-count{font-size:12px;color:var(--muted)}
        .sc-row.sub{padding-left:26px}
        .sc-row.sub .sc-pick{font-size:13px}
        .sc-exp{flex:none;width:28px;height:28px;border:0;background:transparent;font-size:20px;line-height:1;color:var(--ink);cursor:pointer}
        .sc-list{display:grid}
        @media(min-width:901px){
          .menu-side>.menu-nav{display:none}
          .cbar{display:none!important}
          .crumbs{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin:18px 0 6px;font-size:13px;color:var(--muted)}
          .crumb-item{display:inline-flex;align-items:center;gap:6px}
          .crumb-item button{border:0;background:transparent;font:inherit;color:var(--muted);cursor:pointer;padding:0}
          .crumb-item button:hover{color:var(--ink);text-decoration:underline}
          .crumb-cur{color:var(--ink);font-weight:700}
          .side-title{display:block;font-size:20px;font-weight:800;color:var(--ink);padding:4px 2px 10px;border-bottom:1px solid var(--line)}
          .menu-side .side-filters{display:block;background:transparent;border:0;box-shadow:none;padding:0;gap:0}
          .menu-side .side-filters .reset-btn{margin-top:16px}
          .cbar-tabs{display:none}
          .cbar:not(:has(.cbar-cats)){display:none}
          .cbar-arrow{display:grid;place-items:center;flex:none;width:34px;height:34px;border:0;background:transparent;font-size:22px;line-height:1;color:var(--ink);cursor:pointer}
          .cbar-arrow:hover{color:var(--accent)}
        }
        @media(max-width:900px){
          .cbar{margin:12px 0 0;border-radius:14px}
          .cbar-tab{font-size:15px}
        }
        @media(max-width:900px){
          .side-filters.mobile-filters.open{display:grid;margin:0 0 14px}
          .mbar{display:block;margin:0 0 12px}
          .mbar-crumb{display:flex;align-items:center;gap:10px;padding:10px 14px;background:#fff;border:1px solid var(--line);border-radius:14px}
          .mbar-path{flex:1;min-width:0;font-size:15px;font-weight:800;color:var(--ink);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
          .mbar-path span{color:var(--muted);font-weight:500}
          .mbar-change{flex:none;border:0;border-radius:999px;background:var(--ink);color:#fff;font:inherit;font-size:13px;font-weight:700;padding:9px 15px;cursor:pointer}
          .mbar-row{display:flex;gap:8px;margin-top:10px;overflow-x:auto;padding-bottom:2px;scrollbar-width:none}
          .mbar-row::-webkit-scrollbar{display:none}
          .mbar-btn,.mbar-chip{flex:none;display:inline-flex;align-items:center;gap:6px;white-space:nowrap;border-radius:999px;font:inherit;font-size:13px;font-weight:700;padding:8px 14px;cursor:pointer}
          .mbar-btn{border:1.5px solid var(--ink);background:#fff;color:var(--ink)}
          .mbar-btn.on{background:var(--ink);color:#fff}
          .mbar-chip{border:1px solid var(--accent);background:var(--accent);color:#fff}
        }
        @media (min-width:1100px){.deals-layout .menu-side{position:sticky;top:88px;max-height:calc(100vh - 108px);overflow:auto}}
        .deals-main{min-width:0}
        .deals-main .toolbar{grid-template-columns:minmax(180px,1.4fr) minmax(140px,1fr);margin-top:0}
        .menu-side{position:sticky;top:16px;max-height:calc(100vh - 32px);overflow-y:auto;background:#fff;border:1px solid var(--line);border-radius:14px;padding:14px 10px}
        .menu-title{font-size:12px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);padding:2px 12px 8px}
        .menu-note{margin:0;padding:8px 12px;font-size:13px;color:var(--muted)}
        .menu-row{display:flex;align-items:center;justify-content:space-between;gap:8px;width:100%;box-sizing:border-box;border:0;background:transparent;text-align:left;color:var(--ink);border-radius:8px;font:inherit;font-size:14px;cursor:pointer}
        .menu-row:hover{background:#f2f4f7}
        .menu-row.m1{padding:10px 12px;font-size:15px;font-weight:700;min-height:44px}
        .menu-row.m2{padding:7px 12px 7px 24px;font-weight:600;min-height:36px;color:var(--ink-2)}
        .menu-row.m3{padding:6px 12px 6px 40px;font-weight:500;min-height:34px;color:var(--muted)}
        .menu-row.on{background:var(--accent-soft);color:var(--accent);font-weight:700}
        .menu-cnt{font-size:12px;font-weight:600;color:var(--muted)}
        .menu-end{display:flex;align-items:center;gap:10px}
        .menu-chev{display:inline-block;width:7px;height:7px;border-right:2px solid var(--muted);border-bottom:2px solid var(--muted);transform:rotate(-45deg);margin-right:4px}
        .menu-chev.open{transform:rotate(45deg);margin-top:-4px}
        .menu-sep{height:1px;background:var(--line);margin:8px 12px}
        .menu-toggle{display:none;align-items:center;justify-content:space-between;width:100%;border:0;background:transparent;font:inherit;font-size:15px;font-weight:700;color:var(--ink);padding:10px 12px;min-height:44px;cursor:pointer}
        .menu-drawer-head,.menu-drawer-foot,.nav-burger,.nav-drawer,.mnav{display:none}
        @media(max-width:900px){
          .deals-layout{grid-template-columns:1fr;gap:14px}
          .menu-side{display:none}
          .menu-toggle{display:flex;justify-content:flex-start;gap:10px;border:1px solid var(--line);background:#fff;border-radius:12px}
          .menu-toggle-text{flex:1;text-align:left;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
          .menu-panel{display:none}
          .menu-panel.open{display:flex;flex-direction:column;position:fixed;top:0;right:0;bottom:0;left:0;z-index:2000;background:#fff}
          .menu-drawer-head{display:flex;align-items:center;gap:10px;padding:12px 14px;border-bottom:1px solid var(--line);font-weight:800;font-size:17px}
          .menu-close{display:flex;border:0;background:transparent;color:var(--ink);padding:8px;cursor:pointer}
          .menu-scroll{flex:1;overflow-y:auto;padding:8px 10px}
          .menu-title{display:none}
          .menu-drawer-foot{display:block;padding:12px 14px;border-top:1px solid var(--line)}
          .menu-show{width:100%;border:0;border-radius:12px;background:var(--ink);color:#fff;font:inherit;font-weight:700;font-size:15px;padding:14px;cursor:pointer}
          .navbar{flex-wrap:wrap}
          .nav-links{display:none}
          .navbar>.nav-cta{display:none}
          .navbar>.nav-actions{display:none}
          .nav-wish-m{display:inline-flex;margin-left:auto;width:44px;height:44px;border-radius:12px}
          .nav-wish-m+.nav-burger{margin-left:0}
          .nav-burger{display:flex;margin-left:auto;align-items:center;justify-content:center;width:44px;height:44px;border:1px solid var(--line);background:#fff;border-radius:12px;color:var(--ink);cursor:pointer}
          .nav-drawer{display:flex;flex-direction:column;gap:6px;flex-basis:100%;order:5;padding-top:6px}
          .nav-drawer .nav-btn{text-align:left;width:100%}
          .mnav{display:flex;flex-direction:column;position:fixed;top:0;right:0;bottom:0;left:0;z-index:3000;background:#fff;overflow-y:auto}
          .mnav-top{display:flex;align-items:center;gap:16px;padding:14px 5%}
          .mnav-x{display:flex;border:0;background:transparent;color:var(--ink);padding:8px;margin-left:-8px;cursor:pointer}
          .mnav-logo{font:800 24px 'Plus Jakarta Sans',sans-serif;color:var(--ink)}
          .mnav-logo span{color:var(--accent)}
          .mnav-tabs{display:flex;padding:6px 5% 0;border-bottom:1px solid var(--line)}
          .mnav-tab{flex:1;border:0;background:transparent;font:inherit;font-size:18px;text-transform:uppercase;color:var(--ink-2);padding:14px 0;cursor:pointer;border-bottom:3px solid transparent;margin-bottom:-1px}
          .mnav-tab.on{font-weight:800;color:var(--ink);border-bottom-color:var(--ink)}
          .mnav-list{padding:10px 5%}
          .mnav-row{display:flex;align-items:center;justify-content:space-between;gap:12px;width:100%;border:0;background:transparent;font:inherit;font-size:18px;font-weight:800;text-transform:uppercase;color:var(--ink);padding:16px 0;text-align:left;cursor:pointer}
          .mnav-row.sub{font-size:15px;font-weight:700;padding:12px 0 12px 16px;color:var(--ink-2)}
          .mnav-cnt{font-size:13px;font-weight:600;color:var(--muted);white-space:nowrap}
          .mnav-links{margin-top:auto;padding:16px 5% 24px;border-top:1px solid var(--line);display:grid;gap:6px}
          .mnav-link{border:0;background:transparent;font:inherit;font-size:16px;font-weight:600;color:var(--ink-2);text-align:left;padding:12px 0;cursor:pointer}
          .mnav-cta{border:0;border-radius:12px;background:var(--ink);color:#fff;font:inherit;font-weight:700;padding:14px;cursor:pointer}
          .mnav-note{padding:20px 5%;color:var(--muted)}
          .nav-drawer-label{font-size:12px;font-weight:800;color:var(--muted);text-transform:uppercase;letter-spacing:.06em;padding:8px 4px 0}
          .menu-nav.inline .menu-toggle,.menu-nav.inline .menu-drawer-head,.menu-nav.inline .menu-drawer-foot{display:none}
          .menu-nav.inline .menu-panel{display:block;position:static}
          .menu-nav.inline .menu-scroll{overflow:visible;padding:0}
          .navbar .nav-drawer .nav-cta{display:block;margin-left:0;width:100%;text-align:center}
        }
        @media(max-width:650px){
          .deals-main .toolbar{grid-template-columns:1fr}
        }
        .bchips{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 16px}
        .bchip{display:inline-flex;align-items:center;padding:8px 14px;border:1px solid var(--line);background:#fff;border-radius:999px;color:var(--ink-2);font:inherit;font-size:13px;font-weight:600;cursor:pointer;transition:all .15s}
        .bchip:hover{border-color:var(--accent);color:var(--accent)}
        .bchip.on{background:var(--accent);border-color:var(--accent);color:#fff}
        .bchip.more{border-style:dashed;color:var(--muted)}
        .chip-row{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:16px}
        .chip{display:inline-flex;align-items:center;gap:6px;padding:7px 11px;border:1px solid var(--line);background:#fff;border-radius:9px;color:var(--ink-2);font-size:12px;font-weight:600;cursor:pointer;transition:all .15s}
        .chip:hover{border-color:var(--accent);color:var(--accent);background:var(--accent-soft)}
        .chip-more{background:var(--paper);color:var(--muted)}
        .expanded-links{display:grid;gap:6px;margin:-4px 0 16px;padding:10px;background:var(--paper);border-radius:12px;max-height:220px;overflow-y:auto;animation:cardIn .25s ease both}
        .expanded-link{display:flex;justify-content:space-between;gap:10px;padding:9px 11px;background:#fff;border:1px solid var(--line-2);border-radius:8px;font-size:12px;font-weight:600;color:var(--ink-2)}
        .expanded-link:hover{border-color:var(--accent);color:var(--accent)}
        .no-links{margin:0 0 14px}

        .card-actions{display:grid;gap:10px}
        .brand-card{padding:22px}
        .brand-grid-equal{align-items:stretch}
        .brand-grid-equal .brand-card{display:flex;flex-direction:column}
        .brand-grid-equal .brand-card .card-actions{margin-top:auto}
        .brand-card .chip-row,.brand-card .link-groups,.brand-card .expanded-links{flex:1 1 auto;align-content:flex-start}
        .brand-card .no-links{flex:1 1 auto;margin:0 0 16px}
        .brand-card{height:100%}
        .brand-card .chip-row{gap:8px;margin-bottom:18px}
        .brand-card .chip{max-width:100%;min-width:0;padding:6px 12px;border-radius:999px;border-color:transparent;background:var(--paper);color:var(--ink-2)}
        .brand-card .chip:hover{border-color:var(--accent);background:var(--accent-soft);color:var(--accent)}
        .brand-card .chip-more{background:#fff;border:1px dashed var(--line);color:var(--muted)}
        .view-btn{display:flex;align-items:center;justify-content:center;gap:8px;width:100%;padding:11px 14px;border:1px solid var(--accent);background:#fff;color:var(--accent);border-radius:10px;font-weight:600;font-size:14px;cursor:pointer;transition:all .15s}
        .view-btn:hover{background:var(--accent);color:#fff;box-shadow:0 8px 16px -8px rgba(208,26,38,.6)}
        .products-link{border:0;background:transparent;color:var(--muted);font-size:12px;font-weight:600;cursor:pointer;padding:2px;text-align:center}
        .products-link:hover{color:var(--accent)}

        /* recently added */
        .recent-strip{display:flex;align-items:center;gap:20px;margin-top:26px;padding:16px 20px;background:#fff;border:1px solid var(--line);border-radius:16px;box-shadow:var(--shadow-sm)}
        .recent-title{display:flex;align-items:center;gap:12px;flex-shrink:0}
        .recent-icon{width:42px;height:42px;display:grid;place-items:center;border-radius:50%;background:var(--accent-soft);color:var(--accent);font-size:18px}
        .recent-title strong{display:block;font:700 16px 'Plus Jakarta Sans',sans-serif}
        .recent-title p{margin:2px 0 0;font-size:12px;color:var(--muted)}
        .recent-list{flex:1;display:flex;align-items:center;justify-content:space-around;gap:8px;padding:6px 12px;background:var(--paper);border-radius:12px;overflow-x:auto}
        .recent-item{position:relative;border:0;background:transparent;padding:10px 22px 10px 12px;cursor:pointer;border-radius:8px;white-space:nowrap}
        .recent-item:hover{background:#fff;box-shadow:var(--shadow-sm)}
        .recent-name{font:700 15px 'Plus Jakarta Sans',sans-serif;color:var(--ink-2)}
        .new-badge{position:absolute;top:0;right:0;background:var(--accent-soft);color:var(--accent);font-size:10px;font-weight:700;border-radius:999px;padding:2px 7px}
        .explore-btn{flex-shrink:0;border:1px solid var(--accent);background:#fff;color:var(--accent);padding:10px 18px;border-radius:10px;font-weight:600;cursor:pointer;transition:all .15s}
        .explore-btn:hover{background:var(--accent);color:#fff}

        .muted{color:var(--muted);font-size:13px}
        .empty-state,.error-state,.loading-state{text-align:center;padding:42px 20px;border:1px dashed #d0d5dd;border-radius:14px;color:var(--muted);background:#fff;line-height:1.7}
        .error-state{color:#b42318;border-color:#fecdca;background:#fffbfa}
        .skeleton-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px}
        .skeleton{height:190px;border-radius:16px;background:linear-gradient(90deg,#eceef3 25%,#f6f7fb 50%,#eceef3 75%);background-size:200% 100%;animation:shimmer 1.3s infinite}
        @keyframes shimmer{to{background-position:-200% 0}}

        .footer{background:var(--ink);color:#d0d5dd;padding:32px 0;margin-top:30px}
        .app-shell.sticky-foot{display:flex;flex-direction:column;min-height:100vh}
        .app-shell.sticky-foot>.footer{margin-top:auto}
        .app-shell.sticky-foot>:has(+ .footer){margin-bottom:30px}
        .footer-inner{display:flex;justify-content:space-between;gap:18px;flex-wrap:wrap;font-size:12px}
        .footer strong{color:#fff;font:800 18px 'Plus Jakarta Sans',sans-serif}

        @media(max-width:1000px){
          .product-grid{grid-template-columns:repeat(3,minmax(0,1fr))}
          .brand-grid,.skeleton-grid{grid-template-columns:repeat(2,minmax(0,1fr))}
          .hero-inner{grid-template-columns:1fr .7fr;gap:20px}
          .stat-grid{grid-template-columns:repeat(2,auto)}
          .hero-collage{min-height:380px}
          .toolbar{grid-template-columns:repeat(2,minmax(0,1fr))}
          .recent-strip{flex-wrap:wrap}
          .recent-list{order:3;flex-basis:100%}
        }
        @media(max-width:650px){
          .navbar{padding:14px 5%;flex-wrap:wrap;gap:12px}
          .nav-links{order:3;width:100%;overflow-x:auto}
          .nav-btn{padding:9px 12px;white-space:nowrap}
          .nav-cta{margin-left:auto;padding:10px 12px}
          .hero{padding:44px 0}
          .hero-inner{grid-template-columns:1fr}
          .hero-art{min-height:230px}
          .hero{padding:26px 0 34px}
          h1{font-size:34px;margin-bottom:12px}
          .hero-copy{line-height:1.6}
          .hero-search{margin-top:16px}
          .hero-search input{font-size:16px}
          .hero-search button{padding:11px 14px}
          .hero-actions{flex-wrap:nowrap;gap:10px;margin-top:16px}
          .hero-actions .primary-btn,.hero-actions .secondary-btn{flex:1;padding:12px 8px;font-size:14px;text-align:center}
          .stat-grid{grid-template-columns:repeat(3,1fr);gap:8px;margin-top:22px}
          .stat-item{padding-left:10px}
          .stat-item strong{font-size:19px}
          .stat-item span{font-size:11px}
          .stat-item:nth-child(4){display:none}
          .hero-collage{min-height:300px;max-width:300px;width:100%;margin:6px auto 0}
          h1{letter-spacing:-1.4px}
          .hero-copy{font-size:15px}
          .section{padding:36px 0}
          .section-heading{align-items:start}
          .toolbar{grid-template-columns:1fr 1fr}
          .toolbar input[type="search"]{grid-column:1/-1}
          .product-grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:11px}
          .product-image{height:auto;aspect-ratio:2/3}
          .product-brand{min-height:40px;margin-bottom:8px}
          .logo-tile.lg{height:38px;max-width:130px}
          .brand-text{font-size:14px;letter-spacing:1.4px}
          .product-info{padding:12px}
          .product-info h3{font-size:13px}
          .brand-grid,.skeleton-grid{grid-template-columns:1fr}
          .brand-toolbar select{flex:1 1 140px}
          .recent-strip{padding:14px}
          .explore-btn{width:100%}
        }
        @media(prefers-reduced-motion:reduce){
          *{animation:none!important;transition:none!important}
        }
      `}</style>

      {brands.length > 0 && (
        <div className="brand-marquee" aria-label="Brands with active sales">
          <div
            className="marquee-track"
            style={{ animationDuration: `${Math.max(24, brands.length * 3)}s` }}
          >
            {[0, 1].map((copy) => (
              <div className="marquee-group" key={copy} aria-hidden={copy === 1}>
                <span className="marquee-label">Active sales</span>
                {brands.map((brand, i) => {
                  const name = getBrandName(brand);
                  return (
                    <button
                      key={`${name}-${i}`}
                      type="button"
                      className="marquee-item"
                      tabIndex={copy === 1 ? -1 : 0}
                      onClick={() => {
                        pickRecentBrand(name);
                        setPage("brands");
                      }}
                    >
                      {name}
                    </button>
                  );
                })}
              </div>
            ))}
          </div>
        </div>
      )}


      <header className="navbar has-cats">
        <a
          href="#home"
          className="logo"
          onClick={(event) => {
            event.preventDefault();
            setPage("home");
          }}
        >
          <img src="/saleradar-logo.png" alt="SaleRadar" style={{ display: "block", height: 44, width: "auto" }} />
        </a>

        <form
          className="nav-search"
          role="search"
          onSubmit={(event) => {
            event.preventDefault();
            setSearch(navSearch.trim());
            setSelectedBrand("All");
            setPage("deals");
            window.scrollTo({ top: 0 });
          }}
        >
          <input
            type="search"
            value={navSearch}
            onChange={(event) => setNavSearch(event.target.value)}
            placeholder="Search shirts, kurta, brand…"
            aria-label="Search sale products"
          />
          <button type="submit" aria-label="Search">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
              <circle cx="11" cy="11" r="7" />
              <path d="M20 20l-3.5-3.5" />
            </svg>
          </button>
        </form>

        <nav className="nav-links" aria-label="Main navigation">
          <button
            className={`nav-btn ${page === "home" ? "active" : ""}`}
            onClick={() => setPage("home")}
          >
            Home
          </button>
          <button
            className={`nav-btn ${page === "deals" ? "active" : ""}`}
            onClick={() => {
              setSelectedBrand("All");
              setWishlistOnly(false);
              setPage("deals");
            }}
          >
            Sale Products
          </button>
          <button
            className={`nav-btn ${page === "brands" ? "active" : ""}`}
            onClick={() => setPage("brands")}
          >
            Live Sale Brands
          </button>
        </nav>

        <div className="nav-actions">
          <button className="nav-cta" onClick={() => setPage("brands")}>
            Explore sales ↗
          </button>
          <button
            type="button"
            className={`nav-wish nav-wish-d ${page === "wishlist" ? "on" : ""}`}
            aria-label={`Wishlist (${wishlist.length})`}
            onClick={openWishlist}
          >
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1-1.1a5.5 5.5 0 0 0-7.8 7.8l1 1.1L12 21.2l7.8-7.7 1-1.1a5.5 5.5 0 0 0 0-7.8z" /></svg>
            <span className="nav-wish-t">Saved</span>
            {wishlist.length > 0 && <span className="nav-wish-n">{wishlist.length}</span>}
          </button>
        </div>

        <button
            type="button"
            className={`nav-wish nav-wish-m ${page === "wishlist" ? "on" : ""}`}
            aria-label={`Wishlist (${wishlist.length})`}
            onClick={openWishlist}
          >
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1-1.1a5.5 5.5 0 0 0-7.8 7.8l1 1.1L12 21.2l7.8-7.7 1-1.1a5.5 5.5 0 0 0 0-7.8z" /></svg>
            {wishlist.length > 0 && <span className="nav-wish-n">{wishlist.length}</span>}
          </button>

        <button
          type="button"
          className="nav-burger"
          aria-label={navOpen ? "Close menu" : "Open menu"}
          aria-expanded={navOpen}
          onClick={() => setNavOpen((open) => !open)}
        >
          <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
            {navOpen ? <path d="M5 5l14 14M19 5L5 19" /> : <path d="M4 7h16M4 12h16M4 17h16" />}
          </svg>
        </button>

        {navOpen && (
          <MobileNav
            tree={menuTree}
            onClose={() => setNavOpen(false)}
            onGo={(target) => {
              setPage(target);
              setNavOpen(false);
            }}
            onSelect={(nextGender, nextCategory, nextType) => {
              setGender(nextGender);
              setCategory(nextCategory);
              setRtwType(nextType);
              setSelectedBrand("All");
              savedScrollRef.current = 0;
              setWishlistOnly(false);
              setPage("deals");
              setNavOpen(false);
            }}
          />
        )}
        <NavCategories
          tree={menuTree}
          onOpenGrid={() => setGridOpen(true)}
          active={page === "deals" ? gender : null}
          page={page}
          onGo={(target) => {
            setPage(target);
            window.scrollTo({ top: 0 });
          }}
          onSelect={(nextGender, nextCategory, nextType) => {
            setGender(nextGender);
            setCategory(nextCategory);
            setRtwType(nextType);
            setSelectedBrand("All");
            savedScrollRef.current = 0;
            setWishlistOnly(false);
            setPage("deals");
            window.scrollTo({ top: 0 });
          }}
        />
      </header>

      {gridOpen && (
        <MobileCategories
          tree={menuTree}
          api={API_BASE}
          gender={gender}
          onClose={() => setGridOpen(false)}
          onSelect={(nextGender, nextCategory, nextType) => {
            setGender(nextGender);
            setCategory(nextCategory);
            setRtwType(nextType);
            setSelectedBrand("All");
            savedScrollRef.current = 0;
            setWishlistOnly(false);
            setPage("deals");
            setGridOpen(false);
            window.scrollTo({ top: 0 });
          }}
        />
      )}

      {/* ============================ HOME ============================ */}
      <SplashLoader loading={!bootDone && (import.meta.env.DEV || !skipSplash)} onDone={markSplashSeen} />

      {page === "home" && (
        <>
          <section className="hero">
            <div className="container hero-inner">
              <div>
                <h1>Every Brand's Sale.<br /><em>One Platform.</em></h1>
                <p className="hero-copy">
                  Live discounts from Pakistan's top fashion brands, tracked
                  in one place and refreshed every day.
                </p>

                <form
                  className="hero-search"
                  onSubmit={(event) => {
                    event.preventDefault();
                    setSearch(heroSearch.trim());
                    setSelectedBrand("All");
                    setPage("deals");
                    window.scrollTo({ top: 0, behavior: "smooth" });
                  }}
                >
                  <input
                    type="text"
                    value={heroSearch}
                    onChange={(event) => setHeroSearch(event.target.value)}
                    placeholder="Search shirts, kurta, brand..."
                    aria-label="Search sale products"
                  />
                  <button type="submit">Search</button>
                </form>
                <div className="hero-actions">
                  <button className="primary-btn" onClick={() => goToProducts()}>
                    Browse sale products
                  </button>
                  <button
                    className="secondary-btn"
                    onClick={() => setPage("brands")}
                  >
                    Explore brands
                  </button>
                </div>
                <div className="stat-grid">
                  <div className="stat-item">
                    <strong>{loadingProducts ? "—" : summary.total_products.toLocaleString("en-US")}</strong>
                    <span>Deals tracked</span>
                  </div>
                  <div className="stat-item">
                    <strong>{loadingBrands ? "—" : brands.length}</strong>
                    <span>Brands</span>
                  </div>
                  <div className="stat-item">
                    <strong>{maxDiscount ? `${maxDiscount}%` : "—"}</strong>
                    <span>Biggest discount</span>
                  </div>
                  </div>
              </div>

              {heroDeals.length > 0 ? (
                <div className="hero-collage">
                  {heroDeals.map((deal, i) => (
                    <a
                      key={deal.product_url || i}
                      className={`collage-card c${i}`}
                      href={deal.product_url}
                      target="_blank"
                      rel="noreferrer"
                      aria-label={`${deal.title} - ${deal.brand}`}
                    >
                      <img
                        src={deal.image_url}
                        alt={deal.title}
                        loading={i === 0 ? "eager" : "lazy"}
                      />
                      <span className="collage-badge">{getDiscount(deal)}% OFF</span>
                      <span className="collage-meta">
                        <b>{deal.brand}</b>
                        <em>{formatPrice(deal.price)}</em>
                      </span>
                    </a>
                  ))}
                </div>
              ) : loadingProducts ? (
                <div className="hero-art" aria-hidden="true" />
              ) : (
                <div className="hero-art" aria-hidden="true">
                  <div className="sale-orb">
                    <div>
                      <span>THE SALE EDIT</span>
                      <strong>SALE</strong>
                      <span>FIND YOUR DEAL</span>
                    </div>
                  </div>
                  <div className="float-tag tag-one">✦ Fresh finds</div>
                  <div className="float-tag tag-two">↓ Better prices</div>
                </div>
              )}
            </div>
          </section>

          {[
            { key: "women", title: "Top sale products for Women", items: topWomen },
            { key: "men", title: "Top sale products for Men", items: topMen },
          ].map((group) => (
            <section className="section" key={group.key}>
              <div className="container">
                <div className="section-heading">
                  <div>
                    <h2>{group.title}</h2>
                    <p>Biggest discounts available right now.</p>
                  </div>
                  <button className="text-btn" onClick={() => goToProducts()}>
                    View all →
                  </button>
                </div>

                {loadingTop ? (
                  <div className="loading-state">Loading sale products…</div>
                ) : group.items.length === 0 ? (
                  <div className="empty-state">No sale products found.</div>
                ) : (
                  <div className="product-grid">
                    {group.items.map((product, index) => (
                      <ProductCard
                        key={`${product.brand}-${product.id ?? index}`}
                        product={product}
                        domain={brandDomains[String(product.brand || "").toLowerCase()]}
                        saved={wishlist.includes(productKey(product))}
                        onToggleSave={() => toggleWishlist(productKey(product))}
                      />
                    ))}
                  </div>
                )}
              </div>
            </section>
          ))}

          <section className="section alt">
            <div className="container">
              <div className="section-heading">
                <div>
                  <h2>Brands on our radar</h2>
                  <p>Brands with live sales right now.</p>
                </div>
                <button className="text-btn" onClick={() => setPage("brands")}>
                  All brands →
                </button>
              </div>

              {loadingBrands ? (
                <div className="skeleton-grid">
                  <div className="skeleton" />
                  <div className="skeleton" />
                  <div className="skeleton" />
                </div>
              ) : brandError ? (
                <div className="error-state">{brandError}</div>
              ) : brands.length === 0 ? (
                <div className="empty-state">
                  No sale brands found. Check discovered_sales.json and the API.
                </div>
              ) : (
                <div className="brand-grid brand-grid-equal">
                  {brands.slice(0, 3).map((brand, index) => (
                    <BrandCard
                      key={`${getBrandName(brand)}-${index}`}
                      brand={brand}
                      index={index}
                      productCount={
                        productCountByBrand[getBrandName(brand).toLowerCase()] || 0
                      }
                      catalogLoading={loadingProducts}
                      maxDiscount={maxDiscountByBrand[getBrandName(brand).toLowerCase()]}
                      onViewProducts={goToProducts}
                      domain={brandDomains[getBrandName(brand).toLowerCase()]}
                    />
                  ))}
                </div>
              )}
            </div>
          </section>
        </>
      )}

      {/* ============================ DEALS ============================ */}
      {page === "deals" && (
        <main className="section">
          <div className="container container-wide">
            <CatHeader
              title={rtwType !== "All" ? rtwType : category !== "All" ? category : gender !== "All" ? gender : "All Sale"}
              count={displayedTotal}
              onBack={() => setGridOpen(true)}
            />

            <div className="section-heading">
              <div>
                <h2>Sale products</h2>
                <p>Search, filter and compare available discounted products.</p>
              </div>
            </div>

            <Crumbs
              tree={menuTree}
              gender={gender}
              category={category}
              rtwType={rtwType}
              onSelect={(nextGender, nextCategory, nextType) => {
                setGender(nextGender);
                setCategory(nextCategory);
                setRtwType(nextType);
                window.scrollTo({ top: 0 });
              }}
            />

            <CategoryStrip
              tree={menuTree}
              api={API_BASE}
              gender={gender}
              category={category}
              onSelect={(nextGender, nextCategory, nextType) => {
                setGender(nextGender);
                setCategory(nextCategory);
                setRtwType(nextType);
                window.scrollTo({ top: 0 });
              }}
            />

            <CategoryBar
              tree={menuTree}
              gender={gender}
              category={category}
              rtwType={rtwType}
              onSelect={(nextGender, nextCategory, nextType) => {
                setGender(nextGender);
                setCategory(nextCategory);
                setRtwType(nextType);
                window.scrollTo({ top: 0 });
              }}
            />

            <div className="deals-layout">
              <aside className="menu-side">
                <div className="side-title">Filter</div>
                <SidebarCategory
                  tree={menuTree}
                  gender={gender}
                  category={category}
                  rtwType={rtwType}
                  onSelect={(nextGender, nextCategory, nextType) => {
                    setGender(nextGender);
                    setCategory(nextCategory);
                    setRtwType(nextType);
                  }}
                />
                <div className="side-filters">
            <FilterSection title="Brand">
            <BrandChips
              brands={productBrands.filter((item) => item !== "All")}
              value={selectedBrand}
              onChange={setSelectedBrand}
            />
            </FilterSection>

            <FilterSection title="Size">
            <BrandChips
              brands={sizeChipsFor(gender, category)}
              value={selectedSizes}
              onChange={setSelectedSizes}
              allLabel="All sizes"
              label={isShoeCategory(category) ? "Filter by shoe size (EU)" : "Filter by size"}
              limit={40}
            />
            </FilterSection>

            <FilterSection title="Price">
            <div className="price-filters">
              <label>
                Minimum price (PKR)
                <input
                  type="number"
                  min="0"
                  placeholder="e.g. 1000"
                  value={minPrice}
                  onChange={(event) => setMinPrice(event.target.value)}
                />
              </label>

              <label>
                Maximum price (PKR)
                <input
                  type="number"
                  min="0"
                  placeholder="e.g. 5000"
                  value={maxPrice}
                  onChange={(event) => setMaxPrice(event.target.value)}
                />
              </label>
            </div>
            </FilterSection>

            <button className="reset-btn" onClick={resetFilters}>
              Reset all filters
            </button>
                </div>
              </aside>
              <div className="deals-main">
            <div className="toolbar">
              <input
                type="search"
                placeholder="Search products or brands…"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                aria-label="Search products"
              />

            </div>

            <MobileFilterBar
              onReset={() => {
                setSelectedBrand("All");
                setSelectedSizes("All");
                setMinPrice("");
                setMaxPrice("");
              }}
              chips={[
                { key: "brand", label: selectedBrand !== "All" ? `Brand · ${selectedBrand.split(",").length}` : "Brand", active: selectedBrand !== "All" },
                { key: "size", label: selectedSizes !== "All" ? `Size · ${selectedSizes.split(",").length}` : "Size", active: selectedSizes !== "All" },
                { key: "price", label: "Price", active: minPrice !== "" || maxPrice !== "" },
              ]}
              sheets={{
                brand: (
                  <BrandChips
                    brands={productBrands.filter((item) => item !== "All")}
                    value={selectedBrand}
                    onChange={setSelectedBrand}
                    limit={60}
                  />
                ),
                size: (
                  <BrandChips
                    brands={sizeChipsFor(gender, category)}
                    value={selectedSizes}
                    onChange={setSelectedSizes}
                    allLabel="All sizes"
                    label={isShoeCategory(category) ? "Filter by shoe size (EU)" : "Filter by size"}
                    limit={60}
                  />
                ),
                price: (
                  <div className="price-filters">
                    <label>
                      Minimum price (PKR)
                      <input type="number" min="0" placeholder="e.g. 1000" value={minPrice} onChange={(event) => setMinPrice(event.target.value)} />
                    </label>
                    <label>
                      Maximum price (PKR)
                      <input type="number" min="0" placeholder="e.g. 5000" value={maxPrice} onChange={(event) => setMaxPrice(event.target.value)} />
                    </label>
                  </div>
                ),
              }}
            />

            <div className="mbar">
              <div className="mbar-row">
                <button
                  type="button"
                  className={`mbar-btn ${filtersOpen ? "on" : ""}`}
                  aria-expanded={filtersOpen}
                  onClick={() => setFiltersOpen((open) => !open)}
                >
                  ⚙ Filters{mobileActiveChips().length ? ` · ${mobileActiveChips().length}` : ""}
                </button>
                {mobileActiveChips().map((chip) => (
                  <button key={chip.key} type="button" className="mbar-chip" onClick={chip.remove} aria-label={`Remove ${chip.label}`}>
                    {chip.label} ✕
                  </button>
                ))}
              </div>
            </div>

            <div className={`side-filters mobile-filters${filtersOpen ? " open" : ""}`}>
            <BrandChips
              brands={productBrands.filter((item) => item !== "All")}
              value={selectedBrand}
              onChange={setSelectedBrand}
            />

            <BrandChips
              brands={sizeChipsFor(gender, category)}
              value={selectedSizes}
              onChange={setSelectedSizes}
              allLabel="All sizes"
              label={isShoeCategory(category) ? "Filter by shoe size (EU)" : "Filter by size"}
              limit={40}
            />

            <div className="price-filters">
              <label>
                Minimum price (PKR)
                <input
                  type="number"
                  min="0"
                  placeholder="e.g. 1000"
                  value={minPrice}
                  onChange={(event) => setMinPrice(event.target.value)}
                />
              </label>

              <label>
                Maximum price (PKR)
                <input
                  type="number"
                  min="0"
                  placeholder="e.g. 5000"
                  value={maxPrice}
                  onChange={(event) => setMaxPrice(event.target.value)}
                />
              </label>
            </div>

            <button className="reset-btn" onClick={resetFilters}>
              Reset all filters
            </button>
                </div>


            {minPrice !== "" &&
              maxPrice !== "" &&
              Number(minPrice) > Number(maxPrice) && (
                <div className="error-state" style={{ marginTop: 20 }}>
                  Minimum price maximum price se zyada nahi ho sakti.
                </div>
              )}

            {!listLoading && !listError && (
              <div className="results-bar">
                <p className="count">
                  Showing {displayedProducts.length} of {displayedTotal} product
                  {displayedTotal === 1 ? "" : "s"}
                </p>

                <div className="results-actions">
                  <select
                    className="sort-select"
                    value={sort}
                    onChange={(event) => setSort(event.target.value)}
                    aria-label="Sort products"
                  >
                    <option value="discount-desc">Biggest discount</option>
                    <option value="price-asc">Price: low to high</option>
                    <option value="price-desc">Price: high to low</option>
                  </select>

                </div>
              </div>
            )}

            {(wishlistOnly ? wishLoading : listLoading) ? (
              wishlistOnly ? (
                <WishlistLoader />
              ) : (
                <div className="loading-state" style={{ marginTop: 20 }}>
                  Loading products…
                </div>
              )
            ) : (wishlistOnly ? wishError : listError) ? (
              <div className="error-state" style={{ marginTop: 20 }}>
                {wishlistOnly ? wishError : listError}
              </div>
            ) : priceRangeInvalid ? null : displayedProducts.length === 0 ? (
              <div className="empty-state" style={{ marginTop: 20 }}>
                {wishlistOnly
                  ? "Wishlist abhi khali hai. Kisi product par heart dabao."
                  : "No products match these filters. Try changing gender, category, brand or price range."}
              </div>
            ) : (
              <>
                {wishlistOnly && (
                  <WishlistBrands
                    products={displayedProducts}
                    apiBase={API_BASE}
                    renderCard={(product, index) => (
                      <ProductCard
                        key={`${product.brand}-${product.id ?? index}`}
                        product={product}
                        domain={brandDomains[String(product.brand || "").toLowerCase()]}
                        saved={wishlist.includes(productKey(product))}
                        onToggleSave={() => toggleWishlist(productKey(product))}
                      />
                    )}
                  />
                )}
                <div className={wishlistOnly ? "product-grid wishlist-empty-grid" : "product-grid"}>
                  {(wishlistOnly ? [] : displayedProducts).map((product, index) => (
                    <ProductCard
                      key={`${product.brand}-${product.id ?? index}`}
                      product={product}
                      domain={brandDomains[String(product.brand || "").toLowerCase()]}
                      saved={wishlist.includes(productKey(product))}
                      onToggleSave={() => toggleWishlist(productKey(product))}
                    />
                  ))}
                </div>

                {hasMore && (
                  <div ref={sentinelRef} className="load-more-wrap">
                    <button
                      type="button"
                      className="load-more-btn"
                      onClick={loadMore}
                      disabled={listLoadingMore}
                    >
                      {listLoadingMore
                        ? "Loading…"
                        : `Load more (${listTotal - listItems.length} remaining)`}
                    </button>
                  </div>
                )}
              </>
            )}
            </div>
            </div>
          </div>
        </main>
      )}

      {/* ============================ WISHLIST ============================ */}
      {page === "wishlist" && (
        <main className="section">
          <div className="container container-wide">
            <div className="section-heading">
              <div>
                <h2>Wishlist{wishlist.length > 0 ? ` (${wishlist.length})` : ""}</h2>
                <p>Saved products from every brand, in one place.</p>
              </div>
              <button type="button" className="text-btn" onClick={openWishlist}>
                ← Back
              </button>
            </div>

            {!wishLoading && !wishError && displayedProducts.length > 0 && (
              <div className="results-bar">
                <p className="count">
                  {displayedProducts.length} saved product{displayedProducts.length === 1 ? "" : "s"}
                </p>
                <div className="results-actions">
                  <select
                    className="sort-select"
                    value={wishSort}
                    onChange={(event) => setWishSort(event.target.value)}
                    aria-label="Sort wishlist"
                  >
                    <option value="discount-desc">Biggest discount</option>
                    <option value="price-asc">Price: low to high</option>
                    <option value="price-desc">Price: high to low</option>
                  </select>
                </div>
              </div>
            )}

            {wishLoading ? (
              <WishlistLoader />
            ) : wishError ? (
              <div className="error-state" style={{ marginTop: 20 }}>
                {wishError}
              </div>
            ) : displayedProducts.length === 0 ? (
              <div className="empty-state" style={{ marginTop: 20 }}>
                <p>Wishlist abhi khali hai. Kisi product par heart dabao.</p>
                <button type="button" className="text-btn" onClick={() => setPage("deals")}>
                  Browse sale products
                </button>
              </div>
            ) : (
              <WishlistBrands
                products={displayedProducts}
                apiBase={API_BASE}
                renderCard={(product, index) => (
                  <ProductCard
                    key={`${product.brand}-${product.id ?? index}`}
                    product={product}
                    domain={brandDomains[String(product.brand || "").toLowerCase()]}
                    saved={wishlist.includes(productKey(product))}
                    onToggleSave={() => toggleWishlist(productKey(product))}
                  />
                )}
              />
            )}
          </div>
        </main>
      )}

      {/* ============================ BRANDS ============================ */}
      {page === "brands" && (
        <main className="section">
          <div className="container">
            <div className="section-heading">
              <div>
                <h2>Live sale brands</h2>
                <p>
                  Brands with live sales right now. Tap a brand to see
                  its sale products.
                </p>
              </div>
            </div>

            <div className="brand-toolbar">
              <div className="search-wrap">
                <input
                  type="search"
                  placeholder="Search brands…"
                  value={brandSearch}
                  onChange={(event) => setBrandSearch(event.target.value)}
                  aria-label="Search brands"
                />
              </div>

              <select
                value={brandSort}
                onChange={(event) => setBrandSort(event.target.value)}
                aria-label="Sort brands"
              >
                <option value="products-desc">Most products</option>
                <option value="discount-desc">Biggest discount</option>
                <option value="name-asc">Name: A to Z</option>
              </select>
            </div>

            {loadingBrands ? (
              <div className="skeleton-grid">
                {[0, 1, 2, 3, 4, 5].map((n) => (
                  <div className="skeleton" key={n} />
                ))}
              </div>
            ) : brandError ? (
              <div className="error-state">{brandError}</div>
            ) : brands.length === 0 ? (
              <div className="empty-state">
                No brands were returned by the API. Check discovered_sales.json.
              </div>
            ) : filteredBrands.length === 0 ? (
              <div className="empty-state">
                Koi brand match nahi hua.{" "}
                <button className="text-btn" onClick={clearBrandFilters}>
                  Clear filters
                </button>
              </div>
            ) : (
              <>
                <div className="brand-grid brand-grid-equal">
                  {filteredBrands.map((brand, index) => (
                    <BrandCard
                      key={`${getBrandName(brand)}-${index}`}
                      brand={brand}
                      index={index}
                      productCount={
                        productCountByBrand[getBrandName(brand).toLowerCase()] || 0
                      }
                      catalogLoading={loadingProducts}
                      maxDiscount={maxDiscountByBrand[getBrandName(brand).toLowerCase()]}
                      onViewProducts={goToProducts}
                      domain={brandDomains[getBrandName(brand).toLowerCase()]}
                    />
                  ))}
                </div>

                {!brandFiltersActive && (
                  <RecentlyAdded brands={brands} onPick={pickRecentBrand} />
                )}
              </>
            )}
          </div>
        </main>
      )}

      <footer className="footer">
        <div className="container footer-inner">
          <div>
            <strong>SaleRadar</strong>
            <p style={{ margin: "8px 0 0" }}>
              Find the sale. Compare the price.
            </p>
          </div>
          <p style={{ margin: 0 }}>
            Prices and availability can change on brand websites.
          </p>
        </div>
      </footer>
    </div>
  );
}