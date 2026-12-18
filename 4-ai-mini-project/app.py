import json
import os
import re
import subprocess
import sys

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from groq import Groq

# ---------------------------------------------------------------
# PROMPTS (named constants). The AI never receives names, emails
# or raw data. Emails use only {name}, {event}, {department}.
# ---------------------------------------------------------------
THANKYOU_PROMPT = """You are writing a short, warm thank-you email from a college event coordinator to students who ATTENDED an event.
Rules:
- Use ONLY these three placeholders, written exactly like this: {name}, {event}, {department}.
- Use each of the three placeholders at least once (subject and body together).
- Do not invent any other placeholder. Do not use square brackets or curly braces for anything else.
- Do not include real names, email addresses, phone numbers or links.
- Keep the body under 120 words, friendly and professional, and say that feedback is welcome.
- Sign off as: The Event Coordination Team
- Return ONLY raw JSON with exactly two keys: "subject" and "body". No markdown, no code fences, no extra text."""

MISSED_PROMPT = """You are writing a short, friendly we-missed-you email from a college event coordinator to students who registered for an event but did NOT attend.
Rules:
- Use ONLY these three placeholders, written exactly like this: {name}, {event}, {department}.
- Use each of the three placeholders at least once (subject and body together).
- Do not invent any other placeholder. Do not use square brackets or curly braces for anything else.
- Do not include real names, email addresses, phone numbers or links.
- Keep the body under 120 words, kind and encouraging, and mention that future events are coming.
- Sign off as: The Event Coordination Team
- Return ONLY raw JSON with exactly two keys: "subject" and "body". No markdown, no code fences, no extra text."""

INVITE_PROMPT = """You are writing a short, enthusiastic invitation email from a college event coordinator to students about an UPCOMING event.
Rules:
- Use ONLY these three placeholders, written exactly like this: {name}, {event}, {department}.
- Use each of the three placeholders at least once (subject and body together).
- Do not invent any other placeholder. Do not use square brackets or curly braces for anything else (no date or venue placeholders; do not mention a date or venue).
- Do not include real names, email addresses, phone numbers or links.
- Keep the body under 120 words, welcoming and professional, with a call to register with the event team.
- Sign off as: The Event Coordination Team
- Return ONLY raw JSON with exactly two keys: "subject" and "body". No markdown, no code fences, no extra text."""

REPORT_PROMPT = """You are helping a college event coordinator write a report for the Head of Department (HOD).
Below are two aggregated tables (by event and by department) already calculated with pandas.
Rules:
- Write exactly ONE paragraph of 90 to 140 words in plain text (no bullet points, no headings, no markdown).
- Use ONLY the numbers shown in the tables. Do not calculate new numbers and do not invent facts.
- Mention the strongest and weakest events by attendance rate, and note any event with no attendees or any small-sample department if present.
- Treat "N/A" as "no feedback available".
- End with one practical suggestion for improving attendance."""

# ---------------------------------------------------------------
# CONSTANTS
# ---------------------------------------------------------------
MODEL = "openai/gpt-oss-20b"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SAMPLE_PATH = os.path.join(BASE_DIR, "data", "event_registrations.csv")
GENERATOR_PATH = os.path.join(BASE_DIR, "generate_data.py")
REQUIRED_COLS = ["reg_id", "event_name", "department", "year_of_study",
                 "registered_on", "attended", "feedback_score"]
PLACEHOLDERS = ["{name}", "{event}", "{department}"]
EMAIL_TYPES = {
    "Thank-you (attended)": THANKYOU_PROMPT,
    "We-missed-you (absent)": MISSED_PROMPT,
    "Invite (new event)": INVITE_PROMPT,
}
METRIC_COLS = ["registrations", "attended_count", "absent_count",
               "attendance_rate", "avg_feedback", "note"]

st.set_page_config(page_title="Event Registration Insight & Mailer", layout="wide")
st.title("Event Registration Insight & Mailer")


# ---------------------------------------------------------------
# API KEY (st.secrets in try/except, else .env)
# ---------------------------------------------------------------
def get_api_key():
    key = None
    try:
        key = st.secrets["GROQ_API_KEY"]
    except Exception:
        key = None
    if not key:
        load_dotenv()
        key = os.getenv("GROQ_API_KEY")
    return key


API_KEY = get_api_key()
if not API_KEY:
    st.error("GROQ_API_KEY is missing. Add it to .streamlit/secrets.toml or a .env file.")
    st.stop()


