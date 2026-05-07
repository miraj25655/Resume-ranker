"""
Flask Application Factory.
Creates and configures the Flask app with all extensions and blueprints.
"""

import os
print("Importing flask...", flush=True)
from flask import Flask, jsonify
print("Importing CORS...", flush=True)
from flask_cors import CORS
print("Importing JWT...", flush=True)
from flask_jwt_extended import JWTManager
print("Importing Bcrypt...", flush=True)
from flask_bcrypt import Bcrypt
print("Importing extensions...", flush=True)
from .extensions import db, bcrypt, jwt
print("Importing config...", flush=True)
from config import get_config
print("Imports in __init__ done.", flush=True)


def create_app():
    """Application factory — creates and configures the Flask app."""
    app = Flask(__name__)

    # Load configuration
    app.config.from_object(get_config())

    # Ensure upload directory exists
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    # Initialize extensions
    db.init_app(app)
    bcrypt.init_app(app)
    jwt.init_app(app)

    # Enable CORS for frontend
    CORS(app, resources={r"/api/*": {"origins": "*"}},
         supports_credentials=True)

    # Register blueprints
    from .routes.auth_routes import auth_bp
    from .routes.resume_routes import resume_bp

    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(resume_bp, url_prefix="/api")

    @app.route("/")
    def index():
        return jsonify({
            "message": "ResumeRank AI Backend is running",
            "status": "online",
            "version": "1.0.0"
        })

    # Create all database tables
    with app.app_context():
        db.create_all()

    return app
