import re
from secrets import randbelow


def normalize_course_code(value):
    value = value.strip().upper()
    return value if re.fullmatch(r"[A-Z]{2}[0-9]{7}", value) else None


def random_digits():
    return randbelow(10**7)


def generate_course_code(department, is_taken, digits=random_digits):
    while True:
        code = f"{department}{digits():07d}"
        if not is_taken(code):
            return code
