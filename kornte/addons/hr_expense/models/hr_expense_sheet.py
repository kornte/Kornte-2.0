# Part of Odoo. See LICENSE file for full copyright and licensing details.

from kornte import api, fields, models


class HrExpenseSheet(models.Model):
    _name = 'hr.expense.sheet'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Expense Report'
    _order = 'id desc'

    name = fields.Char(string='Expense Report Summary', required=True, tracking=True)
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, check_company=True, tracking=True)
    user_id = fields.Many2one('res.users', string='Manager', related='employee_id.parent_id.user_id', store=True, readonly=False)
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one('res.currency', string='Currency', required=True, default=lambda self: self.env.company.currency_id)
    expense_line_ids = fields.One2many('hr.expense', 'sheet_id', string='Expense Lines')
    total_amount = fields.Monetary('Total Amount', compute='_compute_amount', store=True, currency_field='currency_id')
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submit', 'Submitted'),
        ('approve', 'Approved'),
        ('post', 'Posted'),
        ('done', 'Paid'),
        ('cancel', 'Refused')
    ], string='Status', default='draft', tracking=True)

    @api.depends('expense_line_ids.total_amount')
    def _compute_amount(self):
        for sheet in self:
            sheet.total_amount = sum(sheet.expense_line_ids.mapped('total_amount'))
