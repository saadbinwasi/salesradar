
import pytest
from fastapi.testclient import TestClient

import backend.main as main


client = TestClient(main.app)


SAMPLE_PRODUCTS = [
    {
        "id": "101",
        "brand": "Outfitters",
        "title": "Basic T-Shirt",
        "category": "T-Shirts",
        "gender": "Men",
        "price": 1190,
        "original_price": 2490,
        "discount_percentage": 52.21,
        "available_discounted_variants": 2,
        "product_url": "https://example.com/products/101",
        "image_url": "https://example.com/images/101.jpg",
    },
    {
        "id": "102",
        "brand": "Outfitters",
        "title": "Straight Fit Jeans",
        "category": "Jeans",
        "gender": "Men",
        "price": 3490,
        "original_price": 6990,
        "discount_percentage": 50.07,
        "available_discounted_variants": 1,
        "product_url": "https://example.com/products/102",
        "image_url": "https://example.com/images/102.jpg",
    },
    {
        "id": "103",
        "brand": "Outfitters",
        "title": "Sold Out Shirt",
        "category": "Shirts",
        "gender": "Men",
        "price": 1000,
        "original_price": 2000,
        "discount_percentage": 50,
        "available_discounted_variants": 0,
        "product_url": "https://example.com/products/103",
    },
    {
        "id": "104",
        "brand": "Outfitters",
        "title": "Full Price Shirt",
        "category": "Shirts",
        "gender": "Men",
        "price": 2000,
        "original_price": 2000,
        "discount_percentage": 0,
        "available_discounted_variants": 1,
        "product_url": "https://example.com/products/104",
    },
    {
        "id": "105",
        "brand": "Sapphire",
        "title": "Women Kurti",
        "category": "Kurtis",
        "gender": "Women",
        "price": 2500,
        "original_price": 5000,
        "discount_percentage": 50,
        "available_discounted_variants": 3,
        "product_url": "https://example.com/products/105",
        "image_url": "https://example.com/images/105.jpg",
    },
]


@pytest.fixture(autouse=True)
def mock_product_catalog(monkeypatch):
    """Use predictable products instead of the real catalog."""
    monkeypatch.setattr(
        main,
        "get_all_products",
        lambda: SAMPLE_PRODUCTS,
    )


def test_health_endpoint():
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


def test_filter_by_category():
    response = client.get(
        "/api/sale-products",
        params={"gender": "Men", "category": "Jeans"},
    )

    data = response.json()

    assert response.status_code == 200
    assert data["total_products"] == 1
    assert data["products"][0]["title"] == "Straight Fit Jeans"


def test_filter_by_brand():
    response = client.get(
        "/api/sale-products",
        params={"brand": "Sapphire"},
    )

    data = response.json()

    assert response.status_code == 200
    assert data["total_products"] == 1
    assert data["products"][0]["brand"] == "Sapphire"


def test_products_sorted_by_price():
    response = client.get("/api/sale-products")

    assert response.status_code == 200

    products = response.json()["products"]
    prices = [product["price"] for product in products]

    assert prices == sorted(prices)


def test_sold_out_products_are_excluded():
    response = client.get("/api/sale-products")

    ids = [product["id"] for product in response.json()["products"]]

    assert "103" not in ids


def test_full_price_products_are_excluded():
    response = client.get("/api/sale-products")

    ids = [product["id"] for product in response.json()["products"]]

    assert "104" not in ids


def test_max_price_filter():
    response = client.get(
        "/api/sale-products",
        params={"max_price": 1500},
    )

    assert response.status_code == 200

    products = response.json()["products"]

    assert all(product["price"] <= 1500 for product in products)


def test_min_price_filter():
    response = client.get(
        "/api/sale-products",
        params={"min_price": 2000},
    )

    assert response.status_code == 200

    products = response.json()["products"]

    assert all(product["price"] >= 2000 for product in products)


def test_min_discount_filter():
    response = client.get(
        "/api/sale-products",
        params={"min_discount": 51},
    )

    assert response.status_code == 200

    products = response.json()["products"]

    assert all(
        product["discount_percentage"] >= 51
        for product in products
    )


def test_search_by_title():
    response = client.get(
        "/api/sale-products",
        params={"search": "T-Shirt"},
    )

    data = response.json()

    assert response.status_code == 200
    assert data["total_products"] == 1
    assert data["products"][0]["title"] == "Basic T-Shirt"


def test_filter_by_gender():
    response = client.get(
        "/api/sale-products",
        params={"gender": "Women"},
    )

    data = response.json()

    assert response.status_code == 200
    assert data["total_products"] == 1
    assert data["products"][0]["gender"] == "Women"


def test_product_detail():
    response = client.get("/api/sale-products/101")

    assert response.status_code == 200
    assert response.json()["id"] == "101"
    assert response.json()["title"] == "Basic T-Shirt"


def test_missing_product_returns_404():
    response = client.get("/api/sale-products/not-found")

    assert response.status_code == 404
    assert response.json()["detail"] == "Product not found"


def test_invalid_price_range_returns_400():
    response = client.get(
        "/api/sale-products",
        params={"min_price": 5000, "max_price": 1000},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "min_price cannot be greater than max_price"
    )


def test_negative_min_price_is_rejected():
    response = client.get(
        "/api/sale-products",
        params={"min_price": -100},
    )

    assert response.status_code == 422


def test_pagination_limit():
    response = client.get(
        "/api/sale-products",
        params={"limit": 1},
    )

    data = response.json()

    assert response.status_code == 200
    assert data["limit"] == 1
    assert len(data["products"]) == 1


def test_pagination_offset():
    all_response = client.get("/api/sale-products")
    offset_response = client.get(
        "/api/sale-products",
        params={"offset": 1, "limit": 1},
    )

    all_products = all_response.json()["products"]
    offset_products = offset_response.json()["products"]

    assert offset_response.status_code == 200
    assert len(offset_products) == 1
    assert offset_products[0]["id"] == all_products[1]["id"]


def test_brands_endpoint():
    response = client.get("/api/brands")

    assert response.status_code == 200
    assert response.json()["brands"] == ["Outfitters", "Sapphire"]


def test_categories_endpoint():
    response = client.get("/api/categories")

    assert response.status_code == 200

    categories = response.json()["categories"]

    assert "Jeans" in categories
    assert "T-Shirts" in categories
    assert "Kurtis" in categories
