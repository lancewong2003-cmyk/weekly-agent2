# Weekly Agent (Feishu + FastAPI + LangChain)

Production-ready MVP for weekly report management:

- Receive employee reports via Feishu bot webhook
- Rewrite free text into standard template with LangChain
- Detect missing fields and ask follow-up questions
- Store raw + structured reports in SQLite
- Send Friday reminders for missing submissions
- Generate and deliver management summary to boss in Feishu

## 1. Project Structure

```text
weekly-agent/
├── app.py
├── config.py
├── requirements.txt
├── README.md
├── agents
│   ├── rewrite_agent.py
│   ├── reminder_agent.py
│   └── summary_agent.py
├── services
│   ├── feishu_service.py
│   └── report_service.py
├── database
│   ├── db.py
│   └── models.py
├── scheduler
│   └── jobs.py
└── prompts
    ├── rewrite_prompt.txt
    └── summary_prompt.txt
```

## 2. Architecture

Employee -> Feishu Bot -> `/feishu/webhook` (FastAPI)

Pipeline:
1. Parse sender + text.
2. Rewrite to standardized format (LangChain).
3. Detect `MISSING` fields.
4. Save to `weekly_reports`.
5. If missing: send follow-up.
6. If all complete: generate summary and send to boss.

Scheduled:
1. Friday reminder job: notify employees with no report this week.
2. Friday 18:00 summary job: send summary even if not all reports arrived.

## 3. Database Schema

Initialized automatically on startup.

### `employees`
- `id` INTEGER PRIMARY KEY
- `name` TEXT NOT NULL
- `feishu_id` TEXT NOT NULL UNIQUE
- `team` TEXT

### `weekly_reports`
- `id` INTEGER PRIMARY KEY
- `employee_id` INTEGER NOT NULL
- `week` TEXT NOT NULL (`YYYY-Www`)
- `raw_text` TEXT NOT NULL
- `structured_text` TEXT NOT NULL
- `status` TEXT CHECK(`pending|missing_info|complete`)
- `created_at` TEXT NOT NULL
- UNIQUE(`employee_id`, `week`)

### `summary_dispatches`
- `id` INTEGER PRIMARY KEY
- `week` TEXT UNIQUE
- `status` TEXT CHECK(`pending|sent|failed`)
- `summary_text` TEXT
- `sent_at` TEXT

## 4. Feishu Integration Example

### Webhook endpoint
- `POST /feishu/webhook`

### Challenge verification payload
```json
{
  "challenge": "test_challenge_token"
}
```

### Message event payload (example)
```json
{
  "header": {"event_id": "evt_xxx"},
  "event": {
    "sender": {"sender_id": {"open_id": "ou_xxx"}},
    "message": {
      "message_type": "text",
      "content": "{\"text\":\"I finished API integration and bug fixes.\"}"
    }
  }
}
```

## 5. Local Run Instructions

1. Create virtual env and install dependencies:
```bash
cd weekly-agent
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

2. Create environment file:
```bash
copy .env.example .env
```

3. Fill required `.env` values:
- `LLM_PROVIDER=qwen`
- `QWEN_API_KEY`
- `QWEN_BASE_URL` (default: `https://dashscope.aliyuncs.com/compatible-mode/v1`)
- `QWEN_MODEL` (example: `qwen-plus`, `qwen-max`)
- `FEISHU_APP_ID`
- `FEISHU_APP_SECRET`
- `FEISHU_BOSS_CHAT_ID`

4. Start service:
```bash
uvicorn app:app --host 0.0.0.0 --port 8000 --reload
```

5. Expose endpoint to Feishu (ngrok or public server) and configure event subscription webhook URL:
- `https://<public-host>/feishu/webhook`

## 6. API Quick Check

Health:
```bash
curl http://127.0.0.1:8000/health
```

Weekly status:
```bash
curl http://127.0.0.1:8000/reports/status
```

## 7. Notes for Production Hardening

- Add Feishu event signature verification.
- Add idempotency by storing processed `event_id`.
- Add retries/dead-letter handling for Feishu send failures.
- Add admin APIs for employee profile management.
