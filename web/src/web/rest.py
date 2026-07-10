import hashlib

from dependency_injector.wiring import inject
from flask import url_for, redirect, render_template, request, session
import os
import mysql.connector
import time
from flask.views import MethodView

from api.api import service_registry
from api.authentication import Authentication


@service_registry.register_view(
        rule="/",
        endpoint="home",
        methods=["GET"],
        #workflow_mgr=service_registry.get_provider(WorkflowManager),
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
        password = request.form.get("password", "").strip()
        remember = request.form.get("remember")

        user = Authentication().authenticate(username, password)

        if user:
            encoded_pwd = hashlib.md5(password.encode()).hexdigest()
            if username == user['username'] and encoded_pwd == user['password_hash']:
                session["user_id"] = user["id"]
                session["username"] = user["username"]
                session["role"] = user["role_id"]
                return redirect(url_for("workflows"))
            else:
                return f"login error: {encoded_pwd} - {user['password_hash']}"

        return render_template("shared/login_failed.html"), 401


    def get(self):
        return render_template("login.html")