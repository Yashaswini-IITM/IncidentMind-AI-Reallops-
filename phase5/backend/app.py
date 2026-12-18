

import os
from flask import Flask, jsonify
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

from config import Config
from db import init_db
from utils import ApiError, limiter


def create_app(config=None):
    app = Flask(__name__)
    app.config.from_object(Config)

    if config:
        app.config.update(config)

    if os.getenv("APP_ENV") == "production" and (
        len(app.config["JWT_SECRET"]) < 32
        or app.config["JWT_SECRET"] == "dev-secret-change-me"
    ):
        raise RuntimeError("Set a strong JWT_SECRET for production")

    # CORS configuration
    allowed_origins = app.config["CORS_ORIGINS"]

    if os.getenv("APP_ENV") != "production":
        allowed_origins = [
            "http://localhost:5173",
            "http://localhost:5174",
            "http://127.0.0.1:5173",
            "http://127.0.0.1:5174"
        ]

    CORS(
        app,
        resources={
            r"/api/.*": {
                "origins": allowed_origins,
                "methods": [
                    "GET",
                    "POST",
                    "PUT",
                    "PATCH",
                    "DELETE",
                    "OPTIONS"
                ],
                "allow_headers": [
                    "Content-Type",
                    "Authorization"
                ]
            }
        }
    )

    init_db(app)
    limiter.init_app(app)

    from routes import (
        ai,
        analytics,
        auth,
        incidents,
        memory,
        meta,
        learning,
        operations,
        settings
    )

    for module in (
        auth,
        meta,
        incidents,
        analytics,
        ai,
        memory,
        learning,
        operations,
        settings
    ):
        app.register_blueprint(module.bp)

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok"})

    @app.errorhandler(ApiError)
    def api_error(e):
        body = {"error": e.message}
        if e.details:
            body["details"] = e.details
        return jsonify(body), e.status

    @app.errorhandler(HTTPException)
    def http_error(e):
        return jsonify({"error": e.description}), e.code

    @app.errorhandler(Exception)
    def unexpected(e):
        app.logger.exception(e)
        return jsonify({"error": "Internal server error"}), 500

    return app


if __name__ == "__main__":
    create_app().run(
        port=int(os.getenv("PORT", 5000)),
        debug=os.getenv("FLASK_DEBUG") == "1"
    )
