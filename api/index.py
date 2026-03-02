import os
from flask import render_template

# base directory is project root (one level up from api/)
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

# import application configured in api/app.py
from app import app

# ensure folders are set correctly (app.py already does this, but reinforce for safety)
app.template_folder = os.path.join(BASE_DIR, "templates")
app.static_folder = os.path.join(BASE_DIR, "static")

# optional convenience route (the real routes live in app.py already)
@app.route("/")
def home():
    return render_template("index.html")


# Vercel serverless handler
# all requests are forwarded to this function

def handler(request):
    return app(request.environ, lambda s, h: None)

