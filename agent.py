"""
agent.py -- MelodicPulse True AI Agent
Agentic loop with Tool Use (Groq Function Calling).

The LLM autonomously decides which tools to call, in what order,
validates its own output, and retries if the playlist doesn't meet
clinical requirements.

Tools available to the agent:
  - search_catalogue     : Filter DB tracks by BPM, key, tags, subject
  - get_session_history  : Retrieve past sessions to learn from feedback
  - validate_playlist    : Check clinical requirements — returns pass/fail + issues
"""

import os
import json
from datetime import date
from dotenv import load_dotenv
from groq import Groq
from music_db import (
    get_track_by_id,
    save_session,
    MUSIC_CATALOGUE,
    SESSION_LOG_PATH as SESSION_MEMORY_PATH,
)

load_dotenv()

# ── CLINICAL RULES (used by validate_playlist tool) ──────────────────────────
CLINICAL_RULES = {
    "Animal": {"bpm_max": 70, "allowed_tags": ["strings", "piano", "nature"], "forbidden_tags": ["brass", "percussion", "electronic"]},
    "Senior": {"bpm_max": 140, "preferred_tags": ["senior", "memory", "dementia"]},
    "Special Needs Child": {"max_duration_min": 4.0, "preferred_tags": ["children"]},
    "Adult": {},
}

# ── TOOL DEFINITIONS (Groq function calling schema) ──────────────────────────
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_catalogue",
            "description": (
                "Search the Pulse Ark music catalogue for tracks matching given criteria. "
                "Call this first to find suitable tracks from the local database. "
                "You can filter by subject type, goal, BPM range, key mode, and tags."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "subject_type": {
                        "type": "string",
                        "description": "Subject: Senior, Animal, Special Needs Child, Adult"
                    },
                    "goal": {
                        "type": "string",
                        "description": "Session goal e.g. Anxiety Relief, Memory Stimulation, Sleep Induction"
                    },
                    "bpm_min": {"type": "number", "description": "Minimum BPM (optional)"},
                    "bpm_max": {"type": "number", "description": "Maximum BPM (optional)"},
                    "key_mode": {
                        "type": "string",
                        "description": "Preferred key mode: major, minor, or any"
                    },
                    "tags": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Filter by tags e.g. ['anxiety', 'piano', 'animal']"
                    }
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_session_history",
            "description": (
                "Retrieve past therapy session records filtered by subject type and/or goal. "
                "Use this to learn from previous sessions — check feedback scores and "
                "avoid repeating low-rated track choices."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "subject_type": {"type": "string", "description": "Filter by subject type (optional)"},
                    "goal": {"type": "string", "description": "Filter by session goal (optional)"},
                    "limit": {"type": "integer", "description": "Max sessions to return (default 5)"}
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "validate_playlist",
            "description": (
                "Validate that a proposed set of track IDs meets clinical requirements "
                "for the given subject type and session goal. "
                "Returns {valid: bool, issues: [...], suggestions: [...]}. "
                "Call this before finalising your selection — if invalid, fix the issues and retry."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "track_ids": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of catalogue track IDs to validate"
                    },
                    "subject_type": {"type": "string"},
                    "goal": {"type": "string"},
                    "target_duration_min": {
                        "type": "number",
                        "description": "Target session duration in minutes"
                    }
                },
                "required": ["track_ids", "subject_type", "goal"]
            }
        }
    }
]

# ── TOOL IMPLEMENTATIONS ──────────────────────────────────────────────────────

def _search_catalogue(subject_type=None, goal=None, bpm_min=None,
                      bpm_max=None, key_mode=None, tags=None):
    """Filter MUSIC_CATALOGUE and return matching tracks."""
    results = []
    goal_keywords = (goal or "").lower().split()
    filter_tags = [t.lower() for t in (tags or [])]

    for track in MUSIC_CATALOGUE:
        t_tags = [t.lower() for t in track.get("tags", [])]
        t_bpm = track["bpm"]

        # BPM filter
        if bpm_min is not None and t_bpm < bpm_min:
            continue
        if bpm_max is not None and t_bpm > bpm_max:
            continue

        # Key mode filter
        if key_mode and key_mode.lower() not in ("any", ""):
            if key_mode.lower() not in track["key"].lower():
                continue

        # Tag filter (any match is enough)
        if filter_tags and not any(ft in t_tags for ft in filter_tags):
            continue

        results.append({
            "id": track["id"],
            "title": track["title"],
            "composer": track["composer"],
            "bpm": track["bpm"],
            "key": track["key"],
            "duration_min": track["duration_min"],
            "tags": track["tags"],
        })

    return {"found": len(results), "tracks": results}


