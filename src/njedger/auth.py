"""Single-user administration authentication and CSRF protection."""

import secrets
import re
from functools import wraps
from pathlib import Path

import click
from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

blueprint = Blueprint("auth", __name__, url_prefix="/admin")


def csrf_token():
    """Return the current session token, creating it when necessary."""
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]


def validate_csrf():
    """Reject a state-changing request without the session token."""
    supplied = request.form.get("csrf_token", "")
    expected = session.get("csrf_token", "")
    if not supplied or not expected or not secrets.compare_digest(
        supplied.encode("utf-8"), expected.encode("utf-8")
    ):
        abort(400)


def admin_required(view):
    """Require the configured administrator session."""
    @wraps(view)
    def wrapped_view(**kwargs):
        if not session.get("is_admin"):
            return redirect(url_for("auth.login", next=request.path))
        return view(**kwargs)

    return wrapped_view


@blueprint.route("/login", methods=("GET", "POST"))
def login():
    if request.method == "POST":
        validate_csrf()
        username = current_app.config.get("ADMIN_USERNAME")
        password_hash = current_app.config.get("ADMIN_PASSWORD_HASH")
        valid = (
            username
            and password_hash
            and secrets.compare_digest(
                request.form.get("username", "").encode("utf-8"),
                username.encode("utf-8"),
            )
            and check_password_hash(password_hash, request.form.get("password", ""))
        )
        if valid:
            session.clear()
            session["is_admin"] = True
            session["csrf_token"] = secrets.token_urlsafe(32)
            destination = request.args.get("next", "")
            if not destination.startswith("/") or destination.startswith("//"):
                destination = url_for("admin.index")
            return redirect(destination)
        flash("The username or password was not accepted.", "error")

    return render_template("admin/login.html", current_section=None)


@blueprint.post("/logout")
@admin_required
def logout():
    validate_csrf()
    session.clear()
    return redirect(url_for("home"))


@click.command("setup-admin")
@click.option("--username", prompt=True)
@click.password_option(confirmation_prompt=True)
def setup_admin_command(username, password):
    """Write local administrator credentials to instance/config.py."""
    instance_path = Path(current_app.instance_path)
    instance_path.mkdir(parents=True, exist_ok=True)
    config_path = instance_path / "config.py"
    secret_key = secrets.token_hex(32)
    contents = config_path.read_text(encoding="utf-8") if config_path.exists() else ""
    values = {
        "SECRET_KEY": secret_key,
        "ADMIN_USERNAME": username,
        "ADMIN_PASSWORD_HASH": generate_password_hash(password),
    }
    for key, value in values.items():
        line = f"{key} = {value!r}"
        pattern = rf"(?m)^{re.escape(key)}\s*=.*$"
        contents = re.sub(pattern, line, contents) if re.search(pattern, contents) else contents + line + "\n"
    config_path.write_text(contents, encoding="utf-8")
    config_path.chmod(0o600)
    click.echo(f"Administrator configured in {config_path}")
    click.echo("Restart the development server before logging in.")


def init_app(app):
    app.jinja_env.globals["csrf_token"] = csrf_token
    app.cli.add_command(setup_admin_command)
