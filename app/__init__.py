import logging

from flask import Flask
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from werkzeug.middleware.proxy_fix import ProxyFix

from config import Config


db = SQLAlchemy()
migrate = Migrate()
csrf = CSRFProtect()


class _SensitiveDataFilter(logging.Filter):
    _REDACT = ("consumer_key", "consumer_secret", "PESAPAL_CONSUMER_KEY", "PESAPAL_CONSUMER_SECRET")

    def filter(self, record):
        msg = record.getMessage()
        for term in self._REDACT:
            if term in msg:
                record.msg = msg.replace(msg, "[REDACTED — contains sensitive data]")
                record.args = ()
        return True


def create_app():
    app = Flask(__name__, instance_relative_config=True)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)
    app.config.from_object(Config)

    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)

    sensitive_filter = _SensitiveDataFilter()
    app.logger.addFilter(sensitive_filter)
    logging.getLogger("werkzeug").addFilter(sensitive_filter)

    with app.app_context():
        from . import routes

        routes.init_routes(app)

    return app
