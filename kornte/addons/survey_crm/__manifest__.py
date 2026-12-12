# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Survey CRM',
 'version': '2.0.1.0',
 'category': 'Marketing/Surveys',
 'summary': 'Generate leads from surveys',
 'description': '\n'
                '    Bridge module between Survey and CRM.\n'
                '    Enables the creation of a lead from a survey when the participant selects lead-generating '
                'answers.\n'
                '    An option on the suggested answers can be activated to make them lead-generating.\n'
                '    ',
 'depends': ['survey', 'crm'],
 'data': ['views/survey_question_views.xml', 'views/survey_survey_views.xml', 'views/survey_user_views.xml'],
 'demo': ['demo/lead_qualification_survey_demo.xml', 'demo/lead_qualification_answer_demo.xml'],
 'auto_install': True,
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
