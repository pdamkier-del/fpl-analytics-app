"""Opt-in research gateway for the existing private manager container."""

import os

from service.app import app


if os.environ.get('MODEL_LAB_ENABLED') == '1':
    from model_lab.site.hosted import mount_from_environment

    app.wsgi_app = mount_from_environment(app.wsgi_app)
