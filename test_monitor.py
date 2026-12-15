"""Tests for monitor.parse_page - no network access needed."""

import unittest

import monitor


def section(paragraph: str) -> str:
    """Build a minimal page around the product paragraph."""
    return (
        '<h3 class="text-xl leading-tight">Węgiel Groszek 26 PREMIUM</h3>'
        '</div><div class="et_pb_text_inner">'
        f"<p>{paragraph}</p></div>"
    )


IN_STOCK = section(
    "KCAL – 26<br />Uziarnienie: 5–25<br />Luzem 1 tona – 1550"
    "<br />Worki 1 tona – 1700 zł<br />Worki, 1 sztuka 20 kg –36 zł"
)
# The next product must not leak into our result.
IN_STOCK_WITH_NEIGHBOUR = IN_STOCK + (
    '</div><div class="et_pb_text_inner"><p>25KCAL – 25<br />'
    "Luzem 1 tona – 1350 zł</p></div>"
)


class ParsePageTest(unittest.TestCase):
    def assertStatus(self, html, expected_status, expected_price):
        status, price = monitor.parse_page(html)
        self.assertEqual(status, expected_status)
        self.assertEqual(price, expected_price)

    def test_in_stock(self):
        self.assertStatus(IN_STOCK, monitor.STATUS_PRICE, 1550)

    def test_no_leak_from_neighbour_product(self):
        self.assertStatus(IN_STOCK_WITH_NEIGHBOUR, monitor.STATUS_PRICE, 1550)

    def test_price_with_zl_suffix(self):
        self.assertStatus(section("Luzem 1 tona – 1550 zł"), monitor.STATUS_PRICE, 1550)

    def test_price_with_thousands_space(self):
        self.assertStatus(section("Luzem 1 tona – 1 550 zł"), monitor.STATUS_PRICE, 1550)

    def test_hyphen_dash(self):
        self.assertStatus(section("Luzem 1 tona - 1500"), monitor.STATUS_PRICE, 1500)

    def test_html_entity_dash(self):
        self.assertStatus(
            section("Luzem 1 tona &#8211; 1499 zł"),
            monitor.STATUS_PRICE,
            1499,
        )

    def test_brak_replaces_price(self):
        self.assertStatus(
            section("KCAL – 26<br />Luzem 1 tona – brak<br />Worki 1 tona – 1700 zł"),
            monitor.STATUS_BRAK,
            None,
        )

    def test_nie_ma_replaces_price(self):
        self.assertStatus(section("KCAL – 26<br />Luzem 1 tona – nie ma"), monitor.STATUS_BRAK, None)

    def test_price_line_gone_without_brak(self):
        self.assertStatus(
            section("KCAL – 26<br />Uziarnienie: 5–25<br />Worki 1 tona – 1700 zł"),
            monitor.STATUS_UNKNOWN,
            None,
        )

    def test_product_missing_from_page(self):
        self.assertStatus("<html><body>Węgiel Groszek 25 only</body></html>", monitor.STATUS_UNKNOWN, None)

    def test_real_page_snippet(self):
        # Snippet copied from the live page (2026-12).
        html = (
            '<div class="et_pb_text_inner"><h3 class="text-xl leading-tight"'
            ' data-tsd-source="/src/components/site/PriceGrid.tsx:9:13">'
            "Węgiel Groszek 26 PREMIUM</h3></div>"
            '</div><div class="et_pb_module et_pb_text et_pb_text_2  et_pb_text_align_left et_pb_bg_layout_light">'
            '<div class="et_pb_text_inner"><p>KCAL – 26<br />Uziarnienie: 5–25'
            "<br />Luzem 1 tona – 1550<br />Worki 1 tona – 1700 zł"
            "<br />Worki, 1 sztuka 20 kg –36 zł</p></div>"
        )
        self.assertStatus(html, monitor.STATUS_PRICE, 1550)


if __name__ == "__main__":
    unittest.main()