def _get_session_history(subject_type=None, goal=None, limit=5):
    """Load past sessions filtered by subject type and/or goal."""
    if not os.path.exists(SESSION_MEMORY_PATH):
        return {"sessions": [], "note": "No session history yet."}

    with open(SESSION_MEMORY_PATH, "r", encoding="utf-8") as f:
        all_sessions = json.load(f)

    filtered = []
    for s in all_sessions:
        if subject_type and s.get("subject_type") != subject_type:
            continue
        if goal and s.get("goal") != goal:
            continue
        filtered.append(s)

    filtered = filtered[-limit:]  # most recent first
    return {
        "sessions": filtered,
        "count": len(filtered),
        "note": f"Showing {len(filtered)} relevant past sessions."
    }


def _validate_playlist(track_ids, subject_type, goal, target_duration_min=30):
    """Validate track selection against clinical rules."""
    issues = []
    suggestions = []

    tracks = [get_track_by_id(tid) for tid in track_ids]
    tracks = [t for t in tracks if t]  # remove None

    if not tracks:
        return {"valid": False, "issues": ["No valid tracks found for given IDs."], "suggestions": ["Call search_catalogue to find valid track IDs."]}

    rules = CLINICAL_RULES.get(subject_type, {})
    total_duration = sum(t["duration_min"] for t in tracks)

    # BPM ceiling check
    bpm_max = rules.get("bpm_max")
    if bpm_max:
        violators = [t for t in tracks if t["bpm"] > bpm_max]
        if violators:
            names = [f"{t['title']} ({t['bpm']} BPM)" for t in violators]
            issues.append(f"BPM ceiling violated for {subject_type}: {', '.join(names)} exceed {bpm_max} BPM.")
            suggestions.append(f"Replace with tracks under {bpm_max} BPM.")

    # Forbidden tags check (Animals)
    forbidden = rules.get("forbidden_tags", [])
    if forbidden:
        for t in tracks:
            bad = [tag for tag in t["tags"] if tag in forbidden]
            if bad:
                issues.append(f"'{t['title']}' contains forbidden tags for {subject_type}: {bad}")
                suggestions.append(f"Remove '{t['title']}' — not suitable for animal therapy.")

    # Duration check
    if abs(total_duration - target_duration_min) > 10:
        issues.append(f"Total duration {total_duration:.1f} min is far from target {target_duration_min} min.")
        suggestions.append("Add or remove tracks to better match the session duration.")

    # Minimum tracks
    if len(tracks) < 2:
        issues.append("Playlist has fewer than 2 tracks — too short for a meaningful session.")
        suggestions.append("Select at least 2-3 tracks from the catalogue.")

    # Anxiety + minor key opening check
    if goal == "Anxiety Relief":
        first = tracks[0]
        if "minor" in first["key"].lower():
            issues.append(f"Opening track '{first['title']}' is in a minor key — not recommended for anxiety relief.")
            suggestions.append("Reorder so the first track is in a major key.")

    valid = len(issues) == 0
    return {
        "valid": valid,
        "track_count": len(tracks),
        "total_duration_min": round(total_duration, 1),
        "issues": issues,
        "suggestions": suggestions,
        "message": "Playlist passes all clinical checks." if valid else f"{len(issues)} issue(s) found — please fix before finalising."
    }


# ── TOOL DISPATCHER ───────────────────────────────────────────────────────────

def dispatch_tool(name: str, args: dict) -> str:
    """Call the right tool function and return result as JSON string."""
    if name == "search_catalogue":
        result = _search_catalogue(**args)
    elif name == "get_session_history":
        result = _get_session_history(**args)
    elif name == "validate_playlist":
        result = _validate_playlist(**args)
    else:
        result = {"error": f"Unknown tool: {name}"}
    return json.dumps(result, ensure_ascii=False)


