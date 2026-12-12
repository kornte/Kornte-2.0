# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Import/Export electronic orders with UBL',
 'version': '2.0.1.0',
 'category': 'Supply Chain/Purchase',
 'description': '\n'
                'Allows to export and import formats: UBL Bis 3.\n'
                'When generating the PDF on the order, the PDF will be embedded inside the xml for all UBL formats. '
                'This allows the\n'
                'receiver to retrieve the PDF with only the xml file.\n'
                '    ',
 'depends': ['purchase', 'account_edi_ubl_cii'],
 'installable': True,
 'auto_install': True,
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
