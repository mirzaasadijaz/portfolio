import json, os, re, time
from pathlib import Path

import requests
from flask import Flask, Response, jsonify, render_template, request, url_for

from dotenv import load_dotenv

load_dotenv()

import rag  # noqa: E402  (after load_dotenv so providers see their keys)

BASE = Path(__file__).parent
app = Flask(__name__)
_hits = {}

SITE_URL = os.getenv("SITE_URL", "https://asadijaz.xyz").rstrip("/")
BOOKING_URL = os.getenv("BOOKING_URL", "").strip()  # Cal.com or Calendly link; empty means "use the contact form"
if BOOKING_URL and not BOOKING_URL.startswith("https://"):
    BOOKING_URL = ""
EMAILJS = {"service": os.getenv("EMAILJS_SERVICE_ID", ""), "template": os.getenv("EMAILJS_TEMPLATE_ID", ""),
           "key": os.getenv("EMAILJS_PUBLIC_KEY", "")}
EMAILJS_PRIVATE_KEY = os.getenv("EMAILJS_PRIVATE_KEY", "")  # optional: lets the server send the email itself
EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$")


def content():
    return json.loads((BASE / "content.json").read_text(encoding="utf-8"))


@app.context_processor
def common():
    """Values every template needs, including the 404 page."""
    return {"year": time.localtime().tm_year, "site_url": SITE_URL, "booking_url": BOOKING_URL}


def client_ip():
    return (request.headers.get("X-Forwarded-For") or request.remote_addr or "").split(",")[0].strip()


def limited(key, n=12, window=60):
    """Sliding-window rate limit per key. In memory, so it is per worker; enough for a small site."""
    now = time.time()
    if len(_hits) > 5000:
        _hits.clear()
    recent = [t for t in _hits.get(key, []) if now - t < window] + [now]
    _hits[key] = recent
    return len(recent) > n


@app.route("/")
def home():
    c = content()
    return render_template("index.html", c=c, emailjs=EMAILJS, server_mail=bool(EMAILJS_PRIVATE_KEY and all(EMAILJS.values())),
                           services={s["id"]: s for s in c["services"]})


@app.route("/api/projects")
def api_projects():
    c = content()
    return jsonify(case_studies=c["case_studies"], more=c["more_projects"])


@app.route("/api/services")
def api_services():
    c = content()
    return jsonify(services=c["services"], note=c["services_intro"]["pricing_note"])


def validate_inquiry(data, c):
    """Server-side checks for the project inquiry form. Returns (clean, errors)."""
    get = lambda k, n: str(data.get(k) or "").strip()[:n]
    clean = {"name": get("name", 80), "email": get("email", 120), "company": get("company", 200),
             "project_type": get("project_type", 60), "budget": get("budget", 20), "currency": get("currency", 3).upper(),
             "details": get("details", 3000)}
    errors = {}
    if len(clean["name"]) < 2:
        errors["name"] = "Please enter your name."
    if not EMAIL_RE.match(clean["email"]):
        errors["email"] = "Please enter a valid email address."
    if clean["company"] and not re.match(r"^(https?://)?[\w.-]+\.[a-z]{2,}(/\S*)?$", clean["company"], re.I):
        errors["company"] = "Please enter a website address such as example.com, or leave it empty."
    types = {t["id"]: t["label"] for t in c["project_types"]}
    if clean["project_type"] not in types:
        errors["project_type"] = "Please choose a project type."
    if clean["currency"] not in {x["code"] for x in c["currencies"]}:
        errors["budget"] = "Please choose a currency."
    if clean["budget"]:
        try:
            amount = float(clean["budget"].replace(",", ""))
            if not 0 < amount <= 100_000_000:
                raise ValueError
            clean["budget"] = f"{amount:,.0f}" if amount.is_integer() else f"{amount:,.2f}"
        except ValueError:
            errors["budget"] = "Please enter the budget as a number, or leave it empty."
    clean["budget_text"] = f'{clean["budget"]} {clean["currency"]}' if clean["budget"] else "Not given"
    if len(clean["details"]) < 20:
        errors["details"] = "Please describe your project in at least 20 characters."
    clean["project_label"] = types.get(clean["project_type"], "")
    return clean, errors


