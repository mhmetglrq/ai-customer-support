# AI Customer Support

A Python prototype that triages Gmail support threads for a sample online store. It uses Anthropic Claude to classify requests and draft policy-grounded responses, then applies Python rules to decide whether to reply or hand the case off to a person.

**Stack:** Python 3.13+, PydanticAI, Claude, PostgreSQL, Gmail API, FastAPI.

## What it does

| Incoming email | Expected behavior |
| --- | --- |
| “My paddle board arrived without the pump.” No order number is provided. | Ask for the order number rather than promising a replacement. |
| Same issue, but the customer supplies an order number. | Send an acknowledgement and mark the thread **needs-human**. Record the proposed next step in the ticket; do not order or promise a replacement. |

The two cases above are included in the [synthetic evaluation set](evals/golden_emails.py).

## How it works

1. **Ingest.** A Gmail worker polls the inbox. Filters skip self-sent, automated and bulk messages. PostgreSQL stores processing events, tickets and messages.
2. **Classify and retrieve.** Claude chooses a support category and detects cases that need a person. For cases it can attempt, the reply agent retrieves policy sections from PostgreSQL using tools. Retrieval is section-based; there is no embedding index or vector search.
3. **Apply business rules.** Pydantic validates structured model outputs. The routing code escalates cases such as attachments, insufficient policy information or replies flagged as promising an action. Product-specific rules decide whether a customer can take the next step or a colleague needs to handle it.
4. **Reply or hand off.** The worker replies in the Gmail thread. On handoff, the outgoing message is an acknowledgement and the thread gets a **needs-human** label. Subsequent messages are skipped while that label remains.

The email worker runs separately from the FastAPI app. The API currently exposes a liveness endpoint; it does not accept or send support emails.

## Run locally

You need Python 3.13+, [uv](https://docs.astral.sh/uv/), a PostgreSQL database, and an Anthropic API key to run the model. Run the commands from the repository root.

~~~sh
uv sync
cp .env.example .env
~~~

Set `DATABASE_URL` and `ANTHROPIC_API_KEY` in `.env`. If necessary, set `CLASSIFIER_MODEL` and `AGENT_MODEL` to Anthropic models available to your account. Do not commit `.env` or OAuth credentials.

Apply the [database migration](supabase/migrations/20261203204202_create_tables.sql) to a fresh development database, using the Supabase SQL editor or `psql`. For `psql`, use the same connection string as `.env`, set as `DATABASE_URL` in your shell:

~~~sh
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 \
  -f supabase/migrations/20261203204202_create_tables.sql
~~~

To load the policy files and try the synthetic evals:

~~~sh
uv run python -m scripts.seed_knowledge_base
uv run python -m evals.run_evals
~~~

The current settings class requires `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` and `GOOGLE_REFRESH_TOKEN` to be present even for these commands. For the seed and eval commands only, nonempty dummy values are enough: neither calls Gmail. The eval runner does call Claude, so it requires real Anthropic credentials and can incur API charges.

For the health endpoint:

~~~sh
uv run uvicorn app.main:app
curl http://127.0.0.1:8000/health
~~~

### Connect a test inbox

Use a **dedicated test Gmail inbox**. The worker can reply to existing inbox messages that are not marked `ai-processed`; it is not a dry run.

1. Enable the Gmail API for a Google Cloud project and download a Desktop app OAuth client as `credentials.json` in the repository root.
2. Run `uv run python -m scripts.get_refresh_token`. Use the printed OAuth values to replace the three `GOOGLE_` settings in `.env`.
3. Run `uv run python -m app.poller` and send a synthetic support email to the test inbox. Check the reply and, for a handoff example, the **needs-human** label.

## What the eval measures

The repo includes **18 synthetic cases**. The runner calls the decision function and checks two outputs separately: the selected **policy section** and the **reply vs. escalate** decision. It does not test Gmail delivery, attachment detection, reply wording or whether every statement is supported by the retrieved policy. No production accuracy figure is claimed.

## Data and deployment notes

This is a portfolio prototype. In Gmail mode, thread text is sent to the model provider and email bodies are stored in PostgreSQL. Use synthetic data for demos. Before connecting a real inbox, define access and retention policies, and review what may be sent to the model provider.
