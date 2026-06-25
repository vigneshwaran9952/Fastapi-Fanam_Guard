"""
LTM Service - Long Term Memory Management
FastAPI Compatible Version

Handles persistent chat session storage and retrieval.
"""

import json
import os
from datetime import datetime
from typing import List, Tuple, Dict, Optional


# ============================================================
# SAVE SESSION
# ============================================================

def save_to_ltm(filepath: str, chat_history: List, username: str) -> None:

    if not chat_history or not filepath:
        return

    history_folder = os.path.dirname(filepath)
    os.makedirs(history_folder, exist_ok=True)

    stm_context = extract_stm_from_history(chat_history)
    title = generate_session_title(chat_history)

    session_data = {
        "title": title,
        "username": username,
        "timestamp": datetime.utcnow().isoformat(),
        "last_updated": datetime.utcnow().isoformat(),
        "chat_history": chat_history,
        "stm_context": stm_context,
        "version": "1.0"
    }

    try:
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(session_data, f, indent=4, ensure_ascii=False)
    except Exception as e:
        print(f"LTM Save Error: {e}")


# ============================================================
# LOAD SESSION
# ============================================================

def load_from_ltm(filepath: str) -> Tuple[List, List]:

    try:
        with open(filepath, "r", encoding="utf-8") as f:
            session_data = json.load(f)

        chat_history = session_data.get("chat_history", [])
        stm_context = session_data.get("stm_context", [])

        if not stm_context and chat_history:
            stm_context = extract_stm_from_history(chat_history)

        return chat_history, stm_context

    except Exception as e:
        print(f"LTM Load Error: {e}")
        return [], []


# ============================================================
# EXTRACT STM
# ============================================================

def extract_stm_from_history(chat_history: List, max_turns: int = 5) -> List[Dict]:

    stm_context = []
    i = 0

    while i < len(chat_history) - 1:
        user_msg = chat_history[i]
        assistant_msg = chat_history[i + 1]

        user_content = (
            user_msg.get("content")
            if isinstance(user_msg, dict)
            else user_msg[1] if isinstance(user_msg, tuple)
            else str(user_msg)
        )

        assistant_content = (
            assistant_msg.get("content")
            if isinstance(assistant_msg, dict)
            else assistant_msg[1] if isinstance(assistant_msg, tuple)
            else str(assistant_msg)
        )

        stm_context.append({
            "question": user_content,
            "answer": assistant_content[:1000]
        })

        i += 2

    return stm_context[-max_turns:]


# ============================================================
# SESSION TITLE
# ============================================================

def generate_session_title(chat_history: List) -> str:

    if not chat_history:
        return "New Chat"

    for msg in chat_history:
        if isinstance(msg, dict):
            role = msg.get("role")
            content = msg.get("content", "")
        elif isinstance(msg, tuple):
            role = msg[0]
            content = msg[1]
        else:
            continue

        if role == "user" and content.strip():
            title = content.strip().replace("\n", " ")
            return title[:50] + "..." if len(title) > 50 else title

    return "Untitled Session"


# ============================================================
# GET USER SESSIONS
# ============================================================

def get_user_sessions(username: str, history_folder: str) -> List[Dict]:

    if not os.path.exists(history_folder):
        return []

    sessions = []
    prefix = f"{username}_"

    for filename in os.listdir(history_folder):
        if filename.startswith(prefix) and filename.endswith(".json"):
            filepath = os.path.join(history_folder, filename)

            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    session_data = json.load(f)

                sessions.append({
                    "filename": filename,
                    "filepath": filepath,
                    "title": session_data.get("title", filename),
                    "timestamp": session_data.get("timestamp"),
                    "last_updated": session_data.get("last_updated"),
                    "message_count": len(session_data.get("chat_history", []))
                })
            except:
                continue

    sessions.sort(key=lambda x: x.get("last_updated", ""), reverse=True)
    return sessions


# ============================================================
# DELETE SESSION
# ============================================================

def delete_session(filepath: str) -> bool:

    try:
        if os.path.exists(filepath):
            os.remove(filepath)
            return True
        return False
    except:
        return False


# ============================================================
# SESSION SUMMARY
# ============================================================

def get_session_summary(filepath: str) -> Optional[Dict]:

    try:
        with open(filepath, "r", encoding="utf-8") as f:
            session_data = json.load(f)

        chat_history = session_data.get("chat_history", [])

        user_messages = sum(
            1 for msg in chat_history
            if (isinstance(msg, dict) and msg.get("role") == "user")
        )

        return {
            "title": session_data.get("title"),
            "timestamp": session_data.get("timestamp"),
            "last_updated": session_data.get("last_updated"),
            "total_messages": len(chat_history),
            "user_messages": user_messages,
            "has_stm": "stm_context" in session_data
        }

    except:
        return None


# ============================================================
# UPDATE TIMESTAMP
# ============================================================

def update_session_timestamp(filepath: str) -> None:

    try:
        if not os.path.exists(filepath):
            return

        with open(filepath, "r", encoding="utf-8") as f:
            session_data = json.load(f)

        session_data["last_updated"] = datetime.utcnow().isoformat()

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(session_data, f, indent=4, ensure_ascii=False)

    except Exception as e:
        print(f"Timestamp Update Error: {e}")


# ============================================================
# MERGE SESSIONS
# ============================================================

def merge_sessions(filepath1: str, filepath2: str, output_filepath: str) -> bool:

    try:
        with open(filepath1, "r", encoding="utf-8") as f:
            session1 = json.load(f)

        with open(filepath2, "r", encoding="utf-8") as f:
            session2 = json.load(f)

        merged_history = session1.get("chat_history", []) + session2.get("chat_history", [])

        merged_session = {
            "title": f"{session1.get('title')} + {session2.get('title')}",
            "username": session1.get("username"),
            "timestamp": session1.get("timestamp"),
            "last_updated": datetime.utcnow().isoformat(),
            "chat_history": merged_history,
            "stm_context": extract_stm_from_history(merged_history),
            "version": "1.0",
            "merged_from": [filepath1, filepath2]
        }

        with open(output_filepath, "w", encoding="utf-8") as f:
            json.dump(merged_session, f, indent=4, ensure_ascii=False)

        return True

    except Exception as e:
        print(f"Merge Error: {e}")
        return False


# ============================================================
# EXPORT SESSION
# ============================================================

def export_session_to_text(filepath: str, output_format: str = "txt") -> Optional[str]:

    try:
        with open(filepath, "r", encoding="utf-8") as f:
            session_data = json.load(f)

        title = session_data.get("title")
        timestamp = session_data.get("timestamp")
        chat_history = session_data.get("chat_history", [])

        output = ""

        if output_format == "md":
            output += f"# {title}\n\n**Date:** {timestamp}\n\n---\n\n"
        else:
            output += f"{'='*60}\n{title}\nDate: {timestamp}\n{'='*60}\n\n"

        for msg in chat_history:
            role = msg.get("role") if isinstance(msg, dict) else msg[0]
            content = msg.get("content") if isinstance(msg, dict) else msg[1]

            if output_format == "md":
                output += f"### {role.title()}:\n{content}\n\n---\n\n"
            else:
                output += f"[{role.upper()}]\n{content}\n\n{'-'*60}\n\n"

        return output

    except Exception as e:
        print(f"Export Error: {e}")
        return None