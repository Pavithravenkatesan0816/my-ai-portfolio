# Event Registration Insight & Mailer

## Problem and Dataset Source
Event coordinators need a quick way to see who registered and who attended, and to send
suitable follow-up emails. This app reads a registration CSV, calculates attendance and
feedback metrics with pandas, and uses AI only to draft email text and a short HOD report.
Dataset: synthetic data created by generate_data.py (no real students). Columns: reg_id,
event_name, department, year_of_study, registered_on, attended, feedback_score.

## AI Workflow and Prompts
1. Upload CSV (or use sample data) and validate it.
2. pandas computes all counts, rates and averages (per event and per department).
3. The user picks an email type, event and department. pandas computes the recipient count.
4. The AI receives only a prompt (no names, emails or raw data) and returns JSON with "subject" and "body".
5. Python checks the placeholders {name}, {event}, {department}, fills them, and blocks download on any failure.
6. For the HOD report, only the aggregated tables are sent to the AI.
All prompts are in prompts/prompts.md and as constants at the top of app.py.

## Model Used
openai/gpt-oss-20b via Groq API

## Test Results
See test-log.md. (Add a short summary here after testing: how many of the 10 tests passed and what failed.)

## Improvement and Re-test
Change made: (describe the one prompt change you applied, with the before and after text.)
Re-test: (describe how you re-tested and the honest results you recorded.)

Suggested change (MISSED_PROMPT) - replace this bullet:
`- Keep the body under 120 words, kind and encouraging, and mention that future events are coming.`
with these two:
`- Keep the body under 120 words, kind and encouraging, and mention that future events are coming.`
`- Do not blame or guilt the reader and do not guess why they were absent. Offer exactly one next step: reply to ask for the session notes.`

How to re-test: generate the we-missed-you email 5 times before and 5 times after the change (same event
and department). Record placeholder checks, word count, and whether any sentence blames the reader.
Write the results here exactly as observed.

## Responsible AI Checks
- All numbers come from pandas; AI writes text only.
- No names, email addresses or other contact details are sent to the API.
- Emails use only three placeholders, verified in Python before download.
- AI output is parsed as strict JSON and rejected if empty or invalid.
- The HOD report uses aggregated tables only, never raw rows or reg_id values.
- Every AI output must be reviewed by a person before use (tone, accuracy).
- Only synthetic data is used.

## Live App Link
(Paste your Streamlit Community Cloud URL here.)

## Run locally
1. `python -m venv .venv` and activate it
2. `pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and add your Groq key
4. `python generate_data.py`
5. `streamlit run app.py`
