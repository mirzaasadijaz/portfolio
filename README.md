# Asad Ijaz — freelance AI chatbot & automation site (Flask)

Run locally:

```bash
pip install -r requirements.txt
cp .env.example .env        # fill in what you need; everything is optional
python app.py               # http://127.0.0.1:5000
```

Tests (no network or API keys needed; LLM calls are stubbed):

```bash
pip install -r requirements-dev.txt
python -m pytest
```

## Editing content

All site copy lives in `content.json`, and the chat assistant's knowledge base is built from the same file, so the website and the bot cannot drift apart.

- `hero`, `problems`, `process`, `trust`, `contact`: section copy.
- `services`: title, description, deliverables, CTA label and the `related` case study ids. No prices are published; `services_intro.pricing_note` is shown under the cards and given to the bot, which is told never to quote a price.
- `project_types` and `currencies`: the contact form's options. The budget is an optional number; the currency picker defaults to the first entry (USD). A service `id` that matches a project type id is preselected when its CTA is clicked.
- `case_studies`: the three flagship projects. Optional keys: `pipeline` (flow chips), `proof` and `proof_note` (verified engineering numbers), `live` (a demo URL; only add one that is actually deployed).
- `more_projects`, `experience`, `education`, `capabilities`, `links`.

`GET /api/projects` and `GET /api/services` return the same data as JSON.

## Configuration

See `.env.example` for every variable. Summary:

| Variable | Required | Purpose |
|---|---|---|
| `SITE_URL` | No (defaults to https://asadijaz.xyz) | Canonical, Open Graph, sitemap and JSON-LD URLs |
| `BOOKING_URL` | No | Cal.com or Calendly link for every "Book a call" button. Empty: buttons go to the contact form and an email link |
| `GROQ_API_KEY` + `GROQ_MODEL` (and the Gemini, OpenAI, Anthropic pairs) | For the chat assistant | A provider is used only when both its key and a model name are set. Order: Groq, Gemini, OpenAI, Anthropic |
| `EMAILJS_SERVICE_ID`, `EMAILJS_TEMPLATE_ID`, `EMAILJS_PUBLIC_KEY` | For the contact form | EmailJS delivery |
| `EMAILJS_PRIVATE_KEY` | No | Server-side sending (see below) |

## Contact form

The form posts to `POST /api/inquiry`, which validates every field, rejects honeypot and too-fast submissions, and rate-limits each IP to 4 inquiries per 10 minutes.

- Without `EMAILJS_PRIVATE_KEY` (the current setup): after server validation the browser sends the email through EmailJS with the public key, exactly as before.
- With `EMAILJS_PRIVATE_KEY`: the server sends the email itself, so validation cannot be bypassed. Enable "Allow EmailJS API for non-browser applications" in EmailJS first.

The EmailJS template can keep using `{{from_name}}`, `{{from_email}}`, `{{reply_to}}` and `{{message}}`; `message` now includes the project type, budget (amount and currency) and company website. `{{project_type}}`, `{{budget}}` and `{{company_website}}` are also sent if you want separate fields.

## Chat assistant

`rag.py` is a LangGraph agent: it classifies the question, retrieves from `content.json` with BM25, grades the passages, rewrites the query once if they are weak, and falls back to general knowledge only when the site has nothing. It recommends a service and a related project, never quotes prices, replies in English or Urdu, and treats retrieved text as data. If every provider fails it answers straight from retrieval. Rate limit: 12 messages per minute per IP.

## Deploy (Render)

Push to GitHub, create a Render Blueprint from this repo (uses `render.yaml`), set the secret variables in the Render dashboard, then add the domain under Settings > Custom Domains. `/healthz` is the health check.

The free Render plan sleeps after inactivity, so the first visit can take several seconds to load. For a site that receives client traffic, Render's paid Starter instance keeps it awake; that is optional and not required by this code.
