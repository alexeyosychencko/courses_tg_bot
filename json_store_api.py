import os
import json
import logging
from typing import Dict, Optional, List
from threading import Lock
from dotenv import load_dotenv

# Load env vars
load_dotenv()

# Configuration
LESSONS_FILE = os.getenv("LESSONS_FILE", "lessons.json")

# Thread lock for file operations to prevent race conditions
file_lock = Lock()


def _load_lessons() -> Dict[str, Dict]:
    """Load lessons from JSON file"""
    try:
        if os.path.exists(LESSONS_FILE):
            with open(LESSONS_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                # Ensure data is a dict
                return data if isinstance(data, dict) else {}
        else:
            # Create empty file if it doesn't exist
            _save_lessons({})
            return {}
    except (json.JSONDecodeError, IOError) as e:
        logging.error(f"Failed to load lessons file: {e}")
        # Return empty dict and try to backup corrupted file
        try:
            if os.path.exists(LESSONS_FILE):
                os.rename(LESSONS_FILE, f"{LESSONS_FILE}.backup")
                logging.info(f"Corrupted file backed up as {LESSONS_FILE}.backup")
        except:
            pass
        return {}


def _save_lessons(lessons: Dict[str, Dict]) -> bool:
    """Save lessons to JSON file"""
    try:
        # Write to temp file first, then rename for atomic operation
        temp_file = f"{LESSONS_FILE}.tmp"
        with open(temp_file, 'w', encoding='utf-8') as f:
            json.dump(lessons, f, indent=2, ensure_ascii=False)

        # Atomic rename
        os.rename(temp_file, LESSONS_FILE)
        return True
    except (IOError, OSError) as e:
        logging.error(f"Failed to save lessons file: {e}")
        # Clean up temp file if it exists
        try:
            if os.path.exists(temp_file):
                os.remove(temp_file)
        except:
            pass
        return False


def create_lesson(number: int, chat_id: int, message_id: int) -> bool:
    """Create a lesson record in JSON file"""
    try:
        with file_lock:
            lessons = _load_lessons()

            lesson_key = str(number)
            if lesson_key in lessons:
                logging.warning(f"Lesson {number} already exists, updating instead")

            lessons[lesson_key] = {
                "lesson_number": number,
                "chat_id": chat_id,
                "message_id": message_id
            }

            success = _save_lessons(lessons)
            if success:
                logging.info(f"Created/updated lesson {number}")
            return success

    except Exception as e:
        logging.error(f"Failed to create lesson {number}: {e}")
        return False


def get_lesson_by_number(number: int) -> Optional[Dict]:
    """Get a lesson record from JSON file by lesson number"""
    try:
        with file_lock:
            lessons = _load_lessons()
            lesson_key = str(number)

            if lesson_key in lessons:
                lesson_data = lessons[lesson_key]
                # Ensure all required fields are present and valid
                if (lesson_data.get("chat_id") and
                        lesson_data.get("message_id") and
                        lesson_data.get("lesson_number") == number):
                    return lesson_data
                else:
                    logging.warning(f"Lesson {number} has invalid data")
                    return None

            logging.info(f"Lesson {number} not found")
            return None

    except Exception as e:
        logging.error(f"Failed to get lesson {number}: {e}")
        return None


def update_lesson(number: int, chat_id: int, message_id: int) -> bool:
    """Update an existing lesson record (same as create for JSON storage)"""
    return create_lesson(number, chat_id, message_id)


def delete_lesson_by_number(number: int) -> bool:
    """Delete a lesson record from JSON file by lesson number"""
    try:
        with file_lock:
            lessons = _load_lessons()
            lesson_key = str(number)

            if lesson_key in lessons:
                del lessons[lesson_key]
                success = _save_lessons(lessons)
                if success:
                    logging.info(f"Deleted lesson {number}")
                return success
            else:
                logging.warning(f"Lesson {number} not found for deletion")
                return False

    except Exception as e:
        logging.error(f"Failed to delete lesson {number}: {e}")
        return False


def get_all_lessons() -> List[Dict]:
    """Get all lessons from the JSON file (useful for debugging/admin)"""
    try:
        with file_lock:
            lessons = _load_lessons()
            # Convert to list and sort by lesson number
            lesson_list = list(lessons.values())
            lesson_list.sort(key=lambda x: x.get("lesson_number", 0))
            return lesson_list

    except Exception as e:
        logging.error(f"Failed to get all lessons: {e}")
        return []


def get_lesson_count() -> int:
    """Get total number of lessons"""
    try:
        with file_lock:
            lessons = _load_lessons()
            return len(lessons)
    except Exception as e:
        logging.error(f"Failed to get lesson count: {e}")
        return 0


def get_max_lesson_number() -> int:
    """Get the highest lesson number (useful for determining last lesson)"""
    try:
        with file_lock:
            lessons = _load_lessons()
            if not lessons:
                return 0

            max_num = 0
            for lesson_data in lessons.values():
                lesson_num = lesson_data.get("lesson_number", 0)
                if lesson_num > max_num:
                    max_num = lesson_num
            return max_num

    except Exception as e:
        logging.error(f"Failed to get max lesson number: {e}")
        return 0


def backup_lessons(backup_path: str = None) -> bool:
    """Create a backup of the lessons file"""
    try:
        if not backup_path:
            backup_path = f"{LESSONS_FILE}.backup"

        with file_lock:
            if os.path.exists(LESSONS_FILE):
                import shutil
                shutil.copy2(LESSONS_FILE, backup_path)
                logging.info(f"Lessons backed up to {backup_path}")
                return True
            else:
                logging.warning("No lessons file to backup")
                return False

    except Exception as e:
        logging.error(f"Failed to backup lessons: {e}")
        return False