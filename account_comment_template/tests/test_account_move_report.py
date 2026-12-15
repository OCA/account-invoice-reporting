# Copyright 2017 Simone Rubino - Agile Business Group
# Copyright 2018 Tecnativa - Pedro M. Baeza
# Copyright 2021-2022 Tecnativa - Víctor Martínez
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import Command
from odoo.tests import tagged
from odoo.tools.safe_eval import safe_eval

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged("post_install", "-at_install")
class TestAccountInvoiceReport(AccountTestInvoicingCommon):
    @classmethod
    def setUpClass(
        cls,
    ):
        super().setUpClass()
        cls.env = cls.env(
            context=dict(
                cls.env.context,
                mail_create_nolog=True,
                mail_create_nosubscribe=True,
                mail_notrack=True,
                no_reset_password=True,
                tracking_disable=True,
            )
        )
        cls.base_comment_model = cls.env["base.comment.template"]
        cls.res_model_id = cls.env.ref("account.model_account_move")
        cls.before_comment = cls._create_comment(cls, "before_lines")
        cls.after_comment = cls._create_comment(cls, "after_lines")
        cls.partner = cls.env["res.partner"].create(
            {
                "name": "Partner Test",
                "base_comment_template_ids": [
                    Command.link(cls.before_comment.id),
                    Command.link(cls.after_comment.id),
                ],
            }
        )
        cls.invoice = cls.init_invoice(
            "out_invoice", partner=cls.partner, products=cls.product_a + cls.product_b
        )

    def _create_comment(self, position):
        return self.base_comment_model.create(
            {
                "name": "Comment " + position,
                "company_id": self.company_data["company"].id,
                "position": position,
                "text": "Text " + position,
                "models": "account.move",
                "model_ids": [Command.set(self.res_model_id.ids)],
            }
        )

    def test_comments_in_invoice_report(self):
        self.invoice._compute_comment_template_ids()
        res = self.env["ir.actions.report"]._render_qweb_html(
            "account.report_invoice", self.invoice.ids
        )
        self.assertRegex(str(res[0]), self.before_comment.text)
        self.assertRegex(str(res[0]), self.after_comment.text)

    def test_comments_in_invoice(self):
        new_invoice = self.init_invoice(
            "out_invoice",
            partner=self.partner,
            products=self.product_a + self.product_b,
        )
        new_invoice._compute_comment_template_ids()
        self.assertTrue(self.after_comment in new_invoice.comment_template_ids)
        self.assertTrue(self.before_comment in new_invoice.comment_template_ids)

    def test_menu_comment_template(self):
        menu = self.env.ref(
            "account_comment_template.menu_base_comment_template_invoice"
        )
        action = menu.action
        self.assertEqual(action.res_model, "base.comment.template")
        user = self.env["res.users"].create(
            {
                "name": "Comment Manager",
                "login": "comment_manager",
                "company_id": self.env.company.id,
                "company_ids": [Command.set(self.env.company.ids)],
                "group_ids": [
                    Command.set(self.env.ref("account.group_account_manager").ids)
                ],
            }
        )
        self.assertIn(
            menu.id, self.env["ir.ui.menu"].with_user(user)._visible_menu_ids()
        )
        model = (
            self.env[action.res_model]
            .with_user(user)
            .with_context(**safe_eval(action.context or "{}"))
        )
        views = model.get_views(action.views + [(False, "search")])
        self.assertEqual(set(views["views"]), {"list", "form", "search"})
        records = model.search(safe_eval(action.domain or "[]"))
        self.assertIn(self.before_comment, records)
        self.assertIn(self.after_comment, records)
