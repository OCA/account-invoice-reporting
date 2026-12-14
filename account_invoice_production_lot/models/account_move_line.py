# Copyright 2011 Domsense s.r.l. <http://www.domsense.com>
# Copyright 2013 Lorenzo Battistini <lorenzo.battistini@agilebg.com>
# Copyright 2017 Tecnativa - Vicent Cubells
# Copyright 2018 Tecnativa - Pedro M. Baeza
# Copyright 2020 Tecnativa - João Marques
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
from collections import defaultdict

from odoo import api, fields, models


class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    prod_lot_ids = fields.Many2many(
        comodel_name="stock.lot", compute="_compute_prod_lots", string="Production Lots"
    )

    @api.depends("move_line_ids")
    def _compute_prod_lots(self):
        for line in self:
            line.prod_lot_ids = line.mapped("move_line_ids.move_line_ids.lot_id")

    def _get_lot_stock_move_lines(self, picking=None):
        """Delivered stock move lines of the invoice lines, only those of the
        given picking when one is given (as when the invoice report groups the
        lines by picking, where the rows without picking give an empty one)."""
        stock_move_lines = self.mapped("move_line_ids.move_line_ids")
        if picking is not None:
            stock_move_lines = stock_move_lines.filtered(
                lambda sml: sml.picking_id in picking
            )
        return stock_move_lines

    def _get_lot_values(self, picking=None):
        """Delivered lots of the invoice line, sorted by name, with the
        delivered quantity of each one, for the invoice report."""
        lot_values = {}
        for sml in self._get_lot_stock_move_lines(picking=picking):
            if not sml.lot_id:
                continue
            values = lot_values.setdefault(
                sml.lot_id,
                {"lot": sml.lot_id, "name": sml.lot_id.name, "quantity": 0.0},
            )
            values["quantity"] += sml.quantity
        return sorted(lot_values.values(), key=lambda values: values["name"])

    def lots_grouped_by_quantity(self, picking=None):
        lot_dict = defaultdict(float)
        for sml in self._get_lot_stock_move_lines(picking=picking):
            if sml.lot_id:
                lot_dict[sml.lot_id.name] += sml.quantity
        return lot_dict
