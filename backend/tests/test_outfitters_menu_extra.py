from backend import outfitters_scraper as osc

HTML = """
<header>
  <a href="/collections/men-clearance-deals">Clearance Deals</a>
  <a href="/collections/women-new-arrivals">New Arrivals</a>
  <a href="/collections/men-shoes-sale">Shoes Sale</a>
  <a href="/collections/juniors-special-prices-new-styles-added">Juniors</a>
  <a href="/collections/women-special-prices-new-styles-added"></a>
</header>
<details>
  <summary>Mega Sale Weekend</summary>
  <a href="/collections/men-further-reduction-flat50-off">View All</a>
  <a href="/collections/men-t-shirt-sale">T-Shirt</a>
  <a href="/collections/men-last-chance-60-off-beyond">60% off &amp; Beyond</a>
</details>
"""


def test_renamed_section_and_extra_links_are_found():
    found = osc.parse_menu_sale_collections(HTML)
    men = {i["url"].rsplit("/", 1)[-1]: i["kind"] for i in found["Men"]}
    women = {i["url"].rsplit("/", 1)[-1]: i["kind"] for i in found["Women"]}

    # section ka naam badal gaya, phir bhi mila
    assert men["men-further-reduction-flat50-off"] == "view_all"
    assert men["men-last-chance-60-off-beyond"] == "last_chance"
    assert men["men-t-shirt-sale"] == "category"
    # section ke bahar ka naya sale link
    assert men["men-clearance-deals"] == "extra"
    assert women["women-special-prices-new-styles-added"] == "extra"
    # na-munasib links nahi aaye
    assert "men-shoes-sale" not in men
    assert "women-new-arrivals" not in women
    assert all("juniors" not in k for k in list(men) + list(women))
