
import { useCallback, useEffect, useState } from "react";

const API_BASE = (
  import.meta.env.VITE_API_BASE_URL ||
  import.meta.env.VITE_API_URL ||
  "http://127.0.0.1:8000"
).replace(/\/$/, "");

const CATEGORIES = [
  "All",
  "Jeans",
  "T-Shirts",
  "Shirts",
  "Trousers",
  "Shorts",
];

function getProducts(data) {
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.products)) return data.products;
  if (Array.isArray(data?.items)) return data.items;
  return [];
}

function getBrandName(brand) {
  if (typeof brand === "string") return brand;
  return brand?.name || brand?.brand || "";
}

function formatPrice(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return value ?? "Price unavailable";

  return `Rs. ${number.toLocaleString("en-PK")}`;
}

function getProductPrice(product) {
  return (
    product.sale_price ??
    product.discounted_price ??
    product.discount_price ??
    product.final_price ??
    product.price ??
    null
  );
}

function getOriginalPrice(product) {
  return (
    product.original_price ??
    product.regular_price ??
    product.compare_at_price ??
    product.old_price ??
    null
  );
}

function getImage(product) {
  return (
    product.image_url ||
    product.image ||
    product.product_image ||
    product.thumbnail ||
    product.images?.[0] ||
    ""
  );
}

