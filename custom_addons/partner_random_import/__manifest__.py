{
    'name': 'Partner Random Import',
    'version': '20.0.1.0.0',
    'category': 'Tools',
    'summary': 'Import contacts from Random User API',
    'author': 'Tersom',
    'depends': ['base'],
    'data': [
        'security/ir.access.csv',
        'data/partner_random_import_cron.xml',
        'views/partner_random_import_views.xml',
    ],
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}
