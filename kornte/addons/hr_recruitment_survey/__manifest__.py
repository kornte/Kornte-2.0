# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Hr Recruitment Interview Forms',
 'version': '2.0.1.0',
 'category': 'Human Resources',
 'summary': 'Surveys',
 'description': '\n'
                'Use interview forms during recruitment process.\n'
                'This module is integrated with the survey module\n'
                'to allow you to define interviews for different jobs.\n'
                '    ',
 'depends': ['survey', 'hr_recruitment'],
 'data': ['security/ir.model.access.csv',
          'security/hr_recruitment_survey_security.xml',
          'data/mail_template_data.xml',
          'views/hr_job_views.xml',
          'views/hr_applicant_views.xml',
          'views/res_config_setting_views.xml',
          'views/survey_survey_views.xml',
          'views/survey_templates_statistics.xml'],
 'demo': ['data/survey_demo.xml', 'data/hr_job_demo.xml'],
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
