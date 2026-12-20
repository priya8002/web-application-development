"""Flask web server for the LinkedIn Bio Generator application."""

from __future__ import annotations

import os
from pathlib import Path

from flask import Flask, jsonify, render_template, request

from generator import (
    LINKEDIN_BIO_MAX,
    LINKEDIN_HEADLINE_MAX,
    VALID_AUDIENCES,
    VALID_CTAS,
    VALID_FORMATS,
    VALID_LENGTHS,
    VALID_STAGES,
    VALID_TONES,
    generate_package,
    get_ai_status,
    get_presets,
    score_bio,
    validate_and_parse_request,
)


def _load_dotenv_file(env_path: Path) -> None:
    """Minimal .env loader that populates unset environment variables."""
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv_file(Path(__file__).resolve().parent / ".env")


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.getenv("FLASK_SECRET_KEY", "dev-local-change-me")
    app.config["JSON_SORT_KEYS"] = False
    app.config["MAX_CONTENT_LENGTH"] = 256 * 1024  # 256 KB safety limit

    @app.after_request
    def _security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    @app.route("/")
    def index():
        return render_template(
            "index.html",
            stages=VALID_STAGES,
            tones=VALID_TONES,
            formats=VALID_FORMATS,
            lengths=VALID_LENGTHS,
            audiences=VALID_AUDIENCES,
            ctas=VALID_CTAS,
            bio_max=LINKEDIN_BIO_MAX,
            headline_max=LINKEDIN_HEADLINE_MAX,
        )

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok", "engine": get_ai_status()})

    @app.get("/api/presets")
    def presets():
        return jsonify({"presets": get_presets()})

    @app.post("/api/generate")
    def generate():
        payload = request.get_json(silent=True)
        if payload is None:
            return (
                jsonify(
                    {
                        "error": "Invalid JSON request body.",
                        "field_errors": {"form": "Request body must be valid JSON."},
                    }
                ),
                400,
            )

        parsed, errors = validate_and_parse_request(payload)
        if errors or parsed is None:
            return (
                jsonify(
                    {
                        "error": "Please fix the highlighted fields and try again.",
                        "field_errors": errors,
                    }
                ),
                400,
            )

        result = generate_package(parsed)
        return jsonify(result)

    @app.post("/api/score")
    def score():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify({"error": "Invalid JSON request body."}), 400

        text = str(payload.get("text", "")).strip()
        if not text:
            return jsonify({"error": "Bio text is required to calculate a score."}), 400

        parsed, _ = validate_and_parse_request(
            {
                "role": payload.get("role") or "Professional",
                "industry": payload.get("industry") or "Technology",
                "skills": payload.get("skills") or [],
                "keywords": payload.get("keywords") or [],
            }
        )
        assert parsed is not None
        return jsonify({"score": score_bio(text, parsed), "char_count": len(text), "word_count": len(text.split())})

    @app.errorhandler(404)
    def not_found(_err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Endpoint not found."}), 404
        return render_template(
            "index.html",
            stages=VALID_STAGES,
            tones=VALID_TONES,
            formats=VALID_FORMATS,
            lengths=VALID_LENGTHS,
            audiences=VALID_AUDIENCES,
            ctas=VALID_CTAS,
            bio_max=LINKEDIN_BIO_MAX,
            headline_max=LINKEDIN_HEADLINE_MAX,
        ), 404

    @app.errorhandler(413)
    def too_large(_err):
        return jsonify({"error": "Request payload is too large."}), 413

    @app.errorhandler(500)
    def server_error(_err):
        return jsonify({"error": "An unexpected server error occurred. Please try again."}), 500

    return app


app = create_app()

if __name__ == "__main__":
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "5000"))
    debug = os.getenv("FLASK_DEBUG", "false").strip().lower() in {"1", "true", "yes"}
    app.run(host=host, port=port, debug=debug)