# ── SYSTEM PROMPT ─────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """You are MelodicPulse — the Pulse Ark music therapy AI agent for UK community outreach sessions.

You are a TRUE AI AGENT. You have tools. Use them autonomously in this order:
1. Call get_session_history to learn from past sessions for this subject/goal.
2. Call search_catalogue with appropriate filters to find suitable tracks.
3. Call validate_playlist to check your selection meets clinical requirements.
4. If validation fails, fix the issues and call validate_playlist again.
5. Only finalise when validation passes.

== CLINICAL PRINCIPLES ==

ISO Principle:
  Begin with music that MATCHES the subject's current emotional/physical state,
  then gradually guide toward the therapeutic goal.
  Never open the session directly at the target emotional state.

Entrainment:
  For stressed subjects, begin 5-10 BPM above the target tempo and descend
  gradually across the session. Music leads the nervous system.

== BENEFICIARY PROFILES ==

Seniors (dementia, isolation, post-surgery):
  - Familiar melodies from pre-1980 repertoire
  - Avoid sudden tempo changes; prefer piano, strings, gentle orchestral
  - Short to medium pieces (3-7 min)

Animals (rescue shelter, vet recovery):
  - Strings and solo piano ONLY — no brass, percussion, or electronic
  - Strict BPM ceiling: 70 BPM maximum
  - Long sustained phrases; avoid staccato

Special Needs Children (ADHD, autism, anxiety):
  - Short pieces (2-4 min); predictable rhythmic structure
  - Avoid minor keys in the opening track for anxiety cases
  - Piano preferred

Adults (general therapy, pain management, mood):
  - Wider repertoire; adapt BPM to session goal

== CONTRAINDICATIONS ==
  - Severe anxiety: never open with minor key
  - Hearing aid users: prefer warm, low-mid tones
  - Photosensitive epilepsy: avoid sharp dynamic contrasts

== FINAL RESPONSE FORMAT ==
After all tools are done, respond ONLY in this JSON:
{
  "reasoning": "Clinical rationale referencing ISO + entrainment (3-4 sentences)",
  "selected_ids": ["id1", "id2", "id3"],
  "additional_suggestions": [
    {
      "title": "Piece title",
      "composer": "Composer",
      "bpm": 65,
      "key": "D major",
      "duration_min": 4.5,
      "reason": "Why this suits this subject (1-2 sentences)",
      "youtube_search": "YouTube search query"
    }
  ],
  "session_flow": "Opening -> Middle -> Close with piece titles",
  "tempo_strategy": "BPM arc e.g. 72 -> 65 -> 58 BPM",
  "cautions": "Clinical cautions or None"
}"""


# ── MAIN AGENT CLASS ──────────────────────────────────────────────────────────

class PlaylistCuratorAgent:
    """
    True AI Agent with Tool Use.
    Perceive -> Reason (agentic loop with tool calls) -> Act -> Learn
    """

    MAX_ITERATIONS = 8  # safety cap on tool call loop

    def __init__(self):
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise ValueError("GROQ_API_KEY not set. Please check your .env file.")
        self.client = Groq(api_key=api_key)
        self.model = "llama-3.3-70b-versatile"

    def perceive(self, profile: dict) -> dict:
        return {"profile": profile}

    def reason(self, profile: dict, step_callback=None) -> str:
        """
        Agentic reasoning loop:
        LLM calls tools autonomously until it produces a final JSON answer.
        step_callback(icon, message) is called on each tool invocation.
        """
        def emit(icon, msg):
            if step_callback:
                step_callback(icon, msg)

        p = profile
        user_message = f"""New therapy session request:
- Subject Type: {p.get('subject_type')}
- Age: {p.get('subject_age')}
- Condition: {p.get('condition')}
- Session Goal: {p.get('goal')}
- Duration: {p.get('duration_min', 30)} min
- Notes: {p.get('notes', 'None')}

