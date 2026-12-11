# Copyright 2020 Tecnativa - Carlos Dauden
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from string import Formatter

from odoo import models


class AccountMove(models.Model):
    _inherit = "account.move"

    @staticmethod
    def _format_payment_info(pattern, values):
        formatter = Formatter()
        parts = list(formatter.parse(pattern))
        literals = [literal for literal, *_ in parts] + [""]
        rendered = []
        has_field = has_value = False
        omitted_field = False
        for index, (_, field, spec, conversion) in enumerate(parts):
            literal = literals[index]
            if field is None:
                rendered.append(literal)
                continue
            has_field = True
            value, _key = formatter.get_field(field, (), values)
            # A zero amount is meaningful. Odoo uses False for unset values.
            if value is False or value is None or value == "":
                omitted_field = True
                before = literal.rstrip()
                after = literals[index + 1]
                for opening, closing in ("()", "[]"):
                    if before.endswith(opening) and after.lstrip().startswith(closing):
                        literal = before[:-1]
                        after = after.lstrip()[1:]
                        break
                before = literal.rstrip()
                # Remove one separator belonging to the missing field. Keep the
                # other separator when there are populated fields on both sides.
                if before.endswith("/") and not before.endswith("//"):
                    literal = before[:-1].rstrip()
                elif after.lstrip().startswith("/") and not after.lstrip().startswith(
                    "//"
                ):
                    after = after.lstrip()[1:]
                literals[index + 1] = after
                rendered.append(literal)
                continue
            has_value = True
            rendered.append(literal)
            value = formatter.convert_field(value, conversion)
            spec = formatter.vformat(spec, (), values)
            rendered.append(formatter.format_field(value, spec))
        if has_field and not has_value:
            return ""
        result = "".join(rendered)
        return result.strip() if omitted_field else result

    def _compute_payments_widget_reconciled_info(self):
        res = super()._compute_payments_widget_reconciled_info()
        info_pattern = (
            self.env["ir.config_parameter"]
            .sudo()
            .get_param("account_invoice_report_payment_info.info_pattern", default="")
        )
        Move = self.env["account.move"]
        for one in self:
            if not res and not one.invoice_payments_widget:
                continue
            for payment_dict in one.invoice_payments_widget["content"]:
                move = Move.browse(payment_dict["move_id"])
                payment_dict["move_ref"] = move.ref
                payment_dict["extra_info"] = self._format_payment_info(
                    info_pattern, payment_dict
                )
        return res