# ---------------------------------------------------------------
# HELPER FUNCTIONS
# ---------------------------------------------------------------
def ensure_sample_data():
    """Make sure the sample CSV exists. If it is missing, run generate_data.py.
    Return (ok, error_message)."""
    if os.path.exists(SAMPLE_PATH):
        return True, None
    if not os.path.exists(GENERATOR_PATH):
        return False, "generate_data.py was not found, so the sample data cannot be created."
    try:
        os.makedirs(os.path.dirname(SAMPLE_PATH), exist_ok=True)
        result = subprocess.run(
            [sys.executable, GENERATOR_PATH],
            cwd=BASE_DIR,
            capture_output=True,
            text=True,
            timeout=60,
        )
    except Exception as e:
        return False, f"Could not run generate_data.py: {e}"
    if result.returncode != 0:
        return False, f"generate_data.py failed: {result.stderr.strip()[-300:]}"
    if not os.path.exists(SAMPLE_PATH):
        return False, "generate_data.py ran but did not create data/event_registrations.csv."
    return True, None


def ask_groq(prompt):
    """Return (text, error_message). Never raises."""
    try:
        client = Groq(api_key=API_KEY)
        resp = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.4,
        )
        text = resp.choices[0].message.content
        return (text or ""), None
    except Exception as e:
        return None, f"Groq API error: {e}"


def strip_fences(text):
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.I)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


def parse_email_json(raw):
    """Return (dict, error). Rejects missing or empty subject/body."""
    text = strip_fences(raw)
    data = None
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.S)  # try the first {...} block
        if match:
            try:
                data = json.loads(match.group(0))
            except json.JSONDecodeError:
                data = None
    if not isinstance(data, dict):
        return None, "The AI did not return valid JSON."
    subject, body = data.get("subject"), data.get("body")
    if not isinstance(subject, str) or not isinstance(body, str):
        return None, 'JSON must contain text values for "subject" and "body".'
    if not subject.strip() or not body.strip():
        return None, "The AI returned an empty subject or body."
    return {"subject": subject.strip(), "body": body.strip()}, None


def check_placeholders(subject, body):
    """Return (present dict, list of unknown {..} or [..] items)."""
    text = subject + "\n" + body
    present = {p: (p in text) for p in PLACEHOLDERS}
    found = re.findall(r"\{[^{}]*\}|\[[^\[\]]*\]", text)
    unknown = sorted({f for f in found if f not in PLACEHOLDERS})
    return present, unknown


def fill_placeholders(text, values):
    for key, val in values.items():
        text = text.replace(key, val)
    return text


def compute_metrics(data, group_col):
    """All numbers are calculated here in pandas."""
    rows = []
    for name, g in data.groupby(group_col):
        regs = len(g)
        attended = int((g["attended_clean"] == "Yes").sum())
        absent = int((g["attended_clean"] == "No").sum())
        rate = attended / regs if regs else 0.0
        fb = g.loc[g["attended_clean"] == "Yes", "score_clean"].mean()  # NaN if none
        note = "small sample" if regs == 1 else ""
        rows.append([name, regs, attended, absent, rate, fb, note])
    return pd.DataFrame(rows, columns=[group_col] + METRIC_COLS)


def format_table(table):
    d = table.copy()
    d["attendance_rate"] = (d["attendance_rate"] * 100).round(1).astype(str) + "%"
    d["avg_feedback"] = d["avg_feedback"].apply(lambda x: "N/A" if pd.isna(x) else f"{x:.2f}")
    return d


def show_group(title, table, key_col):
    st.subheader(title)
    if table.empty:
        st.info("No data for the selected filters.")
        return
    st.dataframe(format_table(table), use_container_width=True)
    if (table["note"] == "small sample").any():
        small = ", ".join(table.loc[table["note"] == "small sample", key_col].astype(str))
        st.caption(f"Small sample (only 1 registration): {small}. Interpret with care.")
    c1, c2 = st.columns(2)
    with c1:
        st.caption("Attendance rate")
        st.bar_chart(table.set_index(key_col)["attendance_rate"])
    with c2:
        st.caption("Average feedback (attendees only)")
        fb = table.dropna(subset=["avg_feedback"]).set_index(key_col)["avg_feedback"]
        if fb.empty:
            st.info("No feedback available.")
        else:
            st.bar_chart(fb)


# ---------------------------------------------------------------
# 1. UPLOAD
# ---------------------------------------------------------------
st.header("1. Upload registration data")
use_sample = st.checkbox("Use sample data")
uploaded = st.file_uploader("Upload event_registrations.csv", type=["csv"])

