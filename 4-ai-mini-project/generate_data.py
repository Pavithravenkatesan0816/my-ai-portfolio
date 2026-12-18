import os
import random
from datetime import date, timedelta

import pandas as pd

random.seed(42)

# (event name, event date)
EVENTS = [
    ("AI Workshop", date(2025, 8, 10)),
    ("Hackathon 2025", date(2025, 8, 30)),
    ("Resume Building Session", date(2025, 9, 12)),
    ("Robotics Demo Day", date(2025, 9, 27)),
    ("Alumni Meet", date(2025, 10, 11)),
    ("Cloud Computing Seminar", date(2025, 10, 25)),
    ("Cyber Security Talk", date(2025, 11, 8)),  # will have ZERO attendees
]
ZERO_ATTENDEE_EVENT = "Cyber Security Talk"
DEPARTMENTS = ["CSE", "ECE", "MECH", "CIVIL", "EEE", "IT"]
ROWS_PER_EVENT = 25

rows = []
for event, event_date in EVENTS:
    for _ in range(ROWS_PER_EVENT):
        attended = "No" if event == ZERO_ATTENDEE_EVENT else random.choices(["Yes", "No"], [70, 30])[0]
        if attended == "Yes":
            # about 10% of attendees leave feedback blank
            score = "" if random.random() < 0.10 else random.choices([1, 2, 3, 4, 5], [3, 7, 20, 40, 30])[0]
        else:
            score = ""  # absentees always blank
        rows.append({
            "event_name": event,
            "department": random.choice(DEPARTMENTS),
            "year_of_study": random.randint(1, 4),
            "registered_on": (event_date - timedelta(days=random.randint(1, 20))).isoformat(),
            "attended": attended,
            "feedback_score": score,
        })

# exactly one registration for a department (small-sample edge case)
rows.append({
    "event_name": "AI Workshop",
    "department": "BIO",
    "year_of_study": 2,
    "registered_on": date(2025, 8, 1).isoformat(),
    "attended": "Yes",
    "feedback_score": 5,
})

random.shuffle(rows)
for i, row in enumerate(rows, start=1):
    row["reg_id"] = f"REG{i:04d}"

df = pd.DataFrame(rows)[["reg_id", "event_name", "department", "year_of_study",
                         "registered_on", "attended", "feedback_score"]]

os.makedirs("data", exist_ok=True)
df.to_csv("data/event_registrations.csv", index=False)
print(f"Created data/event_registrations.csv with {len(df)} rows")
