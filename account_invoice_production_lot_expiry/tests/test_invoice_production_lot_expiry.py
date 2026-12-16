# Copyright 2026 Tecnativa - Sergio Teruel
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
from datetime import datetime

from lxml import html

from odoo.tests import tagged
from odoo.tools.misc import format_date

from odoo.addons.base.tests.common import BaseCommon


@tagged("post_install", "-at_install")
class TestInvoiceProductionLotExpiry(BaseCommon):
    def test_expiration_date_in_column(self):
        self.env.company.invoice_lot_display = "column"
        partner = self.env["res.partner"].create(
            {"name": "Test partner", "lang": "en_US"}
        )
        product = self.env["product.product"].create(
            {
                "name": "Product with expiration",
                "type": "consu",
                "is_storable": True,
                "tracking": "lot",
                "use_expiration_date": True,
                "invoice_policy": "delivery",
                "list_price": 10,
            }
        )
        lot = self.env["stock.lot"].create(
            {
                "name": "Lot 1",
                "product_id": product.id,
                "expiration_date": datetime(2030, 6, 15, 12, 0),
            }
        )
        self.env["stock.quant"]._update_available_quantity(
            product,
            self.env.ref("stock.stock_location_stock"),
            quantity=3,
            lot_id=lot,
        )
        sale = self.env["sale.order"].create(
            {
                "partner_id": partner.id,
                "order_line": [
                    (0, 0, {"product_id": product.id, "product_uom_qty": 3})
                ],
            }
        )
        sale.action_confirm()
        sale.picking_ids.button_validate()
        invoice = sale._create_invoices()
        invoice.action_post()
        content = self.env["ir.actions.report"]._render_qweb_html(
            "account.account_invoices", invoice.ids
        )[0]
        document = html.fromstring(content)
        self.assertEqual(
            " ".join(document.xpath("//th[@name='th_lot']")[0].text_content().split()),
            "Lot/Exp. Date",
        )
        self.assertEqual(
            " ".join(document.xpath("//td[@name='td_lot']")[0].text_content().split()),
            f"Lot 1 {format_date(self.env, lot.expiration_date)}",
        )
