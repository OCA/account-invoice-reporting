# Copyright 2026 Tecnativa - Sergio Teruel
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    invoice_lot_display = fields.Selection(
        selection=[
            ("description", "Below the description"),
            ("column", "In a column"),
        ],
        string="Lots on Invoices",
        default="description",
        required=True,
        help="Where the invoice report prints the delivered lots of each line: "
        "below its description, or in a column of their own.",
    )
