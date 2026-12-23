# Copyright 2021 Camptocamp SA
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl)
from lxml import etree, html

from odoo import Command

from odoo.addons.base.tests.common import BaseCommon


class TestAccountInvoiceLineSaleLinePosition(BaseCommon):
    _test_user_groups = None

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.product = cls.env["product.product"].create(
            {"name": "Test Product", "type": "consu"}
        )
        cls.order = cls.env["sale.order"].create(
            {
                "partner_id": cls.partner.id,
                "order_line": [
                    Command.create(
                        {
                            "product_id": cls.product.id,
                            "name": cls.product.name,
                            "product_uom_qty": 4.0,
                            "price_unit": 123.0,
                            "qty_delivered": 4.0,
                        },
                    ),
                    Command.create(
                        {"name": "section", "display_type": "line_section"},
                    ),
                    Command.create(
                        {
                            "product_id": cls.product.id,
                            "name": cls.product.name,
                            "product_uom_qty": 1.0,
                            "price_unit": 0.0,
                            "qty_delivered": 1.0,
                        },
                    ),
                ],
            }
        )
        cls.order.action_confirm()
        cls.order._force_lines_to_invoice_policy_order()

    def test_invoice_position(self):
        """Check positions are retrieved from sale line."""
        self.invoice = self.order._create_invoices()
        self.assertEqual(self.invoice.invoice_line_ids[0].position_formatted, "001")
        self.assertEqual(self.invoice.invoice_line_ids[1].position_formatted, "")
        self.assertEqual(self.invoice.invoice_line_ids[2].position_formatted, "002")

    def _get_report_rows(self, invoice, report_type="pdf"):
        """Return the visible cells of every row of the lines table.

        The HTML version hides columns on small screens, that is what is checked.
        """
        content = self.env["ir.actions.report"]._render_qweb_html(
            "account.account_invoices", invoice.ids, data={"report_type": report_type}
        )[0]
        table = html.fromstring(content).xpath("//table[@name='invoice_line_table']")[0]
        return [
            row.xpath("./*[self::th or self::td][not(hasclass('d-none'))]")
            for row in table.iter("tr")
        ]

    def _assert_rows_match_header(self, rows):
        width = len(rows[0])
        for cells in rows[1:]:
            if cells[-1].get("colspan") == "99":
                continue  # full width row
            colspan = sum(int(cell.get("colspan", 1)) for cell in cells)
            text = " ".join("".join(cell.text_content() for cell in cells).split())
            self.assertEqual(colspan, width, f"Row '{text}' is not aligned")

    def test_report_columns(self):
        """Section totals stay in the amount column."""
        invoice = self.order._create_invoices()
        invoice.invoice_line_ids[0].discount = 10.0
        rows = self._get_report_rows(invoice)
        self.assertEqual(rows[0][0].text_content().strip(), "Pos")
        self.assertEqual(rows[1][0].text_content().strip(), "001")
        self._assert_rows_match_header(rows)
        self._assert_rows_match_header(self._get_report_rows(invoice, "html"))

    def test_report_columns_collapsed_prices(self):
        """Lines of a section without prices still show their position."""
        invoice = self.order._create_invoices()
        section = invoice.invoice_line_ids[1]
        self.assertEqual(section.display_type, "line_section")
        section.collapse_prices = True
        rows = self._get_report_rows(invoice)
        self._assert_rows_match_header(rows)
        self._assert_rows_match_header(self._get_report_rows(invoice, "html"))
        self.assertEqual(rows[-1][0].text_content().strip(), "002")

    def test_report_columns_collapsed_composition(self):
        """Collapsed sections stay aligned with the header."""
        invoice = self.order._create_invoices()
        invoice.invoice_line_ids[1].collapse_composition = True
        self._assert_rows_match_header(self._get_report_rows(invoice))
        self._assert_rows_match_header(self._get_report_rows(invoice, "html"))

    def test_form_position_column(self):
        """The position is a column of its own, not part of the description."""
        arch = etree.fromstring(
            self.env["account.move"].get_view(view_type="form")["arch"]
        )
        fields = arch.xpath(
            "//field[@name='invoice_line_ids']/list//field[@name='position_formatted']"
        )
        self.assertEqual([field.getparent().tag for field in fields], ["list"])
