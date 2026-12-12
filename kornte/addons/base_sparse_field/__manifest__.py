# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Sparse Fields',
 'summary': 'Implementation of sparse fields.',
 'description': '\n'
                'The purpose of this module is to implement "sparse" fields, i.e., fields\n'
                'that are mostly null. This implementation circumvents the PostgreSQL\n'
                'limitation on the number of columns in a table. The values of all sparse\n'
                'fields are stored in a "serialized" field in the form of a JSON mapping.\n'
                '    ',
 'category': 'Hidden',
 'version': '2.0.1.0',
 'depends': ['base'],
 'data': ['security/ir.model.access.csv', 'views/views.xml'],
 'assets': {'web.assets_backend': ['base_sparse_field/static/src/**/*']},
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
