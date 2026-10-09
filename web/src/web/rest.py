from flask import url_for, redirect, render_template, request, session
from flask.views import MethodView

from api.api import service_registry
from api.authentication import Authentication


@service_registry.register_view(
        rule="/",
        endpoint="home",
        methods=["GET"],
    )
class Home(MethodView):

    def get(self):
        return redirect(url_for("login"))


@service_registry.register_view(
        rule="/login",
        endpoint="login",
        methods=["GET", "POST"]
    )
class Login(MethodView):

    def post(self):
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        user = Authentication().authenticate(username, password)
        if user:
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["role"] = user["role_id"]
            return redirect(url_for("workflows"))

        return render_template("shared/login_failed.html"), 401

    def get(self):
        return render_template("login.html")
