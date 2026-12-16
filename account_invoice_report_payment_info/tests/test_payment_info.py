from odoo import Command
from odoo.tests import tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged("post_install", "-at_install")
class TestPaymentInfo(AccountTestInvoicingCommon):
    def test_invoice_paid_by_bank_transfer(self):
        invoice = self._create_invoice_one_line(
            product_id=self.product_a,
            price_unit=216.59,
            tax_ids=[Command.clear()],
            date="2019-01-01",
            post=True,
        )
        self.assertFalse(invoice.invoice_payments_widget)
        journal = self.company_data["default_journal_bank"]
        reconciled = self.pay_with_statement_line(
            invoice, journal.id, "2019-01-02", invoice.amount_total
        )
        bank_move = reconciled["statement_line_reconciled"].move_id
        self.assertEqual(invoice.amount_residual, 0)
        self.assertFalse(bank_move.ref)
        payment_label = f"{journal.name} {invoice.amount_total:.2f}"
        cases = (
            ("({move_ref})", False, ""),
            ("[{move_ref}] / {journal_name} {amount:.2f}", False, payment_label),
            ("{journal_name} {amount:.2f} / {move_ref}", False, payment_label),
            (
                "{journal_name} {amount:.2f} / [{move_ref}]",
                "TRANSFER/2019",
                f"{payment_label} / [TRANSFER/2019]",
            ),
        )
        for pattern, reference, expected in cases:
            with self.subTest(pattern=pattern):
                bank_move.ref = reference
                self.env["ir.config_parameter"].set_param(
                    "account_invoice_report_payment_info.info_pattern", pattern
                )
                invoice.invalidate_recordset(["invoice_payments_widget"])
                (payment,) = invoice.invoice_payments_widget["content"]
                self.assertEqual(payment["move_id"], bank_move.id)
                self.assertEqual(payment["extra_info"], expected)
