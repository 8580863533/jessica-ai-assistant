"""
autonomous.py — Autonomous Multi-Step Task Execution for Gilli AI
=================================================================
Gilli can now PLAN and EXECUTE complex multi-step workflows automatically.

WHY this is useful:
  Before: "Gilli, open YouTube, then set volume to 60, then take a screenshot"
          → You had to say each command separately.
  After:  Say it all at once → Gilli creates a plan and executes every step.

HOW it works:
  1. Gilli sends the task description to Groq LLM with a special system prompt
     that tells it to respond ONLY in JSON format.
  2. Groq returns a structured plan: [{"action": "open_website", "params": {...}}, ...]
  3. Gilli reads the plan aloud and then executes each step using existing skills.
  4. After each step, Gilli waits briefly for stability before the next step.

Supported actions:
  open_app, open_website, set_volume, set_brightness,
  type_text, take_screenshot, lock_screen, wait, speak

Safety: Gilli announces the plan BEFORE executing, so you can stop if needed.

Triggered by: "Plan and execute...", "Do the following tasks:", [TASK:...] tag
"""

from __future__ import annotations

import json
import re
import time
from typing import Optional

from config.settings import GROQ_API_KEY

# ── Planner System Prompt ─────────────────────────────────────────────────────
_PLANNER_PROMPT = """\
You are a task planner for an AI assistant called Gilli.
Your job: break down the user's request into simple, ordered, executable steps.

RESPOND ONLY with valid JSON. No text before or after. No markdown. Just JSON.

Format:
{
  "task_summary": "one-line description of what you're doing",
  "steps": [
    {"action": "action_name", "params": {"key": "value"}},
    ...
  ]
}

Available actions:
  open_app        params: {"app": "app_name"}
  open_website    params: {"url": "https://..."}
  set_volume      params: {"level": 0-100}
  set_brightness  params: {"level": 0-100}
  type_text       params: {"text": "text to type at cursor"}
  take_screenshot params: {}
  lock_screen     params: {}
  wait            params: {"seconds": 1-10}
  speak           params: {"text": "say something to the user"}

Rules:
  - Use real URLs (https://youtube.com, not "YouTube website").
  - Maximum 8 steps.
  - If you cannot automate the task with the above actions, return:
    {"task_summary": "Cannot automate", "steps": [{"action": "speak", "params": {"text": "Sorry, I can't automate that yet."}}]}
"""


def _parse_plan(raw: str) -> Optional[dict]:
    """
    Extract and parse the JSON plan from the LLM's response.
    Handles cases where the LLM wraps the JSON in extra text.
    """
    # Try direct JSON parse first
    try:
        return json.loads(raw.strip())
    except json.JSONDecodeError:
        pass

    # Try finding a JSON object anywhere in the text (handles markdown fences etc.)
    json_match = re.search(r'\{.*\}', raw, re.DOTALL)
    if json_match:
        try:
            return json.loads(json_match.group())
        except json.JSONDecodeError:
            pass

    return None  # Could not parse


