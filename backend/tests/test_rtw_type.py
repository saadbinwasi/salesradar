try:
    from backend.category_rules import rtw_type_of
except ImportError:  # pragma: no cover
    from category_rules import rtw_type_of


def p(title, brand="Sapphire", category="Ready To Wear"):
    return {"title": title, "brand": brand, "category": category}


def test_piece_counts():
    assert rtw_type_of(p("Printed Lawn 3 Piece Suit")) == "3 Piece Suits"
    assert rtw_type_of(p("Embroidered 2-Piece")) == "2 Piece Suits"
    assert rtw_type_of(p("Black Tailored Three-Piece", "Khaadi")) == "3 Piece Suits"


def test_ethnc_every_suit_is_two_piece_other_brands_plain_suit():
    assert rtw_type_of(p("EMBROIDERED SUIT (E8151/102/315)", "ETHNC")) == "2 Piece Suits"
    assert rtw_type_of(p("SOLID SUIT (E8151/102/315)", "ETHNC")) == "2 Piece Suits"
    assert rtw_type_of(p("PRINTED SUIT (E8106/102/806)", "ETHNC")) == "2 Piece Suits"
    assert rtw_type_of(p("Printed Lawn Suit", "Sapphire")) == "Suits"


def test_other_types():
    assert rtw_type_of(p("Minimal Co-Ord Set", "Generation")) == "Co-ords & Sets"
    assert rtw_type_of(p("Cotton Viscose Printed Co-Oed Set", "Gul Ahmed")) == "Co-ords & Sets"
    assert rtw_type_of(p("Cambric Kurta", "Khaadi")) == "Kurtas"
    assert rtw_type_of(p("Yarn Dyed Tunic", "Gul Ahmed")) == "Shirts & Tops"
    assert rtw_type_of(p("PRINTED KAFTAN (E8238/102/412)", "ETHNC")) == "Dresses & Frocks"
    assert rtw_type_of(p("Studio Collection Jump Suit", "Gul Ahmed")) == "Dresses & Frocks"
    assert rtw_type_of(p("Boho Bandhani Saree", "Generation")) == "Sarees"


def test_koti_cape_and_codes_go_to_other():
    assert rtw_type_of(p("Embroidered Koti", "Generation")) == "Other"
    assert rtw_type_of(p("Velvet Fur Cape", "Limelight")) == "Other"
    assert rtw_type_of(p("RAHMA - MWS6276", "Maryum & Maria")) == "Other"


def test_non_rtw_has_no_type():
    assert rtw_type_of(p("Printed Jacquard Dupatta", category="Dupatta")) is None
