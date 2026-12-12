# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Online Task Submission',
 'category': 'Website/Website',
 'summary': 'Add a task suggestion form to your website',
 'version': '2.0.1.0',
 'description': '\n'
                'Generate tasks in Project app from a form published on your website. This module requires the use of '
                'the *Form Builder* module in order to build the form.\n'
                '    ',
 'depends': ['website', 'project'],
 'data': ['data/website_project_data.xml',
          'views/project_portal_project_task_template.xml',
          'views/project_portal_project_project_template.xml'],
 'installable': True,
 'auto_install': True,
 'assets': {'website.website_builder_assets': ['website_project/static/src/js/website_project_editor.js'],
            'project.webclient': ['website/static/src/js/utils.js',
                                  'web/static/src/core/autocomplete/*',
                                  'website/static/src/components/autocomplete_with_pages/*']},
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
