import json
import re
from pathlib import Path
from typing import Any

# Named constants (Section 1.5 of MCO 2)
WEIGHTS: dict[str, float] = {
    "quiz": 0.30,
    "activity": 0.20,
    "midterm": 0.20,
    "final": 0.30,
}
PASSING_GRADE: float = 75.00
DEFAULT_STORAGE_FILE: Path = Path("class_records.json")

_PLAIN_DECIMAL_RE = re.compile(r"^(?:\d+(?:\.\d+)?|\.\d+)$")


def round_two(value: float) -> float:
    return round(float(value) + 1e-12, 2)


def is_plain_decimal(text: str) -> bool:
    return bool(_PLAIN_DECIMAL_RE.match(text.strip()))


def is_duplicate_name(students: list[dict[str, Any]], candidate_name: str) -> bool:
    target = candidate_name.strip().lower()
    for student in students:
        if str(student.get("name", "")).strip().lower() == target:
            return True
    return False


def parse_scores(raw_text: str | None, field_label: str, errors: list[str]) -> list[float]:
    scores: list[float] = []
    trimmed = (raw_text or "").strip()

    if trimmed == "":
        errors.append(f"{field_label}: at least one score (0-100) is required.")
        return scores

    tokens = trimmed.split(",")
    for i in range(len(tokens)):
        token = tokens[i].strip()
        if token == "" or not is_plain_decimal(token):
            display_token = token if token != "" else "(blank)"
            errors.append(f'{field_label}: "{display_token}" must be a plain decimal number.')
        else:
            num = float(token)
            if num < 0.0 or num > 100.0:
                errors.append(f"{field_label}: {num} must be between 0 and 100.")
            else:
                scores.append(num)

    return scores


def parse_exam(raw_text: str | None, field_label: str, errors: list[str]) -> float | None:
    token = (raw_text or "").strip()

    if token == "":
        errors.append(f"{field_label}: score (0-100) is required.")
        return None

    if not is_plain_decimal(token):
        errors.append(f'{field_label}: "{token}" must be a plain decimal number.')
        return None

    num = float(token)
    if num < 0.0 or num > 100.0:
        errors.append(f"{field_label}: {num} must be between 0 and 100.")
        return None

    return num


def to_equivalent(grade_pct: float) -> str:
    # If / elif / else ladder for 1.00-5.00 scale
    if grade_pct >= 97.00:
        return "1.00"
    elif grade_pct >= 94.00:
        return "1.25"
    elif grade_pct >= 91.00:
        return "1.50"
    elif grade_pct >= 88.00:
        return "1.75"
    elif grade_pct >= 85.00:
        return "2.00"
    elif grade_pct >= 82.00:
        return "2.25"
    elif grade_pct >= 79.00:
        return "2.50"
    elif grade_pct >= 76.00:
        return "2.75"
    elif grade_pct >= PASSING_GRADE:
        return "3.00"
    else:
        return "5.00"


def to_remark(equivalent: str, grade_pct: float) -> str:
    # Match / case structure (Python 3.10+) for remarks
    match equivalent:
        case "1.00" | "1.25":
            return "Passed (Excellent)"
        case "1.50" | "1.75":
            return "Passed (Very Good)"
        case "2.00" | "2.25":
            return "Passed (Good)"
        case "2.50" | "2.75" | "3.00":
            return "Passed"
        case "5.00":
            return "Failed"
        case _:
            return "Passed" if grade_pct >= PASSING_GRADE else "Failed"


def compute_grade(
    name: str,
    quizzes: list[float],
    activities: list[float],
    midterm: float,
    final_exam: float,
    drop_lowest: bool = False,
) -> dict[str, Any]:
    # Copy list, sort ascending, and slice from index 1 when drop_lowest is True and >= 2 quizzes exist
    working_quizzes = list(quizzes)
    if bool(drop_lowest) and len(working_quizzes) >= 2:
        working_quizzes.sort()
        working_quizzes = working_quizzes[1:]

    # Accumulator loop for quiz average
    quiz_sum = 0.0
    for i in range(len(working_quizzes)):
        quiz_sum += working_quizzes[i]
    quiz_avg = quiz_sum / len(working_quizzes)

    # Accumulator loop for activity average
    activity_sum = 0.0
    for i in range(len(activities)):
        activity_sum += activities[i]
    activity_avg = activity_sum / len(activities)

    # Weighted grade: Quizzes 30% + Activities 20% + Midterm 20% + Final 30%
    raw_grade = (
        quiz_avg * WEIGHTS["quiz"]
        + activity_avg * WEIGHTS["activity"]
        + midterm * WEIGHTS["midterm"]
        + final_exam * WEIGHTS["final"]
    )

    grade = round_two(raw_grade)
    equivalent = to_equivalent(grade)
    remark = to_remark(equivalent, grade)

    return {
        "rank": 0,
        "name": name.strip(),
        "quiz_avg": round_two(quiz_avg),
        "activity_avg": round_two(activity_avg),
        "midterm": round_two(midterm),
        "final_exam": round_two(final_exam),
        "grade": grade,
        "equivalent": equivalent,
        "remark": remark,
    }


