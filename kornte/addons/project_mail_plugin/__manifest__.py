# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Project Mail Plugin',
 'version': '2.0.1.0',
 'category': 'Services/Project',
 'sequence': 5,
 'summary': 'Integrate your inbox with projects',
 'description': 'Turn emails received in your mailbox into tasks and log their content as internal notes.',
 'data': ['views/project_task_views.xml'],
 'website': '',
 'depends': ['project', 'mail_plugin'],
 'installable': True,
 'auto_install': True,
 'author': 'Kornte Team',
 'license': 'LGPL-3'}
