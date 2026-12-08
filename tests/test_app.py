"""Smoke and behaviour tests. No network and no API keys: LLM calls are stubbed."""
import json
import re

import pytest

import app as site
import llm
import rag


@pytest.fixture()
def client(monkeypatch):
    site._hits.clear()
    monkeypatch.setattr(site, "EMAILJS_PRIVATE_KEY", "")
    return site.app.test_client()


def test_home_renders_required_sections(client):
    html = client.get("/").get_data(as_text=True)
    for anchor in ("problems", "services", "work", "process", "about", "capabilities", "trust", "contact"):
        assert f'id="{anchor}"' in html
    assert html.count("<h1") == 1
    assert "AI assistants that answer your customers from your own data." in html
    assert "Asad Ijaz — AI Chatbot &amp; Automation Developer (RAG, Python, Laravel)" in html
    assert 'rel="canonical"' in html and "og:image" in html and "twitter:card" in html
    assert "Download Resume" in html
    assert "More on GitHub" not in html and "Container images" not in html


def test_services_are_shown_without_prices(client):
    html = client.get("/").get_data(as_text=True)
    for s in site.content()["services"]:
        assert s["title"].replace("&", "&amp;") in html
        assert "price_from" not in s
    services = html.split('id="services"')[1].split('id="work"')[0]
    assert "$" not in services and "Starting from" not in services


def test_experience_matches_asads_dates(client):
    html = client.get("/").get_data(as_text=True)
    assert "IMPEKT" not in html
    assert "Jan 2025 – Dec 2025" in html and "1 year of professional Laravel" in html


def test_json_ld_is_valid_and_has_no_invented_fields(client):
    html = client.get("/").get_data(as_text=True)
    block = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S).group(1)
    data = json.loads(block)
    types = {x["@type"] for x in data["@graph"]}
    assert types == {"Person", "ProfessionalService"}
    text = block.lower()
    for banned in ("aggregaterating", "review", "address", "telephone"):
        assert banned not in text


def test_no_booking_url_falls_back_to_contact(client, monkeypatch):
    html = client.get("/").get_data(as_text=True)
    assert 'href="#contact"' in html and "calendly" not in html.lower() and "cal.com" not in html.lower()


def test_seo_files(client):
    r = client.get("/robots.txt")
    assert r.status_code == 200 and "Sitemap: https://asadijaz.xyz/sitemap.xml" in r.get_data(as_text=True)
    r = client.get("/sitemap.xml")
    assert r.status_code == 200 and "<loc>https://asadijaz.xyz/</loc>" in r.get_data(as_text=True)


def test_404_has_year_and_noindex(client):
    r = client.get("/nope")
    html = r.get_data(as_text=True)
    assert r.status_code == 404 and str(site.time.localtime().tm_year) in html and "noindex" in html


def test_static_assets_exist(client):
    for path in ("/static/img/og-card.png", "/static/img/asad-480.webp", "/static/img/asad-800.webp",
                 "/static/img/apple-touch-icon.png", "/static/resume/Asad_Ijaz_Resume.pdf"):
        assert client.get(path).status_code == 200, path


GOOD = {"name": "Jane Doe", "email": "jane@example.com", "company": "example.com", "project_type": "support-assistant",
        "budget": "1500", "currency": "USD", "details": "We need a chatbot that answers shipping questions.", "elapsed": 12}


def test_inquiry_valid_returns_params_for_browser_send(client):
    r = client.post("/api/inquiry", json=GOOD)
    body = r.get_json()
    assert r.status_code == 200 and body["ok"] and body["sent"] is False
    assert "AI Support & Shopping Assistant" in body["params"]["message"]
    assert body["params"]["reply_to"] == "jane@example.com"
    assert body["params"]["budget"] == "1,500 USD"


def test_inquiry_budget_is_optional_and_currency_changeable(client):
    body = client.post("/api/inquiry", json={**GOOD, "budget": "", "currency": "PKR"}).get_json()
    assert body["ok"] and body["params"]["budget"] == "Not given"
    body = client.post("/api/inquiry", json={**GOOD, "budget": "250000", "currency": "pkr"}).get_json()
    assert body["params"]["budget"] == "250,000 PKR"


def test_inquiry_rejects_bad_budget_and_currency(client):
    errs = client.post("/api/inquiry", json={**GOOD, "budget": "lots", "currency": "XYZ"}).get_json()["errors"]
    assert "budget" in errs


def test_inquiry_validation_errors(client):
    r = client.post("/api/inquiry", json={**GOOD, "email": "nope", "project_type": "x", "details": "short"})
    errs = r.get_json()["errors"]
    assert r.status_code == 400 and {"email", "project_type", "details"} <= set(errs)


def test_inquiry_spam_guards(client):
    assert client.post("/api/inquiry", json={**GOOD, "website": "spam"}).get_json() == {"ok": True, "sent": True}
    assert client.post("/api/inquiry", json={**GOOD, "elapsed": 0.5}).status_code == 400


def test_inquiry_rate_limit(client):
    codes = [client.post("/api/inquiry", json=GOOD).status_code for _ in range(6)]
    assert codes[:4] == [200] * 4 and codes[-1] == 429


def test_knowledge_base_matches_site_content():
    c = site.content()
    docs = rag.build_docs(c)
    text = " ".join(d["title"] + " " + d["text"] for d in docs)
    for s in c["services"]:
        assert s["title"] in text
    for x in c["case_studies"]:
        assert x["title"] in text
    assert "1 year of professional Laravel" in text and "IMPEKT" not in text
    assert "$" not in text and "starting from" not in text.lower()


def test_chat_recommends_service_with_stubbed_llm(client, monkeypatch):
    def fake_ask(system, user):
        if "Classify" in system:
            return "PORTFOLIO"
        if "Reply YES or NO" in system:
            return "YES"
        return "Yes. Asad builds AI shopping assistants. Pricing depends on scope. [[CONTACT]]"
    monkeypatch.setattr(llm, "ask", fake_ask)
    r = client.post("/api/chat", json={"message": "Can Asad build a chatbot for my online store?"})
    body = r.get_json()
    assert r.status_code == 200 and body["action"] == "contact" and "[[CONTACT]]" not in body["reply"]
    assert body["service"] == "support-assistant"


def test_chat_without_any_provider_answers_from_retrieval(client, monkeypatch):
    def boom(*_):
        raise RuntimeError("no provider")
    monkeypatch.setattr(llm, "ask", boom)
    body = client.post("/api/chat", json={"message": "knowledge assistant price"}).get_json()
    assert body["reply"] and body["mode"] in ("rag", "contact")