def rank_students(students: list[dict[str, Any]]) -> list[dict[str, Any]]:
    # Post-test (do...while style) bubble sort ordering highest grade first
    n = len(students)
    if n > 1:
        while True:
            swapped = False
            for i in range(n - 1):
                if students[i]["grade"] < students[i + 1]["grade"]:
                    students[i], students[i + 1] = students[i + 1], students[i]
                    swapped = True
            n -= 1
            if not swapped or n <= 1:
                break

    for i in range(len(students)):
        students[i]["rank"] = i + 1

    return students


def class_stats(students: list[dict[str, Any]]) -> dict[str, Any]:
    count = len(students)
    if count == 0:
        return {
            "count": 0,
            "mean": 0.00,
            "highest": 0.00,
            "lowest": 0.00,
            "passed": 0,
            "failed": 0,
        }

    total = 0.0
    highest = float(students[0]["grade"])
    lowest = float(students[0]["grade"])
    passed = 0
    failed = 0

    for i in range(count):
        g = float(students[i]["grade"])
        total += g
        if g > highest:
            highest = g
        if g < lowest:
            lowest = g
        if g >= PASSING_GRADE:
            passed += 1
        else:
            failed += 1

    return {
        "count": count,
        "mean": round_two(total / count),
        "highest": round_two(highest),
        "lowest": round_two(lowest),
        "passed": passed,
        "failed": failed,
    }


def save_students(students: list[dict[str, Any]], filepath: Path = DEFAULT_STORAGE_FILE) -> None:
    filepath.write_text(json.dumps(students, indent=2), encoding="utf-8")


def load_students(filepath: Path = DEFAULT_STORAGE_FILE) -> list[dict[str, Any]]:
    if not filepath.exists():
        return []
    try:
        data = json.loads(filepath.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def add_student_record(
    students: list[dict[str, Any]],
    raw_name: str,
    raw_quizzes: str,
    raw_activities: str,
    raw_midterm: str,
    raw_final: str,
    drop_lowest: bool = False,
) -> tuple[bool, list[str], dict[str, Any] | None]:
    errors: list[str] = []
    clean_name = (raw_name or "").strip()

    if clean_name == "":
        errors.append("Student name is required.")
    elif is_duplicate_name(students, clean_name):
        errors.append(f'Student name "{clean_name}" already exists in the record.')

    quizzes = parse_scores(raw_quizzes, "Quiz scores", errors)
    activities = parse_scores(raw_activities, "Activity scores", errors)
    midterm = parse_exam(raw_midterm, "Midterm exam", errors)
    final_exam = parse_exam(raw_final, "Final exam", errors)

    if errors or midterm is None or final_exam is None:
        return False, errors, None

    record = compute_grade(
        name=clean_name,
        quizzes=quizzes,
        activities=activities,
        midterm=midterm,
        final_exam=final_exam,
        drop_lowest=drop_lowest,
    )
    students.append(record)
    rank_students(students)
    return True, [], record


def print_report(students: list[dict[str, Any]]) -> None:
    stats = class_stats(students)
    print("\n=== RANKED CLASS RECORD ===")
    if not students:
        print("No student records found.")
    else:
        for s in students:
            print(
                f"#{s['rank']} | {s['name']} | Quiz Avg: {s['quiz_avg']:.2f} | "
                f"Act Avg: {s['activity_avg']:.2f} | Mid: {s['midterm']:.2f} | "
                f"Fin: {s['final_exam']:.2f} | Grade: {s['grade']:.2f}% | "
                f"Eq: {s['equivalent']} | {s['remark']}"
            )

    print("\n=== CLASS STATISTICS ===")
    print(
        f"Count: {stats['count']} | Mean: {stats['mean']:.2f} | "
        f"Highest: {stats['highest']:.2f} | Lowest: {stats['lowest']:.2f} | "
        f"Passed/Failed: {stats['passed']}/{stats['failed']}"
    )


def run_cli() -> None:
    students = load_students()
    rank_students(students)
    print_report(students)

    while True:
        print("\nOptions: [1] Add Student  [2] View Report  [3] Clear Saved Records  [4] Exit")
        choice = input("Select an option: ").strip()

        if choice == "1":
            name = input("Student name: ")
            quizzes = input("Quiz scores (comma-separated, 0-100): ")
            activities = input("Activity scores (comma-separated, 0-100): ")
            midterm = input("Midterm exam (0-100): ")
            final_exam = input("Final exam (0-100): ")
            drop_lowest = input("Drop lowest quiz? (y/n): ").strip().lower() in {"y", "yes", "true", "1"}

            ok, errors, _ = add_student_record(
                students, name, quizzes, activities, midterm, final_exam, drop_lowest
            )
            if not ok:
                print("\nValidation Errors:")
                for err in errors:
                    print(f" - {err}")
            else:
                save_students(students)
                print_report(students)
        elif choice == "2":
            print_report(students)
        elif choice == "3":
            students.clear()
            save_students(students)
            print("Saved records cleared.")
        elif choice == "4":
            print("Exiting program.")
            break
        else:
            print("Invalid option. Please choose 1-4.")


if __name__ == "__main__":
    run_cli()