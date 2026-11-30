"""Public diary routes."""

from flask import Blueprint

from .blog import dated_detail, dated_index

blueprint = Blueprint("diary", __name__, url_prefix="/diary")


@blueprint.get("/")
def index():
    return dated_index("diary")


@blueprint.get("/<int:year>/<int:month>/<int:day>/<slug>/")
def detail(year, month, day, slug):
    return dated_detail("diary", year, month, day, slug)
