try:
    from backend import product_images as pi
except ImportError:
    import product_images as pi

SIZES = [
    {"size": "XS", "available": True},
    {"size": "S", "available": True},
    {"size": "M", "available": True},
    {"size": "L", "available": True},
    {"size": "XL", "available": False},
]
RTW = "https://pk.sapphireonline.pk/collections/ready-to-wear/products/PRSSCHMV666S_999.html"
UNST = "https://pk.sapphireonline.pk/products/0U3PDYS26V69.html"


def test_is_sapphire_url():
    assert pi.is_sapphire_url(RTW)
    assert pi.is_sapphire_url(UNST)
    assert not pi.is_sapphire_url("https://maryumnmaria.com/products/giti-ms50504")


def test_rtw_pid_uses_size_code_and_falls_back():
    assert pi.sapphire_pid(RTW, "M", SIZES) == "PRSSCHMV666S-MDM-999"
    assert pi.sapphire_pid(RTW, "XL", SIZES) == "PRSSCHMV666S-XSM-999"
    assert pi.sapphire_pid(RTW, "", SIZES) == "PRSSCHMV666S-XSM-999"


def test_rtw_pid_none_without_usable_size():
    assert pi.sapphire_pid(RTW, "M", None) is None
    assert pi.sapphire_pid(RTW, "M", [{"size": "26", "available": True}]) is None
    assert pi.sapphire_pid(RTW, "M", [{"size": "M", "available": False}]) is None


def test_unstitched_pid_is_plain_id():
    assert pi.sapphire_pid(UNST) == "0U3PDYS26V69"


def test_sapphire_urls():
    assert pi.sapphire_add_url(UNST, "3PCCRCASV936-SML-999") == (
        "https://pk.sapphireonline.pk/on/demandware.store/Sites-Sapphire-Site/default/"
        "Cart-AddProduct?pid=3PCCRCASV936-SML-999&quantity=1"
    )
    assert pi.sapphire_cart_url(UNST).endswith("/Sites-Sapphire-Site/default/Cart-Show")
