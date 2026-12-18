# Test Log

| Test # | Input | Expected | Actual | Pass/Fail | Notes |
|---|---|---|---|---|---|
| 1 | Normal: tick "Use sample data" (generated CSV) | Preview shows rows; no errors; overall metrics match a manual pandas/Excel count | | | |
| 2 | Normal: sample data, no filters, compare event and department tables with manual calculation | registrations, attended, absent, attendance rate and avg feedback match | | | |
| 3 | Normal: filter to one event and one department | Metrics, tables and charts update to the filtered rows only | | | |
| 4 | Normal: Thank-you email, event with attendees, any department with attendees | Recipient count > 0; email generated; all placeholder checks PASS; download enabled | | | |
| 5 | Normal: We-missed-you email, event and department with absentees | Recipient count > 0; email generated; all checks PASS; download enabled | | | |
| 6 | Normal: Invite email with a typed new event name, then generate HOD report and download both | Invite preview shows typed event name in place of {event}; report is one paragraph using table numbers only; both .txt downloads work | | | |
| 7 | Edge: Thank-you email for "Cyber Security Talk" (zero attendees) | Rate 0%, feedback N/A in table; st.info shown; no API call; no email generated | | | |
| 8 | Edge: sample data, check department table for BIO (1 registration) | BIO row is shown with a "small sample" note; app does not crash | | | |
| 9 | Invalid: upload an empty (0 byte) CSV file | st.error "The file is empty."; app stops | | | |
| 10 | Invalid: upload a CSV with wrong columns (e.g. id,name,score) | st.error listing the missing required columns; app stops | | | |
