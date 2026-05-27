"""
music_db.py -- Pulse Ark Therapeutic Music Database
Manages session memory and the music catalogue.
"""

import json
import os
from datetime import datetime

# ------------------------------------------------------------------
# Therapeutic music catalogue
# Each track includes a youtube_url for in-app playback button.
# ------------------------------------------------------------------
MUSIC_CATALOGUE = [
    # -- Anxiety Relief --
    {"id": "c001", "title": "Clair de Lune",         "composer": "Debussy",       "bpm": 54,  "key": "Db major", "duration_min": 5.0, "tags": ["anxiety", "relaxation", "senior", "piano"],     "youtube_url": "https://www.youtube.com/watch?v=-Bxpm0EmOMU"},
    {"id": "c002", "title": "Gymnopedie No.1",        "composer": "Satie",         "bpm": 60,  "key": "D major",  "duration_min": 3.5, "tags": ["anxiety", "relaxation", "animal", "piano"],     "youtube_url": "https://www.youtube.com/watch?v=S-Xm7s9eGxU"},
    {"id": "c003", "title": "Air on the G String",    "composer": "Bach",          "bpm": 58,  "key": "D major",  "duration_min": 5.5, "tags": ["anxiety", "relaxation", "senior", "strings"],   "youtube_url": "https://www.youtube.com/watch?v=GMkmQlfOJDk"},
    {"id": "c004", "title": "Reverie",                "composer": "Debussy",       "bpm": 52,  "key": "F major",  "duration_min": 4.0, "tags": ["anxiety", "sleep", "animal", "piano"],           "youtube_url": "https://www.youtube.com/results?search_query=Debussy+Reverie+piano+classical"},

    # -- Dementia / Memory Stimulation --
    {"id": "d001", "title": "Fur Elise",              "composer": "Beethoven",     "bpm": 80,  "key": "A minor",  "duration_min": 3.0, "tags": ["dementia", "memory", "senior", "piano"],         "youtube_url": "https://www.youtube.com/watch?v=wfF0zHeU3Zs"},
    {"id": "d002", "title": "Waltz in B minor",       "composer": "Chopin",        "bpm": 132, "key": "B minor",  "duration_min": 4.5, "tags": ["dementia", "memory", "senior", "piano"],         "youtube_url": "https://www.youtube.com/results?search_query=Chopin+Waltz+B+minor+piano"},
    {"id": "d003", "title": "Canon in D",             "composer": "Pachelbel",     "bpm": 68,  "key": "D major",  "duration_min": 5.0, "tags": ["dementia", "memory", "senior", "strings"],       "youtube_url": "https://www.youtube.com/watch?v=Ptk_1Dc2iPY"},
    {"id": "d004", "title": "Ave Maria",              "composer": "Schubert",      "bpm": 60,  "key": "Bb major", "duration_min": 4.0, "tags": ["dementia", "emotion", "senior", "voice"],        "youtube_url": "https://www.youtube.com/results?search_query=Schubert+Ave+Maria+classical"},

    # -- Animal Therapy --
    {"id": "a001", "title": "The Swan",               "composer": "Saint-Saens",   "bpm": 50,  "key": "G major",  "duration_min": 3.5, "tags": ["animal", "calm", "strings", "nature"],           "youtube_url": "https://www.youtube.com/watch?v=eo2y23NVOg8"},
    {"id": "a002", "title": "Morning Mood",           "composer": "Grieg",         "bpm": 63,  "key": "E major",  "duration_min": 4.0, "tags": ["animal", "calm", "orchestral", "nature"],        "youtube_url": "https://www.youtube.com/watch?v=Zm3qdGyzRBw"},
    {"id": "a003", "title": "Aquarium",               "composer": "Saint-Saens",   "bpm": 60,  "key": "Ab major", "duration_min": 2.5, "tags": ["animal", "focus", "piano", "nature"],            "youtube_url": "https://www.youtube.com/results?search_query=Saint-Saens+Aquarium+Carnival+Animals"},
    {"id": "a004", "title": "Pastoral Symphony Mvt1", "composer": "Beethoven",     "bpm": 70,  "key": "F major",  "duration_min": 9.0, "tags": ["animal", "calm", "orchestral", "nature"],        "youtube_url": "https://www.youtube.com/results?search_query=Beethoven+Pastoral+Symphony+6+first+movement"},

    # -- Special Needs Children (Focus / Energy) --
    {"id": "k001", "title": "Allegro from Spring",    "composer": "Vivaldi",       "bpm": 120, "key": "E major",  "duration_min": 3.5, "tags": ["children", "focus", "energy", "strings"],       "youtube_url": "https://www.youtube.com/watch?v=AG2U_i_6jg4"},
    {"id": "k002", "title": "Turkish March",          "composer": "Mozart",        "bpm": 120, "key": "A minor",  "duration_min": 3.5, "tags": ["children", "focus", "energy", "piano"],          "youtube_url": "https://www.youtube.com/watch?v=qsoBpBuhb5o"},
    {"id": "k003", "title": "Bagatelle in A minor",   "composer": "Beethoven",     "bpm": 76,  "key": "A minor",  "duration_min": 2.5, "tags": ["children", "gentle", "focus", "piano"],          "youtube_url": "https://www.youtube.com/results?search_query=Beethoven+Bagatelle+A+minor+Fur+Elise+piano"},
    {"id": "k004", "title": "Minuet in G",            "composer": "Bach",          "bpm": 88,  "key": "G major",  "duration_min": 2.0, "tags": ["children", "gentle", "focus", "piano"],          "youtube_url": "https://www.youtube.com/results?search_query=Bach+Minuet+G+major+piano"},

    # -- Energy / Mood Uplift --
    {"id": "e001", "title": "Ode to Joy",             "composer": "Beethoven",     "bpm": 84,  "key": "D major",  "duration_min": 4.0, "tags": ["energy", "uplift", "senior", "orchestral"],      "youtube_url": "https://www.youtube.com/watch?v=uooe16ILaPo"},
    {"id": "e002", "title": "Radetzky March",         "composer": "Strauss",       "bpm": 116, "key": "Bb major", "duration_min": 4.5, "tags": ["energy", "uplift", "senior", "orchestral"],      "youtube_url": "https://www.youtube.com/results?search_query=Strauss+Radetzky+March+orchestra"},
    {"id": "e003", "title": "Spring Allegro",         "composer": "Vivaldi",       "bpm": 120, "key": "E major",  "duration_min": 3.5, "tags": ["energy", "uplift", "animal", "strings"],         "youtube_url": "https://www.youtube.com/watch?v=AG2U_i_6jg4"},

    # -- Sleep Induction --
    {"id": "s001", "title": "Nocturne Op.9 No.2",     "composer": "Chopin",        "bpm": 66,  "key": "Eb major", "duration_min": 4.5, "tags": ["sleep", "relaxation", "animal", "piano"],       "youtube_url": "https://www.youtube.com/watch?v=9E6b3swbnWg"},
    {"id": "s002", "title": "Lullaby",                "composer": "Brahms",        "bpm": 56,  "key": "Eb major", "duration_min": 2.5, "tags": ["sleep", "relaxation", "children", "voice"],     "youtube_url": "https://www.youtube.com/results?search_query=Brahms+Lullaby+Wiegenlied+classical"},
    {"id": "s003", "title": "Moonlight Sonata Mvt1",  "composer": "Beethoven",     "bpm": 54,  "key": "C# minor", "duration_min": 6.0, "tags": ["sleep", "relaxation", "senior", "piano"],       "youtube_url": "https://www.youtube.com/watch?v=sbTVZMJ9Z2I"},
]


