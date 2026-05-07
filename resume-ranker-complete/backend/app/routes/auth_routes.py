"""
Authentication routes — Register, Login, Profile.
Uses Flask-JWT-Extended for token-based auth and bcrypt for password hashing.
"""

from flask import Blueprint, request, jsonify
from flask_jwt_extended import (
    create_access_token,
    jwt_required,
    get_jwt_identity,
)
from ..extensions import db, bcrypt
from ..models.user import User

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/register", methods=["POST"])
def register():
    """
    Register a new user.
    Body: { name, email, password }
    Returns: { access_token, user }
    """
    data = request.get_json()

    # Validate required fields
    if not data or not all(k in data for k in ("name", "email", "password")):
        return jsonify({"error": "name, email, and password are required"}), 400

    # Check if email is already taken
    if User.query.filter_by(email=data["email"].lower()).first():
        return jsonify({"error": "Email already registered"}), 409

    # Hash the password using bcrypt
    password_hash = bcrypt.generate_password_hash(data["password"]).decode("utf-8")

    user = User(
        name=data["name"].strip(),
        email=data["email"].lower().strip(),
        password_hash=password_hash,
    )
    db.session.add(user)
    db.session.commit()

    # Issue a JWT access token
    access_token = create_access_token(identity=str(user.id))

    return jsonify({"access_token": access_token, "user": user.to_dict()}), 201


@auth_bp.route("/login", methods=["POST"])
def login():
    """
    Authenticate an existing user.
    Body: { email, password }
    Returns: { access_token, user }
    """
    data = request.get_json()

    if not data or not all(k in data for k in ("email", "password")):
        return jsonify({"error": "email and password are required"}), 400

    user = User.query.filter_by(email=data["email"].lower()).first()

    # Verify user exists and password is correct
    if not user or not bcrypt.check_password_hash(user.password_hash, data["password"]):
        return jsonify({"error": "Invalid email or password"}), 401

    access_token = create_access_token(identity=str(user.id))

    return jsonify({"access_token": access_token, "user": user.to_dict()}), 200


@auth_bp.route("/profile", methods=["GET"])
@jwt_required()
def profile():
    """
    Return the currently authenticated user's profile.
    Requires: Authorization: Bearer <token>
    """
    user_id = get_jwt_identity()
    user = User.query.get(int(user_id))

    if not user:
        return jsonify({"error": "User not found"}), 404

    return jsonify({"user": user.to_dict()}), 200


@auth_bp.route("/users", methods=["GET"])
@jwt_required()
def list_users():
    """
    Admin endpoint — list all users.
    Requires admin role.
    """
    user_id = get_jwt_identity()
    current_user = User.query.get(int(user_id))

    if not current_user or current_user.role != "admin":
        return jsonify({"error": "Admin access required"}), 403

    users = User.query.all()
    return jsonify({"users": [u.to_dict() for u in users]}), 200
