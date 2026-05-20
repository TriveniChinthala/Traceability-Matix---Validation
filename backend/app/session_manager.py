"""
Session Manager for Upload Lifecycle Isolation

WHY: Implements session-aware traceability to prevent mixing requirements from 
different upload cycles. Each upload batch receives a unique session_id that 
filters all subsequent RAG retrieval, semantic mapping, and RTM generation.

WHAT: Manages active session creation, persistence, and retrieval. Ensures 
all operations within a session use the same session_id for data isolation.

HOW: Uses a JSON state file to persist the current active session. This allows
documents to remain available across frontend refreshes while maintaining 
session isolation for requirement extraction and mapping.
"""

import json
import os
from uuid import uuid4
from datetime import datetime, timezone

BASE_DIR = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
SESSION_STATE_PATH = os.path.join(BASE_DIR, "storage", "session_state.json")


def _ensure_session_dir():
    """Ensure session state directory exists."""
    os.makedirs(os.path.dirname(SESSION_STATE_PATH), exist_ok=True)


def create_session():
    """
    Create a new upload session with unique session_id.
    
    Returns:
        str: Unique session identifier (UUID4)
    """
    _ensure_session_dir()
    session_id = str(uuid4())
    
    session_info = {
        "session_id": session_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "documents_uploaded": [],
    }
    
    # Persist session info
    _write_session_state(session_info)
    return session_id


def get_active_session():
    """
    Get the currently active session information.
    
    Returns:
        dict: Active session info with session_id, created_at, documents_uploaded
        Returns None if no active session exists
    """
    if not os.path.exists(SESSION_STATE_PATH):
        return None
    
    return _read_session_state()


def add_document_to_session(session_id, filename):
    """
    Add an uploaded document to the session's document list.
    
    Args:
        session_id (str): The current session ID
        filename (str): Name of the uploaded file
    """
    _ensure_session_dir()
    session_info = get_active_session()
    
    if session_info and session_info.get("session_id") == session_id:
        if filename not in session_info.get("documents_uploaded", []):
            session_info["documents_uploaded"].append(filename)
            _write_session_state(session_info)


def remove_document_from_session(session_id, filename):
    """
    Remove a document from the session's document list.
    
    Args:
        session_id (str): The current session ID
        filename (str): Name of the file to remove
    """
    _ensure_session_dir()
    session_info = get_active_session()
    
    if session_info and session_info.get("session_id") == session_id:
        docs = session_info.get("documents_uploaded", [])
        if filename in docs:
            docs.remove(filename)
            _write_session_state(session_info)


def _write_session_state(session_info):
    """Persist session state to disk."""
    _ensure_session_dir()
    with open(SESSION_STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(session_info, f, indent=2)


def _read_session_state():
    """Read session state from disk."""
    if not os.path.exists(SESSION_STATE_PATH):
        return None
    
    with open(SESSION_STATE_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def clear_session():
    """Clear the active session (for testing or reset)."""
    if os.path.exists(SESSION_STATE_PATH):
        os.remove(SESSION_STATE_PATH)
