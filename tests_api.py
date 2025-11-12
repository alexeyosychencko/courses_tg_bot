import os
import json
import logging
from threading import Lock
from typing import Dict, List, Optional

# Шлях до файла з тестами
TESTS_FILE = os.getenv("TESTS_FILE", "tests.json")

# Блокування для потокобезпечних операцій
_file_lock = Lock()

def _load_tests() -> Dict[str, List[Dict]]:
    """Завантажити всі тести з JSON файла."""
    if not os.path.exists(TESTS_FILE):
        _save_tests({})
        return {}
    try:
        with open(TESTS_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, IOError) as e:
        logging.error(f"Помилка завантаження {TESTS_FILE}: {e}")
        # Резервне копіювання пошкодженого файлу
        backup = TESTS_FILE + ".bak"
        os.replace(TESTS_FILE, backup)
        logging.info(f"Пошкоджений файл переміщено у {backup}")
        return {}

def _save_tests(data: Dict[str, List[Dict]]) -> bool:
    """Записати всі тести в JSON файл."""
    temp = TESTS_FILE + ".tmp"
    try:
        with open(temp, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(temp, TESTS_FILE)
        return True
    except Exception as e:
        logging.error(f"Помилка запису в {TESTS_FILE}: {e}")
        if os.path.exists(temp):
            os.remove(temp)
        return False

def add_test(
    lesson_number: int,
    question: str,
    options: List[str],
    correct_option: str
) -> bool:
    """
    Додати нове питання до тесту уроку.
    - options: список з 2–10 рядків (A, B, C…)
    - correct_option: одна з букв 'A', 'B', 'C',...
    """
    with _file_lock:
        tests = _load_tests()
        key = str(lesson_number)
        if key not in tests:
            tests[key] = []

        # Автоматично присвоюємо id як len+1
        new_id = len(tests[key]) + 1
        tests[key].append({
            "id": new_id,
            "question": question,
            "options": options,
            "correct": correct_option.upper()
        })
        success = _save_tests(tests)
        if success:
            logging.info(f"Додано питання #{new_id} до уроку {lesson_number}")
        return success

def get_tests_by_lesson(lesson_number: int) -> List[Dict]:
    """Повернути список питань для заданого уроку."""
    with _file_lock:
        tests = _load_tests()
        return tests.get(str(lesson_number), [])

def update_test(
    lesson_number: int,
    test_id: int,
    question: Optional[str] = None,
    options: Optional[List[str]] = None,
    correct_option: Optional[str] = None
) -> bool:
    """Оновити існуюче питання за lesson_number та test_id."""
    with _file_lock:
        tests = _load_tests()
        key = str(lesson_number)
        if key not in tests:
            return False
        for q in tests[key]:
            if q["id"] == test_id:
                if question:       q["question"] = question
                if options:        q["options"] = options
                if correct_option: q["correct"] = correct_option.upper()
                return _save_tests(tests)
        return False

def delete_test(lesson_number: int, test_id: int) -> bool:
    """Видалити питання за lesson_number і test_id."""
    with _file_lock:
        tests = _load_tests()
        key = str(lesson_number)
        if key not in tests:
            return False
        original = len(tests[key])
        tests[key] = [q for q in tests[key] if q["id"] != test_id]
        if len(tests[key]) == original:
            # нічого не видалено
            return False
        # Перенумерація id
        for idx, q in enumerate(tests[key], start=1):
            q["id"] = idx
        return _save_tests(tests)

def check_answer(lesson_number: int, user_answer: int) -> int:
    """
    Check if user's answer is correct

    Returns:
        Dict with 'correct', 'explanation', and 'correct_answer' keys
    """
    try:
        test = get_tests_by_lesson(lesson_number)[0]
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

def get_all_tests() -> Dict[str, List[Dict]]:
    """Повернути повний словник усіх тестів (для адмінки)."""
    return _load_tests()
