import json
import os

from flask import Flask

from .. import configuration as conf
from .views import views


def to_pretty_json(value):
    value = json.loads(value)
    return json.dumps(value, sort_keys=True, indent=4, separators=(",", ": "))


def create_app(config=None):
    default_path = conf.get("webserver", "web_server_subpath")
    path = os.environ.get("EXCALIBUR_WEB_SUBPATH", default_path).strip().strip("/")
    prefix = f"/{path}" if path else ""
    app = Flask(__name__, static_url_path=f"{prefix}/static")
    app.config.from_object(conf)
    app.config["WEB_SERVER_SUBPATH"] = prefix
    app.register_blueprint(views, url_prefix=prefix)
    app.jinja_env.filters["pretty"] = to_pretty_json
    return app
