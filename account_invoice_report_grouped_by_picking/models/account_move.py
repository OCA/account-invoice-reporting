# Copyright 2017-2024 Tecnativa - Carlos Dauden
# Copyright 2018 Tecnativa - David Vidal
# Copyright 2018-2019 Tecnativa - Pedro M. Baeza
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
from collections import defaultdict
from datetime import datetime

from odoo import api, models
from odoo.tools import float_round


class AccountMove(models.Model):
    _inherit = "account.move"

    @api.model
    def _sort_grouped_lines(self, lines_dic):
        DTF = "%Y-%m-%d %H:%M:%S"
        min_date = datetime.min
        return sorted(
            lines_dic,
            key=lambda x: (
                x["picking"]
                and (
                    min_date.strftime(DTF),
                    (x["picking"].date_done or min_date).strftime(DTF),
                    # Keep together the lines of pickings done at the same time
                    x["picking"].id,
                )
                or ("", "", 0),
                x.get("is_last_section_notes", False),
            ),
        )

    def _get_signed_quantity_done(self, invoice_line, move, sign):
        """Hook method. Usage example:
        account_invoice_report_grouped_by_picking_sale_mrp module
        """
        if move.location_id.usage == "customer":
            qty = -move.quantity * sign
        elif move.location_dest_id.usage == "customer":
            qty = move.quantity * sign
        else:
            return 0
        # move.quantity is in the move's (stock) UoM, but it is summed and
        # subtracted against the invoice line quantity, which is in the invoice
        # line UoM. Convert so both are in the same unit; otherwise the printed
        # quantity is wrong and a bogus remainder line appears when they differ.
        line_uom = invoice_line.product_uom_id
        move_uom = move.product_uom
        if qty and line_uom and move_uom and line_uom != move_uom:
            qty = move_uom._compute_quantity(qty, line_uom, round=False)
        return qty

    def _process_section_note_lines_grouped(
        self, previous_section, previous_note, lines_dic, pick_order=None
    ):
        """Processes section and note lines, grouping them by order."""
        for line in previous_section | previous_note:
            key = (pick_order, line) if pick_order else line
            lines_dic.setdefault(key, 0.0)

    def _get_grouped_by_picking_sorted_lines(self):
        """Sorts the invoice lines to be grouped by picking."""
        return self.invoice_line_ids.sorted(
            lambda ln: (-ln.sequence, ln.date, ln.move_name, -ln.id), reverse=True
        )

    @api.model
    def _prepare_grouped_line(self, picking, line, quantity, **kwargs):
        """Build one row of the grouped-by-picking report.

        Single place defining the shape of a group, so every row exposes the
        same keys no matter which branch built it.
        """
        price_field = (
            "price_total"
            if line.move_id.company_price_include == "tax_included"
            else "price_subtotal"
        )
        sections = line | line.parent_id | line.parent_id.parent_id
        return {
            "picking": picking,
            "line": line,
            "quantity": quantity,
            "amount": line.quantity and line[price_field] * quantity / line.quantity,
            # Like Odoo, sections hiding prices only print their own total
            "hide_prices": line.display_type != "line_section"
            and any(sections.mapped("collapse_prices")),
            **kwargs,
        }

    @api.model
    def _set_grouped_subtotals(self, groups):
        """Set the subtotals of each picking and of its sections, that only include
        the lines printed under that picking."""
        subtotals = defaultdict(float)
        for group in groups:
            line = group["line"]
            subtotals[group["picking"]] += group["amount"]
            for section in line.parent_id | line.parent_id.parent_id:
                subtotals[group["picking"], section] += group["amount"]
        for group in groups:
            group["picking_subtotal"] = subtotals[group["picking"]]
            group["section_subtotal"] = subtotals[group["picking"], group["line"]]
        return groups

    def lines_grouped_by_picking(self):
        """This prepares a data structure for printing the invoice report
        grouped by pickings."""
        self.ensure_one()
        if not self.journal_id.show_group_by_picking_report:
            picking_obj = self.env["stock.picking"]
            return [
                self._prepare_grouped_line(picking_obj, line, line.quantity)
                for line in self._get_move_lines_to_report()
            ]
        picking_dict = {}
        lines_dict = {}
        picking_obj = self.env["stock.picking"]
        # Determine the sign based on the move type
        # Not change sign if the credit note has been created from reverse move option
        # and it has the same pickings related than the reversed invoice instead of sale
        # order invoicing process after picking reverse transfer
        sign = (
            -1.0
            if self.move_type == "out_refund"
            and (
                not self.reversed_entry_id
                or self.reversed_entry_id.picking_ids != self.picking_ids
            )
            else 1.0
        )
        # Let's get first a correspondance between pickings and sales order
        so_dict = {p.sale_id: p for p in self.picking_ids if p.sale_id}
        # Now group by picking by direct link or via same SO as picking's one
        previous_section = previous_note = self.env["account.move.line"]
        last_section_notes = []
        sorted_lines = self._get_grouped_by_picking_sorted_lines()
        for line in sorted_lines:
            # Process section or note lines
            if line.display_type in ["line_section", "line_subsection", "line_note"]:
                if line.display_type == "line_section":
                    previous_section = line
                elif line.display_type == "line_subsection":
                    previous_section = line.parent_id | line
                else:
                    previous_note = line
                last_section_notes.append(
                    self._prepare_grouped_line(
                        picking_obj, line, 0.0, is_last_section_notes=True
                    )
                )
                continue
            # Reset sections and notes when encountering a regular line
            last_section_notes = []
            has_returned_qty = False
            remaining_qty = line.quantity
            # Process moves related to the line
            for move in line.move_line_ids:
                key = (move.picking_id, line)
                self._process_section_note_lines_grouped(
                    previous_section, previous_note, picking_dict, move.picking_id
                )
                qty = self._get_signed_quantity_done(line, move, sign)
                picking_dict[key] = picking_dict.get(key, 0.0) + qty
                remaining_qty -= qty
                if move.location_id.usage == "customer":
                    has_returned_qty = True
            # Process sale order lines without moves
            if not line.move_line_ids and line.sale_line_ids:
                for so_line in line.sale_line_ids:
                    picking = so_dict.get(so_line.order_id)
                    if picking:
                        key = (picking, line)
                        self._process_section_note_lines_grouped(
                            previous_section, previous_note, picking_dict, picking
                        )
                        qty = min(so_line.product_uom_qty, remaining_qty)
                        picking_dict[key] = picking_dict.get(key, 0.0) + qty
                        remaining_qty -= qty
            # Process lines without moves or sale orders
            elif not line.move_line_ids and not line.sale_line_ids:
                # Keep them in the same dict as their section to preserve the order
                self._process_section_note_lines_grouped(
                    previous_section, previous_note, lines_dict
                )
                lines_dict[line] = line.quantity
                remaining_qty = 0.0
            # To avoid to print duplicate lines because the invoice is a refund
            # without returned goods to refund.
            remaining_qty = float_round(
                remaining_qty,
                precision_rounding=line.product_id.uom_id.rounding or 0.01,
            )
            if (
                self.move_type == "out_refund"
                and not has_returned_qty
                and remaining_qty
                and line.product_id.type != "service"
                and picking_dict
            ):
                remaining_qty = 0.0
                for key in picking_dict:
                    picking_dict[key] = abs(picking_dict[key])
            if remaining_qty:
                self._process_section_note_lines_grouped(
                    previous_section, previous_note, lines_dict
                )
                lines_dict[line] = remaining_qty
        no_picking = [
            self._prepare_grouped_line(picking_obj, key, value)
            for key, value in lines_dict.items()
        ]
        with_picking = [
            self._prepare_grouped_line(key[0], key[1], value)
            for key, value in picking_dict.items()
        ]
        return self._set_grouped_subtotals(
            no_picking + self._sort_grouped_lines(with_picking + last_section_notes)
        )
