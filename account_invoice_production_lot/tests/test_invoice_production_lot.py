# Copyright 2011 Domsense s.r.l. <http://www.domsense.com>
# Copyright 2013 Lorenzo Battistini <lorenzo.battistini@agilebg.com>
# Copyright 2017 Tecnativa - Vicent Cubells
# Copyright 2018 Alex Comba <alex.comba@agilebg.com>
# Copyright 2020 Tecnativa - João Marques
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from lxml import html

from odoo.tests import Form
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestProdLot(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user_company = cls.env.user.company_id
        cls.partner = cls.env["res.partner"].create(
            {"name": "Test partner", "lang": "en_US"}
        )
        cls.product = cls.env["product.product"].create(
            {
                "name": "Product Test",
                "type": "consu",
                "tracking": "lot",
                "is_storable": True,
                "invoice_policy": "delivery",
                "list_price": 15,
            }
        )
        cls.product2 = cls.env["product.product"].create(
            {
                "name": "Product Test 2",
                "type": "consu",
                "tracking": "serial",
                "is_storable": True,
                "invoice_policy": "delivery",
                "list_price": 10,
            }
        )
        order_form = Form(cls.env["sale.order"])
        order_form.partner_id = cls.partner
        with order_form.order_line.new() as line_form:
            line_form.product_id = cls.product
            line_form.product_uom_qty = 4
        with order_form.order_line.new() as line_form:
            line_form.product_id = cls.product2
            line_form.product_uom_qty = 1
        cls.sale = order_form.save()
        cls.lot1 = cls.env["stock.lot"].create(
            {
                "name": "Lot 1",
                "product_id": cls.product.id,
                "company_id": cls.user_company.id,
            }
        )
        cls.lot2 = cls.env["stock.lot"].create(
            {
                "name": "Lot 2",
                "product_id": cls.product.id,
                "company_id": cls.user_company.id,
            }
        )
        cls.serial = cls.env["stock.lot"].create(
            {
                "name": "Serial 1",
                "product_id": cls.product2.id,
                "company_id": cls.user_company.id,
            }
        )
        cls.location = cls.env.ref("stock.stock_location_stock")

    def qty_on_hand(self, product, quantity, lot):
        """Update Product quantity."""
        self.env["stock.quant"]._update_available_quantity(
            product, self.location, lot_id=lot, quantity=quantity
        )

    def test_00_sale_stock_invoice_product_lot(self):
        # update quantities with their related lots
        self.qty_on_hand(self.product, 2, self.lot1)
        self.qty_on_hand(self.product, 2, self.lot2)
        self.qty_on_hand(self.product2, 1, self.serial)
        # confirm quotation
        self.sale.action_confirm()
        picking = self.sale.picking_ids[:1]
        picking.action_confirm()
        picking.action_assign()
        picking.button_validate()
        # create invoice
        invoice = self.sale._create_invoices()
        self.assertEqual(len(invoice.invoice_line_ids), 2)
        line = invoice.invoice_line_ids.filtered(
            lambda x: x.product_id.id == self.product.id
        )
        # We must have two lots
        self.assertEqual(len(line.prod_lot_ids.ids), 2)
        self.assertIn("Lot 1", line.lots_grouped_by_quantity())
        self.assertIn("Lot 2", line.lots_grouped_by_quantity())
        # check if quantity is displayed in lots_grouped_by_quantity()
        self.assertEqual(2.0, line.lots_grouped_by_quantity()["Lot 1"])

    def test_01_sale_stock_delivery_partial_invoice_product_lot(self):
        # update quantities with their related lots
        self.qty_on_hand(self.product, 3, self.lot1)
        self.qty_on_hand(self.product, 3, self.lot2)
        # confirm quotation
        self.sale.action_confirm()
        picking = self.sale.picking_ids[:1]
        picking.action_confirm()
        picking.action_assign()
        # deliver partially only one lot
        picking.move_ids[0].move_line_ids[0].write({"quantity": 2.0})
        picking.move_ids[0].move_line_ids[1].write({"quantity": 0.0})
        backorder_wizard_dict = picking.button_validate()
        backorder_wiz = Form(
            self.env[backorder_wizard_dict["res_model"]].with_context(
                **backorder_wizard_dict["context"]
            )
        ).save()
        backorder_wiz.process()
        # create invoice
        invoice = self.sale._create_invoices()
        self.assertEqual(len(invoice.invoice_line_ids), 1)
        line = invoice.invoice_line_ids
        # We must have only one lot
        self.assertEqual(len(line.prod_lot_ids.ids), 1)
        self.assertEqual(line.prod_lot_ids.id, self.lot1.id)
        self.assertIn("Lot 1", line.lots_grouped_by_quantity())
        self.assertNotIn("Lot 2", line.lots_grouped_by_quantity())
        # check if quantity is displayed in lots_grouped_by_quantity()
        self.assertEqual(2.0, line.lots_grouped_by_quantity()["Lot 1"])

    def test_02_sale_stock_delivery_partial_invoice_product_lot(self):
        # update quantities with their related lots
        self.qty_on_hand(self.product, 3, self.lot1)
        self.qty_on_hand(self.product, 3, self.lot2)
        # confirm quotation
        self.sale.action_confirm()
        picking = self.sale.picking_ids[:1]
        picking.action_confirm()
        picking.action_assign()
        # deliver partially both lots
        picking.move_ids[0].move_line_ids[0].write({"quantity": 1.0})
        picking.move_ids[0].move_line_ids[1].write({"quantity": 1.0})
        backorder_wizard_dict = picking.button_validate()
        backorder_wiz = Form(
            self.env[backorder_wizard_dict["res_model"]].with_context(
                **backorder_wizard_dict["context"]
            )
        ).save()
        backorder_wiz.process()
        # create invoice
        invoice = self.sale._create_invoices()
        self.assertEqual(len(invoice.invoice_line_ids), 1)
        line = invoice.invoice_line_ids
        # We must have two lots
        self.assertEqual(len(line.prod_lot_ids.ids), 2)
        self.assertIn(self.lot1.id, line.prod_lot_ids.ids)
        self.assertIn(self.lot2.id, line.prod_lot_ids.ids)
        self.assertIn("Lot 1", line.lots_grouped_by_quantity())
        self.assertIn("Lot 2", line.lots_grouped_by_quantity())
        # check if both quantities are displayed in lots_grouped_by_quantity()
        self.assertEqual(1.0, line.lots_grouped_by_quantity()["Lot 1"])
        self.assertNotEqual(2.0, line.lots_grouped_by_quantity()["Lot 2"])

    def test_03_invoice_two_pickings_lots_by_picking(self):
        """An invoice line delivered in two pickings gives the lots of each
        picking apart, as the invoice report grouped by picking needs."""
        self.qty_on_hand(self.product, 2, self.lot1)
        self.qty_on_hand(self.product, 2, self.lot2)
        self.sale.order_line.filtered(
            lambda line: line.product_id == self.product2
        ).unlink()
        self.sale.action_confirm()
        picking = self.sale.picking_ids
        picking.action_assign()
        # deliver the first lot only and leave the rest in a backorder
        picking.move_ids.move_line_ids.filtered(
            lambda sml: sml.lot_id == self.lot2
        ).unlink()
        backorder_wizard_dict = picking.button_validate()
        Form(
            self.env[backorder_wizard_dict["res_model"]].with_context(
                **backorder_wizard_dict["context"]
            )
        ).save().process()
        backorder = self.sale.picking_ids - picking
        backorder.action_assign()
        backorder.button_validate()
        invoice = self.sale._create_invoices()
        line = invoice.invoice_line_ids
        self.assertEqual(line.quantity, 4)
        self.assertEqual(line.lots_grouped_by_quantity(picking=picking), {"Lot 1": 2.0})
        self.assertEqual(
            line.lots_grouped_by_quantity(picking=backorder), {"Lot 2": 2.0}
        )

    def test_04_report_lots_in_column(self):
        self.env.company.invoice_lot_display = "column"
        self.qty_on_hand(self.product, 2, self.lot1)
        self.qty_on_hand(self.product, 2, self.lot2)
        self.qty_on_hand(self.product2, 1, self.serial)
        self.sale.action_confirm()
        self.sale.picking_ids.button_validate()
        invoice = self.sale._create_invoices()
        invoice.action_post()
        content = self.env["ir.actions.report"]._render_qweb_html(
            "account.account_invoices", invoice.ids
        )[0]
        document = html.fromstring(content)
        self.assertEqual(len(document.xpath("//th[@name='th_lot']")), 1)
        self.assertFalse(document.xpath("//div[@name='account_invoice_line_lot']"))
        cells = {
            " ".join(cell.text_content().split())
            for cell in document.xpath("//td[@name='td_lot']")
        }
        # Quantities only when the line has several lots, none for serials
        self.assertEqual(cells, {"Lot 1 (2.00) Lot 2 (2.00)", "Serial 1"})