export default function SaleProducts({ onBack }) {
  const [products, setProducts] = useState([]);
  const [brands, setBrands] = useState([]);
  const [brand, setBrand] = useState("All");
  const [gender, setGender] = useState("All");
  const [category, setCategory] = useState("All");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const fetchBrands = useCallback(async () => {
    try {
      const response = await fetch(`${API_BASE}/api/live-sale-brands`);

      if (!response.ok) {
        throw new Error("Brands could not be loaded.");
      }

      const data = await response.json();

      const list = Array.isArray(data)
        ? data
        : data.brands || data.data || [];

      setBrands(
        [...new Set(list.map(getBrandName).filter(Boolean))].sort()
      );
    } catch (err) {
      console.error("Brand API error:", err);
    }
  }, []);

  const fetchProducts = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const params = new URLSearchParams();
      params.set("limit", "500");

      if (brand !== "All") {
        params.set("brand", brand);
      }

      if (gender !== "All") {
        params.set("gender", gender);
      }

      if (category !== "All") {
        params.set("category", category);
      }

      const response = await fetch(
        `${API_BASE}/api/sale-products?${params.toString()}`
      );

      if (!response.ok) {
        throw new Error(
          `Products API failed with status ${response.status}`
        );
      }

      const data = await response.json();
      setProducts(getProducts(data));
    } catch (err) {
      console.error("Products API error:", err);
      setError(
        "Products load nahi ho sake. Backend URL aur API check karo."
      );
      setProducts([]);
    } finally {
      setLoading(false);
    }
  }, [brand, gender, category]);

  useEffect(() => {
    fetchBrands();
  }, [fetchBrands]);

  useEffect(() => {
    fetchProducts();
  }, [fetchProducts]);

  const filteredProducts = products.filter((product) => {
    const searchableText = [
      product.title,
      product.name,
      product.brand,
      product.category,
      product.gender,
    ]
      .filter(Boolean)
      .join(" ")
      .toLowerCase();

    return searchableText.includes(search.toLowerCase().trim());
  });

  function resetFilters() {
    setBrand("All");
    setGender("All");
    setCategory("All");
    setSearch("");
  }

  return (
    <main style={styles.page}>
      <header style={styles.header}>
        <div>
          {onBack && (
            <button onClick={onBack} style={styles.backButton}>
              ← Back to Home
            </button>
          )}

          <p style={styles.eyebrow}>SALE RADAR</p>
          <h1 style={styles.heading}>Sale Products</h1>
          <p style={styles.subheading}>
            Discover discounted products from your favourite brands.
          </p>
        </div>

        <button onClick={fetchProducts} style={styles.refreshButton}>
          ↻ Refresh
        </button>
      </header>

      <section style={styles.filterPanel}>
        <input
          type="search"
          placeholder="Search products or brands..."
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          style={styles.search}
        />

        <select
          value={brand}
          onChange={(event) => setBrand(event.target.value)}
          style={styles.select}
          aria-label="Filter by brand"
        >
          <option value="All">All Brands</option>
          {brands.map((item) => (
            <option key={item} value={item}>
              {item}
            </option>
          ))}
        </select>

        <select
          value={gender}
          onChange={(event) => setGender(event.target.value)}
          style={styles.select}
          aria-label="Filter by gender"
        >
          <option value="All">All Genders</option>
          <option value="Men">Men</option>
          <option value="Women">Women</option>
          <option value="Unisex">Unisex</option>
        </select>

        <select
          value={category}
          onChange={(event) => setCategory(event.target.value)}
          style={styles.select}
          aria-label="Filter by category"
        >
          {CATEGORIES.map((item) => (
            <option key={item} value={item}>
              {item === "All" ? "All Categories" : item}
            </option>
          ))}
        </select>

        <button onClick={resetFilters} style={styles.resetButton}>
          Reset Filters
        </button>
      </section>

      <div style={styles.resultBar}>
        <span>
          {loading
            ? "Loading products..."
            : `${filteredProducts.length} product(s) found`}
        </span>
        <span style={styles.apiLabel}>Live API</span>
      </div>

      {error && (
        <div style={styles.error}>
          {error}
          <button onClick={fetchProducts} style={styles.retryButton}>
            Try again
          </button>
        </div>
      )}

      {loading ? (
        <div style={styles.message}>Loading sale products...</div>
      ) : !error && filteredProducts.length === 0 ? (
        <div style={styles.message}>
          <h3>No products found</h3>
          <p>Filters reset karke dobara check karo.</p>
          <button onClick={resetFilters} style={styles.refreshButton}>
            Show All Products
          </button>
        </div>
      ) : (
        <section style={styles.grid}>
          {filteredProducts.map((product, index) => {
            const title =
              product.title || product.name || "Untitled Product";
            const image = getImage(product);
            const price = getProductPrice(product);
            const originalPrice = getOriginalPrice(product);
            const productBrand =
              getBrandName(product.brand) || "Unknown Brand";

            const productKey =
              product.id ??
              product.product_id ??
              product.url ??
              `${productBrand}-${title}-${index}`;

            return (
              <article key={productKey} style={styles.card}>
                <div style={styles.imageWrap}>
                  {image ? (
                    <img
                      src={image}
                      alt={title}
                      loading="lazy"
                      style={styles.image}
                      onError={(event) => {
                        event.currentTarget.style.display = "none";
                      }}
                    />
                  ) : (
                    <div style={styles.noImage}>No image available</div>
                  )}

                  {product.discount_percentage != null && (
                    <span style={styles.discountBadge}>
                      {product.discount_percentage}% OFF
                    </span>
                  )}
                </div>

                <div style={styles.cardBody}>
                  <p style={styles.brand}>{productBrand}</p>
                  <h3 style={styles.productTitle}>{title}</h3>

                  {product.category && (
                    <p style={styles.category}>{product.category}</p>
                  )}

                  <div style={styles.priceRow}>
                    <strong style={styles.price}>
                      {price != null
                        ? formatPrice(price)
                        : "Price unavailable"}
                    </strong>

                    {originalPrice != null &&
                      Number(originalPrice) > Number(price) && (
                        <span style={styles.oldPrice}>
                          {formatPrice(originalPrice)}
                        </span>
                      )}
                  </div>

                  {(product.product_url ||
                    product.url ||
                    product.link) && (
                    <a
                      href={
                        product.product_url ||
                        product.url ||
                        product.link
                      }
                      target="_blank"
                      rel="noreferrer"
                      style={styles.viewButton}
                    >
                      View Deal ↗
                    </a>
                  )}
                </div>
              </article>
            );
          })}
        </section>
      )}
    </main>
  );
}

