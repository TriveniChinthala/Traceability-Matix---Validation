import uuid
from pathlib import Path

# BASE_UPLOAD_DIR = Path("data/uploads")
BASE_UPLOAD_DIR = Path("backend/app/storage/uploads")


def create_session():
    session_id = str(uuid.uuid4())
    session_path = BASE_UPLOAD_DIR / session_id

    session_path.mkdir(parents=True, exist_ok=True)

    return session_id, session_path