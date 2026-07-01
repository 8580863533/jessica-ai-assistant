import json
import os

PROFILE_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "user_profile.json")

def load_profile() -> dict:
    if not os.path.exists(PROFILE_PATH):
        return {}
    try:
        with open(PROFILE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def save_profile_value(key: str, value: str) -> None:
    profile = load_profile()
    profile[key.strip().lower()] = value.strip()
    try:
        with open(PROFILE_PATH, "w", encoding="utf-8") as f:
            json.dump(profile, f, indent=4, ensure_ascii=False)
    except Exception as e:
        print(f"Error saving profile: {e}")

def get_profile_summary() -> str:
    profile = load_profile()
    if not profile:
        return "No personal details about the user are saved yet."
    
    summary = "Remembered facts about the user:\n"
    for k, v in profile.items():
        summary += f"- {k}: {v}\n"
    return summary