if use_sample:
    ok, gen_err = ensure_sample_data()
    if not ok:
        st.error(gen_err)
        st.stop()
    source = SAMPLE_PATH
elif uploaded is not None:
    source = uploaded
else:
    st.info("Upload a CSV file or tick 'Use sample data' to begin.")
    st.stop()

# ---------------------------------------------------------------
# 2. VALIDATE
# ---------------------------------------------------------------
df = None
load_error = None
try:
    df = pd.read_csv(source, dtype=str)
except pd.errors.EmptyDataError:
    load_error = "The file is empty."
except Exception as e:
    load_error = f"The file could not be read: {e}"
if load_error:
    st.error(load_error)
    st.stop()

df.columns = df.columns.str.strip()
missing_cols = [c for c in REQUIRED_COLS if c not in df.columns]
if missing_cols:
    st.error(f"Missing required column(s): {', '.join(missing_cols)}")
    st.stop()
if df.empty:
    st.error("The file has headers but no data rows.")
    st.stop()

df = df[REQUIRED_COLS].copy()
for col in ["event_name", "department"]:
    df[col] = df[col].fillna("Unknown").astype(str).str.strip().replace("", "Unknown")
df["reg_id"] = df["reg_id"].astype(str).str.strip()

st.subheader("Preview")
st.dataframe(df.head(20), use_container_width=True)
st.caption(f"Showing first 20 of {len(df)} rows.")

# dates
df["registered_on_clean"] = pd.to_datetime(df["registered_on"], errors="coerce")
bad_dates = int(df["registered_on_clean"].isna().sum())
if bad_dates:
    st.warning(f"{bad_dates} row(s) have a missing or invalid registered_on date.")

# duplicate reg_id
dup_ids = int(df["reg_id"].duplicated().sum())
if dup_ids:
    st.warning(f"{dup_ids} duplicate reg_id value(s) found. Rows are kept in the counts.")

# year of study
years = pd.to_numeric(df["year_of_study"], errors="coerce")
bad_years = int((~years.between(1, 4)).sum())
if bad_years:
    st.warning(f"{bad_years} row(s) have year_of_study outside 1-4 or missing.")

# attended (ignore case and spaces)
att_raw = df["attended"].astype(str).str.strip().str.lower()
df["attended_clean"] = att_raw.map({"yes": "Yes", "no": "No"})
bad_att = int(df["attended_clean"].isna().sum())
if bad_att:
    st.warning(f"{bad_att} row(s) have an attended value other than Yes/No. "
               "They are excluded from all metrics.")

# feedback score (outside 1-5 treated as blank)
score_num = pd.to_numeric(df["feedback_score"], errors="coerce")
nonblank = df["feedback_score"].notna() & (df["feedback_score"].astype(str).str.strip() != "")
bad_scores = int((nonblank & ~score_num.between(1, 5)).sum())
if bad_scores:
    st.warning(f"{bad_scores} feedback score(s) are not a number from 1 to 5. Treated as blank.")
df["score_clean"] = score_num.where(score_num.between(1, 5))

valid = df[df["attended_clean"].notna()].copy()
if valid.empty:
    st.error("No rows with a valid attended value (Yes/No). Cannot continue.")
    st.stop()

# ---------------------------------------------------------------
# 3. DASHBOARD
# ---------------------------------------------------------------
st.header("2. Dashboard")
all_events = sorted(valid["event_name"].unique())
all_depts = sorted(valid["department"].unique())

f1, f2 = st.columns(2)
with f1:
    sel_events = st.multiselect("Filter by event", all_events, default=all_events)
with f2:
    sel_depts = st.multiselect("Filter by department", all_depts, default=all_depts)

filtered = valid[valid["event_name"].isin(sel_events) & valid["department"].isin(sel_depts)]

event_table = compute_metrics(filtered, "event_name")
dept_table = compute_metrics(filtered, "department")

if filtered.empty:
    st.warning("No rows match the selected filters.")
else:
    total = len(filtered)
    n_att = int((filtered["attended_clean"] == "Yes").sum())
    n_abs = int((filtered["attended_clean"] == "No").sum())
    rate = n_att / total
    avg_fb = filtered.loc[filtered["attended_clean"] == "Yes", "score_clean"].mean()
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Registrations", total)
    m2.metric("Attended", n_att)
    m3.metric("Absent", n_abs)
    m4.metric("Attendance rate", f"{rate:.1%}")
    m5.metric("Avg feedback", "N/A" if pd.isna(avg_fb) else f"{avg_fb:.2f}")

show_group("By event", event_table, "event_name")
show_group("By department", dept_table, "department")