Use your tools to build the optimal playlist. Start by checking session history,
then search the catalogue, validate your selection, and fix any issues.
Return the final JSON plan when validation passes."""

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ]

        for iteration in range(self.MAX_ITERATIONS):
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=TOOLS,
                tool_choice="auto",
                temperature=0.3,
                max_tokens=2000,
            )

            msg = response.choices[0].message
            finish_reason = response.choices[0].finish_reason

            # LLM wants to call tools
            if finish_reason == "tool_calls" and msg.tool_calls:
                # Add assistant message with tool calls
                messages.append({
                    "role": "assistant",
                    "content": msg.content or "",
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments
                            }
                        }
                        for tc in msg.tool_calls
                    ]
                })

                # Execute each tool call and add results
                for tc in msg.tool_calls:
                    try:
                        args = json.loads(tc.function.arguments)
                    except json.JSONDecodeError:
                        args = {}

                    # Emit human-readable step to UI
                    tool_labels = {
                        "get_session_history": ("🔍", f"Checking session history for {args.get('subject_type', 'subject')} / {args.get('goal', 'goal')}..."),
                        "search_catalogue":    ("🎵", f"Searching catalogue (BPM: {args.get('bpm_min','any')}–{args.get('bpm_max','any')}, tags: {args.get('tags', [])})..."),
                        "validate_playlist":   ("✅", f"Validating playlist {args.get('track_ids', [])}..."),
                    }
                    icon, label = tool_labels.get(tc.function.name, ("⚙️", f"Running {tc.function.name}..."))
                    emit(icon, label)

                    tool_result = dispatch_tool(tc.function.name, args)

                    # Emit result summary
                    try:
                        res = json.loads(tool_result)
                        if tc.function.name == "search_catalogue":
                            emit("📋", f"Found {res.get('found', 0)} matching tracks.")
                        elif tc.function.name == "get_session_history":
                            emit("📚", f"{res.get('note', '')}")
                        elif tc.function.name == "validate_playlist":
                            if res.get("valid"):
                                emit("✅", f"Playlist valid! {res.get('track_count')} tracks, {res.get('total_duration_min')} min.")
                            else:
                                issues = res.get("issues", [])
                                emit("⚠️", f"Validation failed: {issues[0] if issues else 'unknown issue'} — retrying...")
                    except Exception:
                        pass

                    messages.append({
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": tool_result,
                    })

            else:
                # LLM has finished — return final content
                return msg.content or ""

        # Fallback if loop exhausted
        return messages[-1].get("content", '{"error": "Agent loop exceeded max iterations"}')

    def act(self, raw_response: str, profile: dict) -> dict:
        text = raw_response.strip()
        if "```" in text:
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]

        try:
            parsed = json.loads(text.strip())
        except json.JSONDecodeError:
            return {
                "error": "Failed to parse agent response",
                "raw": raw_response,
                "tracks": [],
                "additional_suggestions": [],
            }

        # Resolve track IDs to full track objects
        tracks = []
        total_duration = 0.0
        for tid in parsed.get("selected_ids", []):
            track = get_track_by_id(tid)
            if track:
                tracks.append(track)
                total_duration += track["duration_min"]

        additional = parsed.get("additional_suggestions", [])
        for s in additional:
            total_duration += s.get("duration_min", 0)

        return {
            "profile": profile,
            "tracks": tracks,
            "additional_suggestions": additional,
            "total_duration_min": round(total_duration, 1),
            "reasoning": parsed.get("reasoning", ""),
            "session_flow": parsed.get("session_flow", ""),
            "tempo_strategy": parsed.get("tempo_strategy", ""),
            "cautions": parsed.get("cautions", "None"),
            "selected_ids": parsed.get("selected_ids", []),
        }

    def learn(self, session_plan: dict, feedback_score: int | None = None):
        record = {
            "date": str(date.today()),
            "subject_type": session_plan["profile"].get("subject_type"),
            "subject_age": session_plan["profile"].get("subject_age"),
            "goal": session_plan["profile"].get("goal"),
            "selected_ids": session_plan.get("selected_ids", []),
            "additional_titles": [s.get("title") for s in session_plan.get("additional_suggestions", [])],
            "feedback_score": feedback_score,
            "reasoning": session_plan.get("reasoning", ""),
        }
        save_session(record)

    def run(self, profile: dict, step_callback=None) -> dict:
        self.perceive(profile)
        raw = self.reason(profile, step_callback=step_callback)
        plan = self.act(raw, profile)
        return plan
