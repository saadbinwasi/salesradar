
import json
import re
from pathlib import Path
from datetime import datetime, timezone

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_FILE = BASE_DIR / "sale_products.json"


def clean_url(value):
    """Convert Markdown links into plain URLs."""
    if not isinstance(value, str):
        return ""

    value = value.strip()

    match = re.fullmatch(
        r"\[([^\]]+)\]\((https?://[^)]+)\)",
        value,
    )

    if match:
        return match.group(2).strip()

    return value


def load_json(file_path):
    """Load JSON safely."""
    try:
        with file_path.open("r", encoding="utf-8") as file:
            return json.load(file)

    except (OSError, json.JSONDecodeError) as error:
        print(f"Could not read {file_path.name}: {error}")
        return {}


def get_products(data):
    """Support both list and dictionary JSON formats."""
    if isinstance(data, list):
        return data

    if isinstance(data, dict):
        products = data.get("products", [])

        if isinstance(products, list):
            return products

    return []


def normalize_product(product, source_file):
    """Normalize product fields across different brands."""
    product = product.copy()

    product["product_url"] = clean_url(
        product.get("product_url")
    )

    product["image_url"] = clean_url(
        product.get("image_url")
    )

    product["brand"] = str(
        product.get("brand") or ""
    ).strip()

    product["title"] = str(
        product.get("title") or ""
    ).strip()

    product["category"] = str(
        product.get("category") or ""
    ).strip()

    product["gender"] = str(
        product.get("gender") or ""
    ).strip()

    try:
        product["price"] = float(
            product.get("price", 0)
        )

        product["original_price"] = float(
            product.get("original_price", 0)
        )

    except (ValueError, TypeError):
        return None

    # Calculate discount consistently.
    if (
        product["price"] > 0
        and product["original_price"] > 0
    ):
        product["discount_percentage"] = round(
            (
                (
                    product["original_price"]
                    - product["price"]
                )
                / product["original_price"]
            ) * 100,
            2,
        )

    product.setdefault("currency", "PKR")
    product.setdefault("id", product["product_url"])
    product.setdefault("product_type", product["category"])

    # Infer brand from filename if missing.
    if not product["brand"]:
        product["brand"] = (
            source_file
            .replace("_products.json", "")
            .replace("_", " ")
            .title()
        )

    return product


def is_valid_sale(product):
    """Validate discounted products without requiring variant counts."""
    return (
        product is not None
        and product.get("price", 0) > 0
        and product.get("original_price", 0)
        > product.get("price", 0)
        and product.get("product_url", "").startswith("https://")
        and bool(product.get("title"))
    )


def build_catalog():
    all_products = []
    seen_products = set()

    # Read source files, not sale_products.json.
    source_files = sorted(
        file_path
        for file_path in BASE_DIR.glob("*_products.json")
        if file_path.name != OUTPUT_FILE.name
    )

    if not source_files:
        print("No *_products.json files found.")
        return

    for file_path in source_files:
        data = load_json(file_path)
        products = get_products(data)

        print(
            f"{file_path.name}: "
            f"{len(products)} products found"
        )

        valid_count = 0
        rejected_count = 0
        duplicate_count = 0

        for raw_product in products:
            if not isinstance(raw_product, dict):
                rejected_count += 1
                continue

            product = normalize_product(
                raw_product,
                file_path.name,
            )

            if not is_valid_sale(product):
                rejected_count += 1
                continue

            # Deduplicate by brand and product URL.
            key = (
                product["brand"].lower(),
                product["product_url"].lower(),
            )

            if key in seen_products:
                duplicate_count += 1
                continue

            seen_products.add(key)
            all_products.append(product)
            valid_count += 1

        print(f"  Valid products added: {valid_count}")
        print(f"  Rejected products: {rejected_count}")
        print(f"  Duplicates skipped: {duplicate_count}")

    # Cheapest products first.
    all_products.sort(
        key=lambda item: item["price"]
    )

    catalog = {
        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "total_products": len(all_products),
        "products": all_products,
    }

    OUTPUT_FILE.write_text(
        json.dumps(
            catalog,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print(f"\nCatalog saved: {OUTPUT_FILE}")
    print(f"Total valid sale products: {len(all_products)}")


if __name__ == "__main__":
    build_catalog()