def _execute_step(step: dict, speak_fn=None) -> str:
    """
    Execute a single step from the plan.

    Args:
        step:     Dict with keys 'action' and 'params'.
        speak_fn: Optional TTS function — used for 'speak' action steps.

    Returns:
        A short human-readable result string.
    """
    action = step.get("action", "").lower().strip()
    params = step.get("params", {})

    try:
        # ── open_app ──────────────────────────────────────────────────────────
        if action == "open_app":
            from skills.app_launcher import open_app
            return open_app(params.get("app", ""))

        # ── open_website ──────────────────────────────────────────────────────
        elif action == "open_website":
            from skills.system import open_website
            url = params.get("url", "")
            if url and not url.startswith("http"):
                url = "https://" + url
            return open_website(url)

        # ── set_volume ────────────────────────────────────────────────────────
        elif action == "set_volume":
            from skills.system import change_volume
            level = max(0, min(100, int(params.get("level", 50))))
            return change_volume(level)

        # ── set_brightness ────────────────────────────────────────────────────
        elif action == "set_brightness":
            from skills.system import change_brightness
            level = max(0, min(100, int(params.get("level", 70))))
            return change_brightness(level)

        # ── type_text ─────────────────────────────────────────────────────────
        elif action == "type_text":
            from skills.messenger import type_text
            return type_text(params.get("text", ""))

        # ── take_screenshot ───────────────────────────────────────────────────
        elif action == "take_screenshot":
            from skills.vision import capture_screenshot
            path = capture_screenshot()
            return f"Screenshot saved to {path}." if path else "Screenshot failed."

        # ── lock_screen ───────────────────────────────────────────────────────
        elif action == "lock_screen":
            from skills.system import lock_screen
            return lock_screen()

        # ── wait ──────────────────────────────────────────────────────────────
        elif action == "wait":
            seconds = max(1, min(10, int(params.get("seconds", 2))))
            time.sleep(seconds)
            return f"Waited {seconds} seconds."

        # ── speak ─────────────────────────────────────────────────────────────
        elif action == "speak":
            msg = params.get("text", "")
            if speak_fn and callable(speak_fn):
                speak_fn(msg)
            return msg

        else:
            return f"Unknown action: '{action}' — skipped."

    except Exception as e:
        return f"Step '{action}' failed: {e}"


def plan_and_execute(task_description: str, speak_fn=None) -> str:
    """
    Main function: decompose a task into steps and execute them automatically.

    Args:
        task_description: Natural language description of what to do.
                          Example: "Open Chrome, go to YouTube, set volume to 60"
        speak_fn:         TTS function (optional) — used to narrate progress.

    Returns:
        A summary string of what was accomplished.

    Example:
        result = plan_and_execute("Open Spotify and set volume to 70")
    """
    if not GROQ_API_KEY:
        return "I need my API key to plan tasks. Check your .env file."

    # ── Step 1: Ask Groq to generate a structured plan ────────────────────────
    try:
        from groq import Groq
        client = Groq(api_key=GROQ_API_KEY)

        response = client.chat.completions.create(
            model    = "llama-3.3-70b-versatile",
            messages = [
                {"role": "system", "content": _PLANNER_PROMPT},
                {"role": "user",   "content": f"Plan this task: {task_description}"}
            ],
            max_tokens  = 600,
            temperature = 0.1   # Very low — we want deterministic, structured output
        )

        raw  = response.choices[0].message.content or ""
        plan = _parse_plan(raw)

        if not plan or "steps" not in plan:
            return "I couldn't create a plan for that. Try breaking it into simpler parts."

    except Exception as e:
        return f"Planning failed: {e}"

    # ── Step 2: Announce the plan to the user ─────────────────────────────────
    steps        = plan.get("steps", [])
    task_summary = plan.get("task_summary", task_description)
    step_count   = len(steps)

    if step_count == 0:
        return "The plan came back empty. Please try again."

    announcement = (
        f"Here's my plan: {task_summary}. "
        f"I'll execute {step_count} step{'s' if step_count > 1 else ''} now."
    )
    print(f"[Task] Plan: {task_summary} ({step_count} steps)")
    if speak_fn and callable(speak_fn):
        speak_fn(announcement)

    # ── Step 3: Execute each step in order ───────────────────────────────────
    results = []
    for i, step in enumerate(steps, 1):
        action = step.get("action", "?")
        params = step.get("params", {})
        print(f"[Task] Step {i}/{step_count}: {action} | params={params}")

        result = _execute_step(step, speak_fn=speak_fn)
        results.append(result)
        print(f"[Task]   → {result}")

        # Brief pause between steps so each action has time to complete
        if i < step_count:
            time.sleep(0.8)

    # ── Step 4: Report completion ─────────────────────────────────────────────
    s = "s" if step_count > 1 else ""
    completion = f"All done! Completed {step_count} step{s}: {task_summary}."
    print(f"[Task] Completed. Results: {results}")
    return completion


# ── Quick self-test ───────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=== Autonomous Task Test ===\n")
    result = plan_and_execute(
        "Open Notepad and set the volume to 50 percent",
        speak_fn=print   # Use print as fake TTS for testing
    )
    print(f"\nFinal result: {result}")
