"""WSGI entry point used by the production host."""

from njedger import create_app

application = create_app()
