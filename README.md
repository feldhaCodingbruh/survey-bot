# Humble Survey QA Bot

Small Python + Playwright bot for submitting survey forms in a repeatable way for testing.

Use this only on survey pages you own or are authorized to test.

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
```

## Configure

1. Copy `survey.config.example.json` to `survey.config.json`.
2. Update:
   - `url` with your survey URL.
   - `steps` selectors to match your form fields.
   - `submit_selector` or `submit_text`.
   - `runs` for how many submissions to simulate.

For your Lithuanian 50-question survey, use:

- `survey.config.lt.personalized.example.json` (full question mapping template)
- `survey.personas.lt.json` (realistic persona answers)
- `survey.config.manoapklausa.1937084755.json` (ready template for `manoapklausa.lt/tk/1937084755/`)

Then replace every `TODO_...` selector/scope in the config with selectors from your actual form.

## Run

```powershell
.\.venv\Scripts\python.exe .\survey_bot.py --config .\survey.config.json
```

## Step Actions

- `fill`: type into an input or textarea.
- `click`: click an element.
- `check`: tick a checkbox.
- `select`: choose a `<select>` option by value.
- `radio`: select radio input by value (`selector` should target the radio group).
- `choose_label`: check option by label text (supports optional `scope_selector`).
- `choose_labels`: check multiple options by label text.
- `wait`: pause for `ms`.

## Built-in Tokens

You can use these placeholders in `value` fields:

- `{{first_name}}`
- `{{last_name}}`
- `{{full_name}}`
- `{{email}}`
- `{{phone}}`
- `{{comment}}`

If personas are configured, all answer keys are available as tokens too
(example: `{{q17_topics}}`, `{{q48_email}}`).

## Persona Support

You can set either:

- `personas` directly in config, or
- `personas_file` to load from JSON.

Persona schema:

```json
{
  "id": "studentas_kaunas",
  "weight": 1.2,
  "answers": {
    "q01_age": "18-24",
    "q17_topics": ["Technologijos", "Ekonomika"],
    "q48_email": "{{email}}"
  },
  "tokens": {
    "custom_note": "extra token value"
  }
}
```

## Notes

- On failures, screenshots are saved to `artifacts/` by default.
- If your survey includes CAPTCHA or bot defenses, this script intentionally does not bypass them.