def email_params(v):
    """Template params for EmailJS. `message` carries everything, so the existing template keeps working."""
    message = (f"Project type: {v['project_label']}\nBudget: {v['budget_text']}\nCompany website: {v['company'] or 'not given'}\n\n"
               f"{v['details']}")
    return {"from_name": v["name"], "from_email": v["email"], "reply_to": v["email"], "message": message,
            "project_type": v["project_label"], "budget": v["budget_text"], "company_website": v["company"]}


@app.post("/api/inquiry")
def api_inquiry():
    if limited("inquiry:" + client_ip(), n=4, window=600):
        return jsonify(ok=False, error="Too many submissions. Please wait a few minutes or email me directly."), 429
    data = request.get_json(silent=True) or {}
    if data.get("website"):  # honeypot: real visitors never see this field
        return jsonify(ok=True, sent=True)
    try:
        if float(data.get("elapsed", 0)) < 3:  # filled in faster than a person can type
            return jsonify(ok=False, error="Please take a moment to fill in the form, then send it again."), 400
    except (TypeError, ValueError):
        pass
    clean, errors = validate_inquiry(data, content())
    if errors:
        return jsonify(ok=False, errors=errors, error="Please check the highlighted fields."), 400
    params = email_params(clean)
    if EMAILJS_PRIVATE_KEY and all(EMAILJS.values()):
        try:
            r = requests.post("https://api.emailjs.com/api/v1.0/email/send", timeout=10, json={
                "service_id": EMAILJS["service"], "template_id": EMAILJS["template"], "user_id": EMAILJS["key"],
                "accessToken": EMAILJS_PRIVATE_KEY, "template_params": params})
            r.raise_for_status()
        except requests.RequestException as exc:
            app.logger.warning("inquiry email failed: %s", type(exc).__name__)
            return jsonify(ok=False, error="Sorry, that did not send. Please try again or email me directly."), 502
        return jsonify(ok=True, sent=True)
    # No private key: the browser sends through EmailJS with the public key, as before.
    return jsonify(ok=True, sent=False, params=params)


@app.post("/api/chat")
def api_chat():
    if limited("chat:" + client_ip()):
        return jsonify(reply="You are sending messages quickly. Please wait a moment and try again.", action=None, sources=[]), 429
    data = request.get_json(silent=True) or {}
    msg = str(data.get("message", "")).strip()[:600]
    if not msg:
        return jsonify(error="empty message"), 400
    history = [{"role": "Visitor" if m.get("role") == "user" else "Assistant", "content": str(m.get("content", ""))[:600]}
               for m in (data.get("history") or [])[-6:] if isinstance(m, dict)]
    return jsonify(rag.reply(msg, history, rag.build_docs(content())))


@app.route("/robots.txt")
def robots():
    return Response(f"User-agent: *\nAllow: /\nDisallow: /api/\n\nSitemap: {SITE_URL}/sitemap.xml\n", mimetype="text/plain")


@app.route("/sitemap.xml")
def sitemap():
    stamp = time.strftime("%Y-%m-%d", time.gmtime((BASE / "content.json").stat().st_mtime))
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
           f"  <url><loc>{SITE_URL}/</loc><lastmod>{stamp}</lastmod></url>\n</urlset>\n")
    return Response(xml, mimetype="application/xml")


@app.route("/healthz")
def healthz():
    return "ok"


@app.errorhandler(404)
def not_found(_):
    return render_template("404.html", c=content()), 404


@app.after_request
def headers(resp):
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if resp.mimetype in ("text/css", "application/javascript", "text/javascript", "image/svg+xml", "image/jpeg", "image/webp", "image/png"):
        resp.headers.setdefault("Cache-Control", "public, max-age=86400")
    return resp


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG") == "1")