# ---------------------------------------------------------------
# 4. EMAIL DRAFTER
# ---------------------------------------------------------------
st.header("3. Email drafter")
email_type = st.selectbox("Email type", list(EMAIL_TYPES.keys()))
prompt = EMAIL_TYPES[email_type]
dept_choice = st.selectbox("Department", all_depts)
name_value = st.text_input("Value for {name}", value="Participant").strip() or "Participant"

is_invite = email_type.startswith("Invite")
can_generate = False
if is_invite:
    event_choice = st.text_input("New event name").strip()
    can_generate = bool(event_choice)
    if not can_generate:
        st.info("Type the new event name to enable the invite email.")
else:
    event_choice = st.selectbox("Event", all_events)
    status = "Yes" if email_type.startswith("Thank-you") else "No"
    recipients = int(((valid["event_name"] == event_choice)
                      & (valid["department"] == dept_choice)
                      & (valid["attended_clean"] == status)).sum())
    st.metric("Recipients (calculated in pandas)", recipients)
    if recipients == 0:
        if status == "Yes":
            st.info("No attendees for this event and department, so no thank-you email is needed.")
        else:
            st.info("No absentees for this event and department, so no we-missed-you email is needed.")
    else:
        can_generate = True

if can_generate and st.button("Generate email"):
    with st.spinner("Asking the AI..."):
        raw, err = ask_groq(prompt)
    if err:
        st.error(err)
    elif not raw.strip():
        st.warning("The API returned an empty result. Please try again.")
    else:
        parsed, perr = parse_email_json(raw)
        if perr:
            st.warning(f"Invalid AI output: {perr} Please try again.")
        else:
            st.session_state["email"] = {
                "type": email_type, "event": event_choice, "department": dept_choice,
                "subject": parsed["subject"], "body": parsed["body"],
            }

email = st.session_state.get("email")
if email:
    st.subheader(f"Email preview: {email['type']}")
    st.caption("Reminder: read the draft and check that the tone fits this group before sending.")

    present, unknown = check_placeholders(email["subject"], email["body"])
    values = {"{name}": name_value, "{event}": email["event"], "{department}": email["department"]}
    final_subject = fill_placeholders(email["subject"], values)
    final_body = fill_placeholders(email["body"], values)
    remaining = [p for p in PLACEHOLDERS if p in (final_subject + final_body)]

    checks = [(f"{p} is present", present[p]) for p in PLACEHOLDERS]
    checks.append(("No unknown placeholders ({...} or [...])", not unknown))
    checks.append(("All placeholders filled (none remain)", not remaining))

    st.markdown("**Placeholder checks**")
    for label, ok in checks:
        if ok:
            st.success(f"PASS: {label}")
        else:
            st.error(f"FAIL: {label}")
    if unknown:
        st.caption(f"Unknown placeholders found: {', '.join(unknown)}")

    st.markdown(f"**Subject:** {final_subject}")
    st.text(final_body)

    if all(ok for _, ok in checks):
        st.download_button(
            "Download email (.txt)",
            data=f"Subject: {final_subject}\n\n{final_body}\n",
            file_name="email.txt",
            mime="text/plain",
        )
    else:
        st.error("Download blocked: fix the failed checks (generate the email again).")

# ---------------------------------------------------------------
# 5. HOD REPORT
# ---------------------------------------------------------------
st.header("4. HOD report")
st.caption("Uses only the aggregated tables above (filters applied). No raw rows or reg_id values are sent.")
if event_table.empty:
    st.info("No data to summarise. Adjust the filters.")
elif st.button("Generate HOD report"):
    report_input = (
        REPORT_PROMPT
        + "\n\nEVENT TABLE:\n" + format_table(event_table).to_string(index=False)
        + "\n\nDEPARTMENT TABLE:\n" + format_table(dept_table).to_string(index=False)
    )
    with st.spinner("Asking the AI..."):
        raw, err = ask_groq(report_input)
    if err:
        st.error(err)
    else:
        text = strip_fences(raw or "")
        if not text:
            st.warning("The API returned an empty report. Please try again.")
        else:
            st.session_state["report"] = text

report = st.session_state.get("report")
if report:
    st.subheader("Report preview")
    st.write(report)
    st.caption("Check every number against the tables before using this report.")
    st.download_button("Download report (.txt)", data=report + "\n",
                       file_name="hod_report.txt", mime="text/plain")

st.divider()
st.caption("All numbers come from pandas. AI writes text only. No contact details are sent to the API. "
           "Review all AI output before use. Use synthetic data only.")
