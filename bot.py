"""Interactive, human-reviewed job application form assistant."""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from playwright.sync_api import BrowserContext, Locator, Page, Playwright, sync_playwright


ROOT = Path(__file__).resolve().parent
ANSWERS_FILE = ROOT / "answers.json"
AUDIT_FILE = ROOT / "applied_jobs.json"
PROFILE_DIR = ROOT / "playwright-profile"
FIELD_SELECTOR = "input, textarea, select"
EXCLUDED_INPUT_TYPES = {"hidden", "submit", "button", "reset", "image"}
TRUE_ANSWERS = {"yes", "true", "1"}
FALSE_ANSWERS = {"no", "false", "0"}


@dataclass
class FormField:
    locator: Locator
    kind: str
    question: str
    name: str
    input_type: str
    options: list[tuple[Locator, str, str]]


def normalize_question(value: str) -> str:
    kept = "".join(
        char.lower()
        for char in value
        if char.isalnum() or char in "+#" or char.isspace()
    )
    return " ".join(kept.split())


def load_answers() -> dict[str, Any]:
    data = json.loads(ANSWERS_FILE.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{ANSWERS_FILE.name} must contain a JSON object")
    for key in ("profile", "qa", "always_ask_patterns"):
        if key not in data:
            raise ValueError(f"{ANSWERS_FILE.name} is missing {key!r}")
    if not isinstance(data["profile"], dict) or not isinstance(data["qa"], dict):
        raise ValueError("'profile' and 'qa' must be JSON objects")
    if not isinstance(data["always_ask_patterns"], list):
        raise ValueError("'always_ask_patterns' must be a JSON array")
    return data


def atomic_write_json(path: Path, data: Any) -> None:
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    temporary_path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    temporary_path.replace(path)


def save_answers(data: dict[str, Any]) -> None:
    atomic_write_json(ANSWERS_FILE, data)


def matching_answer(data: dict[str, Any], question: str) -> str | None:
    key = normalize_question(question)
    for stored_question, answer in data["qa"].items():
        if normalize_question(stored_question) == key and str(answer).strip():
            return str(answer)
    return None


def always_ask(data: dict[str, Any], question: str) -> bool:
    normalized_question = normalize_question(question)
    return any(
        normalize_question(str(pattern)) in normalized_question
        for pattern in data["always_ask_patterns"]
        if normalize_question(str(pattern))
    )


def _element_details(locator: Locator) -> dict[str, str]:
    return locator.evaluate(
        """el => {
            const text = node => (node?.innerText || node?.textContent || '')
                .replace(/\\s+/g, ' ').trim();
            const labels = Array.from(document.querySelectorAll('label'));
            const explicitLabel = labels.find(item => item.htmlFor && item.control === el);
            const associatedLabel = labels.find(item => item.control === el);
            const fieldset = el.closest('fieldset');
            const wrapperLabel = el.closest('label');
            const tag = el.tagName.toLowerCase();
            const formIndex = el.form
                ? Array.from(document.forms).indexOf(el.form) : -1;
            const groupKey = el.type === 'radio'
                ? (fieldset
                    ? `fieldset:${fieldset.id || Array.from(document.querySelectorAll('fieldset')).indexOf(fieldset)}:name:${el.name}`
                    : `form:${formIndex}:name:${el.name || `radio-${Math.random()}`}`)
                : '';
            const question = text(explicitLabel)
                || (el.getAttribute('aria-label') || '').trim()
                || text(fieldset?.querySelector('legend'))
                || text(wrapperLabel)
                || (el.getAttribute('placeholder') || '').trim()
                || (el.getAttribute('name') || '').trim();
            return {
                type: (tag === 'input' ? el.type : tag).toLowerCase(),
                tag,
                name: el.name || '',
                question,
                optionLabel: text(associatedLabel) || (el.getAttribute('aria-label') || '').trim()
                    || text(wrapperLabel) || el.value || '',
                value: el.value || '',
                groupKey
            };
        }"""
    )


def extract_fields(page: Page) -> list[FormField]:
    controls = page.locator(FIELD_SELECTOR)
    radio_groups: dict[str, list[tuple[Locator, dict[str, str]]]] = {}
    fields: list[FormField] = []

    for index in range(controls.count()):
        locator = controls.nth(index)
        if not locator.is_visible():
            continue
        details = _element_details(locator)
        input_type = details["type"]
        if details["tag"] == "input" and input_type in EXCLUDED_INPUT_TYPES:
            continue
        if input_type == "radio":
            radio_groups.setdefault(details["groupKey"], []).append(
                (locator, details)
            )
            continue
        select_options: list[tuple[Locator, str, str]] = []
        if input_type == "select":
            option_locators = locator.locator("option")
            for option_index in range(option_locators.count()):
                option = option_locators.nth(option_index)
                select_options.append(
                    (
                        option,
                        option.inner_text().strip(),
                        option.get_attribute("value") or "",
                    )
                )
        fields.append(
            FormField(
                locator=locator,
                kind=input_type,
                question=details["question"] or details["name"] or "Unlabeled field",
                name=details["name"],
                input_type=input_type,
                options=select_options,
            )
        )

    for radios in radio_groups.values():
        first_locator, first_details = radios[0]
        fieldset_question = first_locator.evaluate(
            """el => {
                const legend = el.closest('fieldset')?.querySelector('legend');
                return (legend?.innerText || legend?.textContent || '').replace(/\\s+/g, ' ').trim();
            }"""
        )
        question = (
            fieldset_question
            or first_details["question"]
            or first_details["name"]
            or "Choose an option"
        )
        fields.append(
            FormField(
                locator=first_locator,
                kind="radio",
                question=question,
                name=first_details["name"],
                input_type="radio",
                options=[
                    (locator, details["optionLabel"], details["value"])
                    for locator, details in radios
                ],
            )
        )
    return fields


def profile_answer(data: dict[str, Any], field: FormField) -> str | None:
    profile = data["profile"]
    question = normalize_question(field.question)
    name = normalize_question(field.name)
    if field.input_type == "file" and any(term in question for term in ("resume", "cv")):
        value = profile.get("resume_path")
    elif any(term in question + " " + name for term in ("email", "e mail")):
        value = profile.get("email")
    elif any(term in question + " " + name for term in ("phone", "mobile", "telephone")):
        value = profile.get("phone")
    elif (
        question == "name"
        or any(term in question for term in ("full name", "your name", "candidate name"))
    ):
        value = profile.get("full_name")
    else:
        value = None
    return str(value).strip() if value is not None and str(value).strip() else None


def highlight(locator: Locator, enabled: bool) -> None:
    locator.evaluate(
        """(el, active) => {
            if (active) {
                el.dataset.jobBotPreviousOutline = el.style.outline;
                el.style.outline = '3px solid #ff9800';
                el.scrollIntoView({ behavior: 'smooth', block: 'center' });
            } else if (Object.hasOwn(el.dataset, 'jobBotPreviousOutline')) {
                el.style.outline = el.dataset.jobBotPreviousOutline;
                delete el.dataset.jobBotPreviousOutline;
            }
        }""",
        enabled,
    )


def ask_for_answer(field: FormField) -> str | None:
    highlight(field.locator, True)
    print(f"\n{field.question}")
    if field.options:
        print("Options: " + " | ".join(label or value for _, label, value in field.options))
    answer = input("Answer (skip to leave blank, q to quit): ").strip()
    highlight(field.locator, False)
    if answer.lower() == "q":
        return None
    return answer


def select_option(field: FormField, answer: str) -> None:
    options = field.locator.locator("option")
    requested = normalize_question(answer)
    matches: list[str] = []
    for index in range(options.count()):
        option = options.nth(index)
        value = option.get_attribute("value") or ""
        label = option.inner_text().strip()
        if requested in {normalize_question(value), normalize_question(label)}:
            matches.append(value)
    if not matches:
        for index in range(options.count()):
            option = options.nth(index)
            value = option.get_attribute("value") or ""
            label = option.inner_text().strip()
            if requested and (
                requested in normalize_question(label)
                or requested in normalize_question(value)
            ):
                matches.append(value)
    if not matches:
        raise ValueError(f"No select option matches {answer!r} for {field.question!r}")
    field.locator.select_option(value=matches[0])


def set_radio(field: FormField, answer: str) -> None:
    requested = normalize_question(answer)
    for locator, label, value in field.options:
        if requested in {
            normalize_question(label),
            normalize_question(value),
        }:
            locator.check()
            return
    if requested in TRUE_ANSWERS:
        for locator, label, value in field.options:
            if (
                normalize_question(label) in TRUE_ANSWERS | {"agree", "accepted"}
                or normalize_question(value) in TRUE_ANSWERS
            ):
                locator.check()
                return
    if requested in FALSE_ANSWERS:
        for locator, label, value in field.options:
            if (
                normalize_question(label) in FALSE_ANSWERS | {"disagree", "declined"}
                or normalize_question(value) in FALSE_ANSWERS
            ):
                locator.check()
                return
    raise ValueError(f"No radio option matches {answer!r} for {field.question!r}")


def fill_field(field: FormField, answer: str) -> None:
    if field.input_type == "file":
        file_path = Path(answer).expanduser()
        if not file_path.is_absolute():
            file_path = ROOT / file_path
        if not file_path.is_file():
            raise FileNotFoundError(f"Upload file does not exist: {file_path}")
        field.locator.set_input_files(str(file_path))
    elif field.kind == "select":
        select_option(field, answer)
    elif field.kind == "checkbox":
        if normalize_question(answer) in TRUE_ANSWERS:
            field.locator.check()
        elif normalize_question(answer) in FALSE_ANSWERS:
            field.locator.uncheck()
        else:
            raise ValueError(f"Use yes/no (or true/false, 1/0) for {field.question!r}")
    elif field.kind == "radio":
        set_radio(field, answer)
    else:
        field.locator.fill(answer)


def fill_visible_fields(page: Page, data: dict[str, Any]) -> bool:
    for field in extract_fields(page):
        force_prompt = always_ask(data, field.question)
        answer = None if force_prompt else matching_answer(data, field.question)
        if answer is None and not force_prompt:
            answer = profile_answer(data, field)
        prompted = answer is None
        if answer is None:
            answer = ask_for_answer(field)
            if answer is None:
                return False
            if answer.lower() == "skip":
                if field.kind == "checkbox":
                    field.locator.uncheck()
                elif field.kind == "radio":
                    for locator, _, _ in field.options:
                        locator.uncheck()
                continue
        if answer:
            fill_field(field, answer)
            if prompted and not force_prompt:
                data["qa"][normalize_question(field.question)] = answer
                save_answers(data)
    return True


def click_next(page: Page) -> bool:
    candidates = page.locator(
        "button, input[type='button'], input[type='submit'], [role='button'], a"
    )
    allowed = ("next", "continue", "save & continue", "save and continue")
    for index in range(candidates.count()):
        candidate = candidates.nth(index)
        if not candidate.is_visible() or not candidate.is_enabled():
            continue
        label = candidate.evaluate(
            """el => (el.innerText || el.value || el.getAttribute('aria-label') || '')
                .replace(/\\s+/g, ' ').trim().toLowerCase()"""
        )
        if any(text in label for text in allowed):
            candidate.click()
            return True
    print("No visible Next/Continue/Save & Continue control was found.")
    return False


def log_application(page: Page) -> None:
    if AUDIT_FILE.exists():
        records = json.loads(AUDIT_FILE.read_text(encoding="utf-8"))
        if not isinstance(records, list):
            raise ValueError(f"{AUDIT_FILE.name} must contain a JSON array")
    else:
        records = []
    status = input(
        "After your manual review/submission, enter status [applied]: "
    ).strip() or "applied"
    records.append(
        {
            "url": page.url,
            "status": status,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )
    atomic_write_json(AUDIT_FILE, records)
    print(f"Recorded {status!r} for {page.url}")


def choose_page(context: BrowserContext, requested_url: str | None) -> Page:
    had_existing_page = bool(context.pages)
    page = context.pages[-1] if had_existing_page else context.new_page()
    url = requested_url
    if url is None:
        url = input("Application URL (blank to use the current tab): ").strip()
    if url:
        page.goto(url, wait_until="domcontentloaded")
    elif not had_existing_page:
        print("No existing tab was available; opened a blank tab.")
    return page


def run(playwright: Playwright, requested_url: str | None) -> None:
    data = load_answers()
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    context = playwright.chromium.launch_persistent_context(
        user_data_dir=str(PROFILE_DIR),
        headless=False,
        viewport={"width": 1280, "height": 900},
    )
    try:
        page = choose_page(context, requested_url)
        print("The bot will not submit applications. Review and submit manually.")
        while True:
            if not fill_visible_fields(page, data):
                break
            print("\n[n] Next/Continue  [p] Pause + audit log  [r] Rescan  [q] Quit")
            command = input("> ").strip().lower()
            if command == "n":
                if click_next(page):
                    continue
            elif command == "p":
                log_application(page)
            elif command == "r":
                continue
            elif command == "q":
                break
            else:
                print("Choose n, p, r, or q.")
    finally:
        context.close()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Fill job application forms with saved answers; submission stays manual."
    )
    parser.add_argument("url", nargs="?", help="Optional application URL")
    args = parser.parse_args()
    with sync_playwright() as playwright:
        run(playwright, args.url)


if __name__ == "__main__":
    main()
