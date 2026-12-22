{
    "name": "ERP Helpdesk Student",
    "version": "19.0.1.0.0",
    "depends": ["base", "mail"],
    "data": [
        "security/groups.xml",
        "security/ir.model.access.csv",
        "security/rules.xml",
        "views/student_views.xml",
        "demo/student_demo.xml",
        'views/assignment_views.xml',
    ],
    "installable": True,
    "application": True,
}
