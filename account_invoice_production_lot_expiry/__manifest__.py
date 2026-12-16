# Copyright 2026 Tecnativa - Sergio Teruel
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
{
    "name": "Invoice Production Lots Expiration Date",
    "summary": "Print the expiration date of the delivered lots of each invoice line",
    "version": "18.0.1.0.0",
    "development_status": "Beta",
    "category": "Accounting & Finance",
    "website": "https://github.com/OCA/account-invoice-reporting",
    "author": "Tecnativa, Odoo Community Association (OCA)",
    "maintainers": ["sergio-teruel"],
    "license": "AGPL-3",
    "depends": ["account_invoice_production_lot", "product_expiry"],
    "data": ["report/report_invoice.xml"],
    "installable": True,
    "auto_install": True,
}
