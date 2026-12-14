from flask import Blueprint, jsonify, request, session, g
from backend.extensions import db
from backend.models import User

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def public_user(user):
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "role": user.role
    }


@auth_bp.before_app_request
def require_login_for_api():
    if not request.path.startswith("/api/"):
        return None
    if request.path == "/api/health" or request.path == "/api/auth/login":
        return None
    if request.method == "OPTIONS":
        return None

    user_id = session.get("user_id")
    user = db.session.get(User, user_id) if user_id else None

    if user is None or not user.is_active:
        session.clear()
        return jsonify({"error": "Authentication required. Please sign in."}), 401

    g.current_user = user
    return None


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""

    if not username or not password:
        return jsonify({"error": "Username and password are required."}), 400

    user = User.query.filter_by(username=username).first()

    if user is None or not user.is_active or not user.check_password(password):
        return jsonify({"error": "Invalid username or password."}), 401

    session.clear()
    session["user_id"] = user.id
    session.permanent = True

    return jsonify({
        "message": "Signed in successfully.",
        "user": public_user(user)
    }), 200


@auth_bp.route("/me", methods=["GET"])
def current_user():
    return jsonify({"user": public_user(g.current_user)}), 200


@auth_bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"message": "Signed out successfully."}), 200