def get_catalogue_summary() -> str:
    """Generate a music catalogue summary text to pass to the agent."""
    lines = []
    for t in MUSIC_CATALOGUE:
        lines.append(
            f"[{t['id']}] {t['title']} ({t['composer']}) | "
            f"BPM:{t['bpm']} | Key:{t['key']} | {t['duration_min']}min | "
            f"tags:{','.join(t['tags'])}"
        )
    return "\n".join(lines)


def get_track_by_id(track_id: str) -> dict | None:
    for t in MUSIC_CATALOGUE:
        if t["id"] == track_id:
            return t
    return None


# ------------------------------------------------------------------
# Session memory -- persisted to JSON file
# ------------------------------------------------------------------
SESSION_LOG_PATH = os.path.join(os.path.dirname(__file__), "session_memory.json")


def load_session_memory() -> list:
    if os.path.exists(SESSION_LOG_PATH):
        with open(SESSION_LOG_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def save_session(session: dict):
    memory = load_session_memory()
    session["saved_at"] = datetime.now().isoformat()
    memory.append(session)
    with open(SESSION_LOG_PATH, "w", encoding="utf-8") as f:
        json.dump(memory, f, ensure_ascii=False, indent=2)


def get_past_sessions_summary(limit: int = 5) -> str:
    memory = load_session_memory()
    if not memory:
        return "No previous sessions."
    recent = memory[-limit:]
    lines = []
    for s in recent:
        lines.append(
            f"- {s.get('date','?')} | {s.get('subject_type','?')} age {s.get('subject_age','?')} | "
            f"goal:{s.get('goal','?')} | tracks:{', '.join(s.get('selected_ids',[]))}"
        )
    return "\n".join(lines)
