# Part of Odoo. See LICENSE file for full copyright and licensing details.
from collections import defaultdict
from kornte import fields, models
from kornte.exceptions import ValidationError


class HrEmployeeSkill(models.Model):
    _name = 'hr.employee.skill'
    _inherit = 'hr.individual.skill.mixin'
    _description = "Skill level for employee"
    _order = "skill_type_id, skill_level_id"
    _rec_name = "skill_id"

    employee_id = fields.Many2one('hr.employee', required=True, index=True, ondelete='cascade')

    def _linked_field_name(self):
        return 'employee_id'

    def get_current_skills_by_employee(self):
        emp_skill_grouped = dict(self.grouped(lambda emp_skill: (emp_skill.employee_id, emp_skill.skill_id)))
        result_dict = defaultdict(lambda: self.env['hr.employee.skill'])
        for (employee, skill), emp_skills in emp_skill_grouped.items():
            filtered_emp_skill = emp_skills.filtered(
                lambda employee_skill: not employee_skill.valid_to or employee_skill.valid_to >= fields.Date.today()
            )
            if skill.skill_type_id.is_certification and not filtered_emp_skill:
                expired_skills = (emp_skills - filtered_emp_skill)
                expired_skills_group_by_valid_to = expired_skills.grouped('valid_to')
                max_valid_to = max(expired_skills.mapped('valid_to'))
                result_dict[employee.id] += expired_skills_group_by_valid_to[max_valid_to]
                continue
            result_dict[employee.id] += filtered_emp_skill
        return result_dict

    def open_hr_employee_skill_modal(self):
        certification_type = self.env['hr.skill.type'].search(
            [('is_certification', '=', True)], order='sequence, id', limit=1
        )
        if not certification_type:
            raise ValidationError(self.env._(
                "No certification category is configured. Create a Skill Type and enable Certification first."
            ))
        if not certification_type.skill_level_ids:
            raise ValidationError(self.env._(
                "The certification category '%(category)s' has no level. Add at least one level before assigning certifications.",
                category=certification_type.display_name,
            ))
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Add Certification') if not self else self.env._('Edit Certification'),
            'res_model': 'hr.employee.skill',
            'res_id': self.id if self else False,
            'target': 'new',
            'context': {
                'show_employee': True,
                'certificate_skill': True,
                'default_skill_type_id': certification_type.id,
            },
            'views': [(self.env.ref('hr_skills.employee_skill_view_inherit_certificate_form').id, 'form')],
        }

    def action_save(self):
        for record in self:
            missing = []
            if not record.employee_id:
                missing.append(self.env._('Employee'))
            if not record.skill_type_id:
                missing.append(self.env._('Certification Category'))
            if not record.skill_id:
                missing.append(self.env._('Certification'))
            if not record.skill_level_id:
                missing.append(self.env._('Certification Level'))
            if missing:
                raise ValidationError(self.env._(
                    "Complete the following required fields before saving: %(fields)s",
                    fields=', '.join(missing),
                ))
        return {'type': 'ir.actions.act_window_close'}
