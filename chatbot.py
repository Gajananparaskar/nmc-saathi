"""
chatbot.py
----------
Multi-turn conversation manager. Stateless per HTTP request; conversation
state is kept in the browser session (passed back and forth as JSON) so
the Flask backend itself stays simple and horizontally scalable.

Conversation flow:
  1. User sends free-text complaint (any supported language).
  2. Pipeline extracts category / urgency / ward / location.
  3. If location is missing, bot asks for it (in the user's language).
  4. Once complete, complaint is saved and a tracking ID is returned.
  5. User can later type/paste a complaint ID (e.g. "NMC-...") to check status.
"""

import re
from nlp.pipeline import analyze
import database as db

RESPONSES = {
    "greet": {
        "en": "Hi! Please describe your civic complaint (water, roads, garbage, electricity, drainage, streetlight, stray animals). You can write in English, Hindi or Marathi.",
        "hi": "Namaste! Apni shikayat likhein (paani, sadak, kachra, bijli, naali, streetlight, aawara janwar). Aap Hindi, English ya Marathi me likh sakte hain.",
        "mr": "Namaskar! Tumchi takraar lihaa (paani, rasta, kachra, vij, gutter, streetlight, mokle prani). Tumhi Marathi, Hindi kinva English madhe lihu shakta.",
    },
    "ask_location": {
        "en": "Thanks. Could you tell me the ward number or a nearby landmark/area so we can route this correctly?",
        "hi": "Dhanyavaad. Kripya ward number ya paas ka koi landmark/ilaka batayein taaki hum sahi jagah bhej sakein.",
        "mr": "Dhanyavaad. Krupaya ward number kinva javalcha landmark/parisar sanga, jenekarun aamhi barobar pathvu shakto.",
    },
    "confirm": {
        "en": "Your complaint has been registered.",
        "hi": "Aapki shikayat darj kar li gayi hai.",
        "mr": "Tumchi takraar nondavali geli aahe.",
    },
    "status_not_found": {
        "en": "I couldn't find a complaint with that ID. Please check and try again.",
        "hi": "Is ID se koi shikayat nahi mili. Kripya check karke dobara try karein.",
        "mr": "Ya ID chi takraar sapadli nahi. Krupaya tapasun punha prayatna kara.",
    },
}

COMPLAINT_ID_RE = re.compile(r"NMC-\d{8}-\d{4}", re.IGNORECASE)


def _t(key, lang):
    return RESPONSES[key].get(lang, RESPONSES[key]["en"])


def handle_message(message: str, state: dict) -> dict:
    """
    state: {"stage": "start"|"awaiting_location"|"done", "pending": {...} }
    Returns: {"reply": str, "state": dict, "complaint_id": str|None, "analysis": dict|None}
    """
    state = state or {"stage": "start", "pending": None}
    message = (message or "").strip()

    # 1. Status lookup takes priority regardless of stage
    id_match = COMPLAINT_ID_RE.search(message)
    if id_match:
        complaint = db.get_complaint(id_match.group(0).upper())
        if not complaint:
            lang = "en"
            return {"reply": _t("status_not_found", lang), "state": state,
                    "complaint_id": None, "analysis": None}
        reply = (f"Status of {complaint['id']}: {complaint['status']}. "
                 f"Category: {complaint['category']}, Urgency: {complaint['urgency']}, "
                 f"Registered: {complaint['created_at']}.")
        return {"reply": reply, "state": {"stage": "start", "pending": None},
                "complaint_id": complaint["id"], "analysis": None}

    # 2. Continuing a conversation where we asked for location
    if state.get("stage") == "awaiting_location" and state.get("pending"):
        pending = state["pending"]
        # try to extract ward number or just take the raw text as location
        ward_match = re.search(r"\d{1,2}", message)
        location_text = message if not ward_match else None
        ward = int(ward_match.group(0)) if ward_match else pending.get("ward")
        location = pending.get("location") or location_text

        complaint_id = db.create_complaint(
            text=pending["text"], language=pending["language"],
            category=pending["category"], urgency=pending["urgency"],
            ward=ward, location=location,
        )
        lang = pending["language"]
        sla = db.SLA_DAYS.get(pending["category"], 7)
        reply = (f"{_t('confirm', lang)} ID: {complaint_id}. "
                 f"Category: {pending['category']} | Urgency: {pending['urgency']} | "
                 f"Expected resolution: ~{sla} days. "
                 f"Send this ID anytime to check status.")
        return {"reply": reply, "state": {"stage": "start", "pending": None},
                "complaint_id": complaint_id, "analysis": pending}

    # 3. Fresh complaint text
    if not message:
        return {"reply": _t("greet", "en"), "state": {"stage": "start", "pending": None},
                "complaint_id": None, "analysis": None}

    analysis = analyze(message)
    lang = analysis["language"]

    if not analysis["location"] and not analysis["ward"]:
        new_state = {"stage": "awaiting_location", "pending": analysis}
        return {"reply": _t("ask_location", lang), "state": new_state,
                "complaint_id": None, "analysis": analysis}

    complaint_id = db.create_complaint(
        text=analysis["text"], language=analysis["language"],
        category=analysis["category"], urgency=analysis["urgency"],
        ward=analysis["ward"], location=analysis["location"],
    )
    sla = db.SLA_DAYS.get(analysis["category"], 7)
    reply = (f"{_t('confirm', lang)} ID: {complaint_id}. "
             f"Category: {analysis['category']} | Urgency: {analysis['urgency']} | "
             f"Expected resolution: ~{sla} days. "
             f"Send this ID anytime to check status.")
    return {"reply": reply, "state": {"stage": "start", "pending": None},
            "complaint_id": complaint_id, "analysis": analysis}
