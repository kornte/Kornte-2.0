# Part of Kornte. See LICENSE file for full copyright and licensing details.
{'name': 'API Documentation',
 'category': 'Hidden',
 'version': '2.0.1.0',
 'description': '\n'
                'Kornte Dynamic API Documentation\n'
                '================================\n'
                '\n'
                'This module provides a dynamic documentation page for developpers at the\n'
                '/doc URL. The documentation is generated using the database to list the\n'
                'models and their fields and methods. It also provides a playground to run\n'
                'the methods over HTTP, with examples in various programming languages.\n',
 'depends': ['web'],
 'auto_install': True,
 'data': ['security/res_groups.xml', 'views/docclient.xml'],
 'assets': {'api_doc.assets': ['web/static/src/libs/fontawesome/css/font-awesome.css',
                               'web/static/src/scss/fontawesome_overridden.scss',
                               'web/static/src/module_loader.js',
                               'web/static/lib/owl/owl.js',
                               'web/static/lib/owl/kornte_module.js',
                               'web/static/src/core/utils/functions.js',
                               'web/static/src/core/utils/reactive.js',
                               'web/static/src/core/browser/browser.js',
                               'web/static/src/core/utils/timing.js',
                               'web/static/src/core/template_inheritance.js',
                               'web/static/src/core/templates.js',
                               'web/static/src/core/registry.js',
                               'web/static/src/session.js',
                               'web/static/src/core/assets.js',
                               'web/static/src/core/code_editor/**',
                               ('include', 'web._assets_helpers'),
                               'web/static/src/scss/pre_variables.scss',
                               'web/static/lib/bootstrap/scss/_variables.scss',
                               'web/static/lib/bootstrap/scss/_variables-dark.scss',
                               'web/static/lib/bootstrap/scss/_maps.scss',
                               ('include', 'web._assets_bootstrap'),
                               'api_doc/static/src/**/*.xml',
                               'api_doc/static/src/**/*.js',
                               'api_doc/static/src/doc_client.css',
                               ('remove', 'api_doc/static/src/api_action.js')],
            'web.assets_backend': ['api_doc/static/src/api_action.js']},
 'bootstrap': True,
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
