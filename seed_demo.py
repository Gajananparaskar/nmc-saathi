"""Populate the DB with a handful of realistic complaints via the actual
chatbot pipeline (not inserted directly), so this also acts as an
end-to-end smoke test of language ID -> classification -> entity
extraction -> storage."""

import random
import database as db
from chatbot import handle_message

db.init_db()

samples = [
    "Sitabuldi me pichhle 5 din se paani nahi aa raha hai",
    "Big pothole on the main road near Dharampeth, causing accidents",
    "{loc} madhe gelya 3 divsanpasun kachra uchlala nahi, dhurgandhi yete".format(loc="Manewada"),
    "Electric pole near Sadar is sparking, very dangerous",
    "Drainage overflowing near Civil Lines, water on the road",
    "ward 12 me kai streetlight kharab hain",
    "Stray dogs chasing people near Gandhibagh, someone got bitten",
    "No water supply in Ambazari area for the last 7 days",
    "{loc} chi rasta pavsanantar puurna kharab jhali aahe".format(loc="Wardha Road"),
    "Garbage dump near Jaripatka overflowing, attracting stray animals",
]

for s in samples:
    state = {"stage": "start", "pending": None}
    result = handle_message(s, state)
    # if the bot asked for location (shouldn't happen since all samples
    # contain a gazetteer location), auto-supply ward as fallback
    if result["state"]["stage"] == "awaiting_location":
        result = handle_message(f"ward {random.randint(1,40)}", result["state"])
    print(result["reply"])

# randomize a few statuses so the dashboard looks realistic
all_c = db.all_complaints()
statuses = ["Registered", "In Progress", "Resolved", "Escalated"]
for c in all_c:
    if random.random() < 0.6:
        db.update_status(c["id"], random.choice(statuses))

print(f"\nSeeded {len(all_c)} complaints.")