const styles = {
  page: {
    width: "100%",
    maxWidth: 1440,
    margin: "0 auto",
    padding: "32px 24px 60px",
    boxSizing: "border-box",
    color: "#172033",
    fontFamily: "Arial, sans-serif",
  },
  header: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    flexWrap: "wrap",
    gap: 20,
    marginBottom: 28,
  },
  eyebrow: {
    color: "#eb2532",
    fontWeight: 800,
    letterSpacing: 2,
    fontSize: 12,
    marginBottom: 8,
  },
  heading: {
    fontSize: "clamp(30px, 4vw, 44px)",
    margin: "0 0 10px",
    fontWeight: 800,
  },
  subheading: {
    margin: 0,
    color: "#64748b",
    lineHeight: 1.6,
  },
  backButton: {
    display: "block",
    padding: "8px 0",
    marginBottom: 10,
    border: 0,
    background: "transparent",
    color: "#eb2532",
    cursor: "pointer",
  },
  refreshButton: {
    border: 0,
    borderRadius: 9,
    background: "#172033",
    color: "#fff",
    padding: "12px 17px",
    cursor: "pointer",
    fontWeight: 700,
  },
  filterPanel: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fit, minmax(165px, 1fr))",
    gap: 12,
    padding: 18,
    border: "1px solid #e2e8f0",
    borderRadius: 14,
    background: "#f8fafc",
  },
  search: {
    width: "100%",
    minWidth: 0,
    boxSizing: "border-box",
    padding: "12px 13px",
    border: "1px solid #cbd5e1",
    borderRadius: 8,
    fontSize: 14,
    background: "#fff",
  },
  select: {
    width: "100%",
    minWidth: 0,
    padding: "12px 10px",
    border: "1px solid #cbd5e1",
    borderRadius: 8,
    background: "#fff",
    fontSize: 14,
  },
  resetButton: {
    border: "1px solid #cbd5e1",
    borderRadius: 8,
    padding: "12px",
    background: "#fff",
    cursor: "pointer",
    fontWeight: 600,
  },
  resultBar: {
    display: "flex",
    justifyContent: "space-between",
    gap: 12,
    margin: "22px 0 16px",
    color: "#64748b",
    fontSize: 14,
  },
  apiLabel: {
    color: "#15803d",
    fontWeight: 700,
  },
  grid: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fill, minmax(220px, 1fr))",
    gap: 20,
  },
  card: {
    minWidth: 0,
    overflow: "hidden",
    border: "1px solid #e2e8f0",
    borderRadius: 14,
    background: "#fff",
    boxShadow: "0 3px 12px rgba(15, 23, 42, 0.04)",
  },
  imageWrap: {
    height: 250,
    position: "relative",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    background: "#f1f5f9",
    overflow: "hidden",
  },
  image: {
    width: "100%",
    height: "100%",
    objectFit: "cover",
  },
  noImage: {
    color: "#64748b",
    fontSize: 13,
  },
  discountBadge: {
    position: "absolute",
    top: 12,
    left: 12,
    padding: "6px 9px",
    borderRadius: 6,
    background: "#dc2626",
    color: "#fff",
    fontSize: 12,
    fontWeight: 800,
  },
  cardBody: {
    padding: 15,
  },
  brand: {
    color: "#eb2532",
    fontSize: 12,
    fontWeight: 800,
    textTransform: "uppercase",
    margin: "0 0 8px",
    letterSpacing: 0.5,
  },
  productTitle: {
    fontSize: 16,
    lineHeight: 1.4,
    margin: "0 0 8px",
    minHeight: 44,
  },
  category: {
    color: "#64748b",
    fontSize: 12,
    margin: "0 0 12px",
  },
  priceRow: {
    display: "flex",
    alignItems: "center",
    flexWrap: "wrap",
    gap: 9,
    margin: "12px 0 16px",
  },
  price: {
    fontSize: 16,
    color: "#0f172a",
  },
  oldPrice: {
    color: "#94a3b8",
    textDecoration: "line-through",
    fontSize: 13,
  },
  viewButton: {
    display: "block",
    textAlign: "center",
    padding: "11px 12px",
    borderRadius: 8,
    background: "#eb2532",
    color: "#fff",
    textDecoration: "none",
    fontWeight: 700,
    fontSize: 14,
  },
  message: {
    padding: "50px 20px",
    textAlign: "center",
    color: "#64748b",
  },
  error: {
    padding: 18,
    margin: "16px 0",
    borderRadius: 10,
    background: "#fef2f2",
    color: "#b91c1c",
  },
  retryButton: {
    marginLeft: 12,
    border: "1px solid #fecaca",
    borderRadius: 7,
    background: "#fff",
    padding: "8px 12px",
    cursor: "pointer",
  },
};
