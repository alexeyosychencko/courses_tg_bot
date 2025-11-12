import json
import logging
import os
from typing import Dict, List, Optional
from threading import Lock
from dotenv import load_dotenv
from pyasn1.type.univ import Boolean

# Load env vars
load_dotenv()

# Configuration
TESTS_FILE = os.getenv("TESTS_FILE", "tests.json")

# Thread lock for file operations
test_file_lock = Lock()


def _load_tests() -> Dict[str, Dict]:
    """Load tests from JSON file"""
    try:
        if os.path.exists(TESTS_FILE):
            with open(TESTS_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return data if isinstance(data, dict) else {}
        else:
            _save_tests({})
            return {}
    except (json.JSONDecodeError, IOError) as e:
        logging.error(f"Failed to load tests file: {e}")
        return {}


def _save_tests(tests: Dict[str, Dict]) -> bool:
    """Save tests to JSON file"""
    try:
        temp_file = f"{TESTS_FILE}.tmp"
        with open(temp_file, 'w', encoding='utf-8') as f:
            json.dump(tests, f, indent=2, ensure_ascii=False)

        os.rename(temp_file, TESTS_FILE)
        return True
    except (IOError, OSError) as e:
        logging.error(f"Failed to save tests file: {e}")
        return False


def create_test(lesson_number: int, question: str, options: List[str], correct_answer: int,
                explanation: str = "") -> bool:
    """
    Create a test for a lesson

    Args:
        lesson_number: The lesson this test belongs to
        question: The test question
        options: List of answer options (2-4 options)
        correct_answer: Index of correct answer (0-based)
        explanation: Optional explanation for the correct answer
    """
    try:
        if not (2 <= len(options) <= 4):
            raise ValueError("Test must have 2-4 answer options")

        if not (0 <= correct_answer < len(options)):
            raise ValueError("Correct answer index is out of range")

        with test_file_lock:
            tests = _load_tests()

            lesson_key = str(lesson_number)
            tests[lesson_key] = {
                "lesson_number": lesson_number,
                "question": question,
                "options": options,
                "correct_answer": correct_answer,
                "explanation": explanation
            }

            success = _save_tests(tests)
            if success:
                logging.info(f"Created test for lesson {lesson_number}")
            return success

    except Exception as e:
        logging.error(f"Failed to create test for lesson {lesson_number}: {e}")
        return False


def get_test_by_lesson(lesson_number: int) -> Optional[Dict]:
    """Get test for a specific lesson"""
    try:
        with test_file_lock:
            tests = _load_tests()
            lesson_key = str(lesson_number)

            if lesson_key in tests:
                return tests[lesson_key]

            logging.info(f"No test found for lesson {lesson_number}")
            return None

    except Exception as e:
        logging.error(f"Failed to get test for lesson {lesson_number}: {e}")
        return None


def delete_test_by_lesson(lesson_number: int) -> bool:
    """Delete test for a specific lesson"""
    try:
        with test_file_lock:
            tests = _load_tests()
            lesson_key = str(lesson_number)

            if lesson_key in tests:
                del tests[lesson_key]
                success = _save_tests(tests)
                if success:
                    logging.info(f"Deleted test for lesson {lesson_number}")
                return success
            else:
                logging.warning(f"No test found for lesson {lesson_number}")
                return False

    except Exception as e:
        logging.error(f"Failed to delete test for lesson {lesson_number}: {e}")
        return False


def check_answer(lesson_number: int, user_answer: int) -> int:
    """
    Check if user's answer is correct

    Returns:
        Dict with 'correct', 'explanation', and 'correct_answer' keys
    """
    try:
        test = get_test_by_lesson(lesson_number)
        if not test:
            return 0
            # return {"error": "Test not found"}

        is_correct = user_answer == test["correct_answer"]

        return 1
        # return {
        #     "correct": is_correct,
        #     "explanation": test.get("explanation", ""),
        #     "correct_answer": test["correct_answer"],
        #     "correct_option": test["options"][test["correct_answer"]]
        # }

    except Exception as e:
        logging.error(f"Failed to check answer for lesson {lesson_number}: {e}")
        return 0
        # return {"error": "Failed to check answer"}


def get_all_tests() -> List[Dict]:
    """Get all tests (for admin purposes)"""
    try:
        with test_file_lock:
            tests = _load_tests()
            test_list = list(tests.values())
            test_list.sort(key=lambda x: x.get("lesson_number", 0))
            return test_list

    except Exception as e:
        logging.error(f"Failed to get all tests: {e}")
        return []


# Example usage and test data creation
def create_sample_tests():
    """Create some sample tests for demonstration"""
    sample_tests = [
        {
            "lesson_number": 1,
            "question": "Що таке Python?",
            "options": [
                "Мова програмування",
                "Вид змії",
                "Операційна система",
                "База даних"
            ],
            "correct_answer": 0,
            "explanation": "Python - це високорівнева мова програмування загального призначення."
        },
        {
            "lesson_number": 2,
            "question": "Який символ використовується для коментарів у Python?",
            "options": [
                "//",
                "#",
                "/*",
                "--"
            ],
            "correct_answer": 1,
            "explanation": "У Python коментарі починаються з символу # (решітка)."
        },
        {
            "lesson_number": 3,
            "question": "Яка команда використовується для виведення тексту в Python?",
            "options": [
                "echo()",
                "print()",
                "output()",
                "display()"
            ],
            "correct_answer": 1,
            "explanation": "Функція print() використовується для виведення тексту на екран."
        }
    ]

    for test_data in sample_tests:
        create_test(
            test_data["lesson_number"],
            test_data["question"],
            test_data["options"],
            test_data["correct_answer"],
            test_data["explanation"]
        )

    print("Sample tests created!")


if __name__ == "__main__":
    # Create sample tests when running this file directly
    create_sample_tests()