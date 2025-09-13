import os
import time
from flask import Flask, render_template, request, jsonify, session, redirect, url_for
import google.generativeai as genai

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "supersecret")

# Configure Gemini API
genai.configure(api_key=os.environ["GEMINI_API_KEY"])

# Free usage settings
FREE_LIMIT = 3
RESET_TIME = 7 * 24 * 60 * 60  # 1 week

# Paid users store (in-memory for now)
paid_users = set()

# Admin credentials (set in Render env vars)
ADMIN_USERNAME = os.environ.get("ADMIN_USER", "admin")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASS", "password123")


def get_user_data():
    """Track free response usage per session"""
    if "chat_data" not in session:
        session["chat_data"] = {"count": 0, "reset_at": time.time() + RESET_TIME}
    return session["chat_data"]


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/chat", methods=["POST"])
def chat():
    user_message = request.json.get("message")
    username = session.get("username", "guest")

    # Paid users have unlimited access
    if username in paid_users:
        model = genai.GenerativeModel("gemini-1.5-flash")
        response = model.generate_content(user_message)
        return jsonify({"reply": response.text})

    # Free users
    user_data = get_user_data()

    # Reset weekly limit
    if time.time() > user_data["reset_at"]:
        user_data["count"] = 0
        user_data["reset_at"] = time.time() + RESET_TIME

    # Enforce free limit
    if user_data["count"] >= FREE_LIMIT:
        return jsonify({"reply": "⚠️ You have used your 3 free responses for this week. "
                                 "To continue, please send K10 to 0972930529 and wait for activation."})

    # Call Gemini
    model = genai.GenerativeModel("gemini-1.5-flash")
    response = model.generate_content(user_message)

    user_data["count"] += 1
    session["chat_data"] = user_data

    return jsonify({"reply": response.text})


# -------- ADMIN AUTH --------
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session["is_admin"] = True
            return redirect(url_for("admin"))
        else:
            return render_template("login.html", error="Invalid credentials")
    return render_template("login.html")


@app.route("/admin/logout")
def admin_logout():
    session.pop("is_admin", None)
    return redirect(url_for("admin_login"))


# -------- ADMIN PANEL --------
@app.route("/admin", methods=["GET", "POST"])
def admin():
    if not session.get("is_admin"):
        return redirect(url_for("admin_login"))

    if request.method == "POST":
        username = request.form.get("username")
        action = request.form.get("action")

        if action == "add" and username:
            paid_users.add(username)
        elif action == "remove" and username:
            paid_users.discard(username)

    return render_template("admin.html", paid_users=paid_users)


@app.route("/setuser", methods=["POST"])
def setuser():
    """Set username for this session"""
    session["username"] = request.json.get("username")
    return jsonify({"status": "ok", "username": session["username"]})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
