{
    'name': 'Real Estate Dashboard',
    'summary': 'Executive overview for Real Estate',
    'version': '20.0.1.0.0',
    'category': 'Services',
    'depends': ['web', 'real_estate_account'],
    'data': ['views/zentra_dashboard.xml'],
    'assets': {
        'web.assets_backend': [
            'zentra_dashboard/static/src/dashboard.js',
            'zentra_dashboard/static/src/dashboard.xml',
            'zentra_dashboard/static/src/dashboard.scss',
        ],
    },
    'license': 'LGPL-3',
}
