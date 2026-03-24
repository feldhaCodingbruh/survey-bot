#!/usr/bin/env python3
"""Survey form tester bot for QA on forms you own or are authorized to test."""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
import unicodedata
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from playwright.sync_api import Error, Page, TimeoutError, sync_playwright


FIRST_NAMES = ["Matas", "Ieva", "Lukas", "Emile", "Karolis", "Austeja"]
LAST_NAMES = ["Kazlauskas", "Petrauskaite", "Jankauskas", "Vasiliauskaite", "Zukauskas"]

COMMENTS = [
    "Atsakymai sugeneruoti testavimui.",
    "Tikriname formos veikima ir validacijas.",
    "Pildymo eiga sklandi, aciu.",
]


@dataclass
class RunStats:
    attempted: int = 0
    succeeded: int = 0
    failed: int = 0


def pick(items: list[str]) -> str:
    return random.choice(items)


def random_portal_name() -> str:
    left = [
        "Info",
        "Ziniu",
        "Faktu",
        "Naujienu",
        "Pulse",
        "Musu",
        "Aisku",
        "Dienos",
        "Laisvas",
        "Miesto",
    ]
    right = [
        "Tiltas",
        "Taskas",
        "Srautas",
        "Radaras",
        "Linija",
        "Centras",
        "Fokusas",
        "Balsas",
        "Rytas",
        "Panorama",
    ]
    return f"{pick(left)}{pick(right)}"


def diversify_open_answers(tokens: dict[str, str], persona_id: str) -> None:
    age = tokens.get("q01_age", "")
    income = tokens.get("q06_income", "")
    job = tokens.get("q05_job", "")
    has_children = tokens.get("q09_children", "Ne") == "Taip"
    location = tokens.get("q03_location", "")
    source = tokens.get("q13_source", "LRT")

    eco_focus = [
        "maziau triuksmo ir daugiau duomenu",
        "aiskus paaiskinimas, kaip tai veikia kasdienybe",
        "praktiniai pavyzdziai namu ukiui ir miestui",
        "ilgalaikis poveikis sveikatai ir ekonomikai",
        "konkretus planas, o ne tik lozungai",
        "realus poveikis miestui, o ne vien grazus pazadai",
        "sprendimai, kuriuos galima pritaikyti siandien",
        "balansas tarp ekologijos ir ekonomines kainos",
        "Lietuvos pavyzdziai, ne tik uzsienio istorijos",
        "aiskios isvados, paremtos faktais ir palyginimais",
    ]
    if income == ">2500 €" or job == "Verslininkas":
        eco_focus.append("verslo reguliavimas, energetika ir mokesciu poveikis")
    if has_children:
        eco_focus.append("sprendimai seimai, vaikams ir mokykloms")

    fact_focus = [
        "butina, nes padeda atskirti fakta nuo nuomones",
        "taip, prie svarbiu temu su saltiniu nuorodomis",
        "taip, ypac kai tema jautri ar politiskai ikaitusi",
        "taip, tai didintu pasitikejima redakcija",
        "taip, trumpa patikros santrauka prie kiekvienos naujienos",
        "taip, su aiskia metodika ir saltiniu lentele",
        "taip, ypac politikos ir ekonomikos straipsniuose",
        "taip, kad maziau liktu vietos manipuliacijoms",
        "taip, nuosekliai visose rubrikose, ne tik dalyje",
    ]

    vote_focus = [
        "patiktu, jei balsavimas butu greitas ir neikyrus",
        "gerai veiktu prie aktualiju, su aiskiais rezultatais",
        "taip, jei butu matoma skirtingu grupiu nuomone",
        "galima, bet svarbu moderavimas ir apsauga nuo manipuliaciju",
        "taip, kaip papildoma funkcija po straipsniu",
        "vieno paspaudimo formatas be perteklines registracijos",
        "savaites apklausos vietoj balsavimo po kiekvienu tekstu",
        "naudinga, jei matytusi kiek zmoniu jau balsavo",
        "galetu veikti kaip greitas auditorijos pulsas",
    ]

    author_focus = [
        "taip, noriu matyti autoriaus kompetencija ir patirti",
        "trumpa bio ir nuotrauka didina pasitikejima turiniu",
        "taip, ypac analitiniuose ir ekspertiniuose tekstuose",
        "autoriaus profilis padeda suprasti konteksta ir saltinius",
        "svarbu, kad butu aisku kas atsako uz turini",
        "profilis su ankstesniais darbais padetu ivertinti kokybe",
        "noriu matyti specializacija, ne tik varda ir pavarde",
        "tai didina redakcijos skaidruma ir atsakomybe",
    ]

    tg_focus = [
        "taip, ypac trumpoms ryto ir vakaro santraukoms",
        "naudociau, jei butu galima pasirinkti temas",
        "galeciau naudoti kartu su push pranesimais",
        "taip, jei pranesimu daznis butu valdomas",
        "tiktu kaip greitas kanalas svarbiausioms naujienoms",
        "tiktu breaking naujienoms be perteklinio triuksmo",
        "naudociau, jei butu atskiri kanalai pagal temas",
        "gerai veiktu kaip alternatyva el. pasto naujienlaiskiui",
    ]
    if age == "55+":
        tg_focus.append("greiciausiai nenaudociau, man patogesne svetaine")

    lang_focus = [
        "pagrindas lietuviskai, o dalis turinio angliskai",
        "lietuviskai pirmiausia, angliskai tik tarptautinems temoms",
        "dvikalbis modelis butu privalumas platesnei auditorijai",
        "lietuviska versija prioritetas, anglu kalba kaip papildymas",
        "noreciau LT + EN, bet su vienodai gera kokybe",
        "LT kasdienems naujienoms, EN analitikai ir technologijoms",
        "viena redakcija, dvi kalbos su vienodu kokybes standartu",
    ]
    if age == "55+":
        lang_focus = [
            "pirmenybe lietuviskam turiniui ir aiskiam pateikimui",
            "lietuviu kalba pakanka, svarbiausia paprastumas",
            "lietuviskai pirmiausia, be perteklinio sudetingumo",
        ]

    missing_focus = [
        "truksta trumpu, aiskiu santrauku be clickbait",
        "truksta gilesniu analizių ir daugiau konteksto",
        "truksta daugiau lokaliniu naujienu is regionu",
        "truksta nuoseklaus fact-check ir maziau emociniu antrasciu",
        "truksta patogesnes navigacijos ir geresnes paieskos",
        "truksta originaliu tyrimu, o ne perrasytu pranesimu",
        "truksta duomenu vizualizaciju ir paprastu paaiskinimu",
        "truksta aiskaus bloko kas pasikeite nuo vakar",
    ]

    comp_a = pick(["LRT", "15min", "Delfi", "TV3"])
    comp_b = pick([x for x in ["LRT", "15min", "Delfi", "TV3"] if x != comp_a])
    comp_reason = pick(
        [
            "vienas stiprus patikimumu, kitas greitu atnaujinimu",
            "vienas turi gera analitika, kitas patogu formatavima",
            "vienas aiskiai pateikia faktus, kitas operatyviai apraso ivykius",
            "vienas turi ramesne pateikti, kitas platesni temu spektra",
        ]
    )

    extras = [
        "noreciau geresnes paieskos ir aiskesnio archyvo",
        "vertinciau daugiau duomenu vizualizaciju ir interaktyviu grafiku",
        "butu naudinga matyti daugiau regioniniu temu",
        "noreciau lankstesniu pranesimu nustatymu pagal temas",
        "svarbu mazesnis reklamu triuksmas ir greitesnis krovimas",
        "butu puiku tureti savaites personalizuota suvestine",
        "noreciau 2 min skaitymui filtra uzimtiems skaitytojams",
        "truksta patikimumo indikatoriaus prie saltiniu",
    ]
    if has_children:
        extras.append("butu puiku tureti patogu seimos ir svietimo naujienu skyriu")
    if location == "Mažas miestas/kaimas":
        extras.append("noreciau daugiau naujienu apie mazesnius miestus ir rajonus")
    if location == "Ma?as miestas/kaimas":
        extras.append("noreciau daugiau naujienu apie mazesnius miestus ir rajonus")

    closing = [
        "Aciu, apklausa buvo aiski ir patogi.",
        "Sekmes kuriant portala, ideja tikrai aktuali.",
        "Lauksiu beta versijos, projektas atrodo perspektyvus.",
        "Aciu uz galimybe pateikti nuomone.",
        "Linkiu islaikyti kokybe ir greiti nuo pirmos dienos.",
        "Smagu matyti demesi faktams ir vartotojo patirciai.",
        "Tikiuosi starte isvengti clickbait ir islaikyti kokybe.",
        "Gera kryptis, laukiu gyvo produkto ir testavimo.",
    ]

    tokens["q31_ecology_open"] = (
        f"Ekologija svarbi, ypac kai pateikiami {pick(eco_focus)}."
    )
    tokens["q32_factcheck_open"] = f"Taip, {pick(fact_focus)}."
    tokens["q33_voting_open"] = pick(vote_focus) + "."
    tokens["q34_authors_open"] = pick(author_focus) + "."
    tokens["q35_telegram_open"] = pick(tg_focus) + "."
    tokens["q36_language_open"] = pick(lang_focus) + "."
    tokens["q41_missing_open"] = pick(missing_focus) + "."
    tokens["q42_competitors_open"] = f"Vertinu {comp_a} ir {comp_b}, nes {comp_reason}."
    tokens["q45_name_ideas"] = ", ".join(
        [random_portal_name(), random_portal_name(), random_portal_name()]
    )
    tokens["q49_extra_open"] = pick(extras) + "."
    tokens["q50_comments_open"] = pick(closing)
    tokens["_persona_id"] = persona_id


def pick_weighted_persona(personas: list[dict[str, Any]]) -> dict[str, Any]:
    if not personas:
        return {}
    total_weight = sum(max(float(p.get("weight", 1.0)), 0.0) for p in personas)
    if total_weight <= 0:
        return random.choice(personas)
    threshold = random.random() * total_weight
    current = 0.0
    for persona in personas:
        current += max(float(persona.get("weight", 1.0)), 0.0)
        if current >= threshold:
            return persona
    return personas[-1]


def load_personas(config: dict[str, Any]) -> list[dict[str, Any]]:
    inline_personas = config.get("personas", [])
    if isinstance(inline_personas, list) and inline_personas:
        return inline_personas

    personas_file = config.get("personas_file")
    if not personas_file:
        return []

    path = Path(str(personas_file))
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise SystemExit(f"Personas file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid JSON in personas file {path}: {exc}") from exc

    if isinstance(raw, list):
        return raw
    if isinstance(raw, dict) and isinstance(raw.get("personas"), list):
        return raw["personas"]
    raise SystemExit("Personas file must be a JSON list or {'personas': [...]} object.")


def build_tokens(config: dict[str, Any]) -> tuple[dict[str, str], str]:
    first = random.choice(FIRST_NAMES)
    last = random.choice(LAST_NAMES)
    unique = uuid.uuid4().hex[:8]
    tokens = {
        "first_name": first,
        "last_name": last,
        "full_name": f"{first} {last}",
        "email": f"{first.lower()}.{last.lower()}.{unique}@example.test",
        "comment": random.choice(COMMENTS),
        "phone": f"+1555{random.randint(1000000, 9999999)}",
    }
    personas = load_personas(config)
    selected_persona = pick_weighted_persona(personas)
    persona_id = str(selected_persona.get("id", "default"))

    if selected_persona:
        answers = selected_persona.get("answers", {})
        if isinstance(answers, dict):
            for key, value in answers.items():
                if isinstance(value, list):
                    tokens[key] = "||".join(str(v) for v in value)
                else:
                    tokens[key] = str(value)
            # Optional ranking helper: if q30_rank is provided as list/string of items,
            # emit q30_rank_<slug> = rank number tokens.
            rank_raw = answers.get("q30_rank")
            if isinstance(rank_raw, list):
                rank_items = [str(v) for v in rank_raw]
            elif isinstance(rank_raw, str):
                rank_items = [v.strip() for v in rank_raw.split("||") if v.strip()]
            else:
                rank_items = []
            for idx, item in enumerate(rank_items, start=1):
                slug = unicodedata.normalize("NFKD", item)
                slug = "".join(ch for ch in slug if not unicodedata.combining(ch))
                slug = re.sub(r"[^a-zA-Z0-9]+", "_", slug).strip("_").lower()
                if slug:
                    tokens[f"q30_rank_{slug}"] = str(idx)
        extra_tokens = selected_persona.get("tokens", {})
        if isinstance(extra_tokens, dict):
            for key, value in extra_tokens.items():
                tokens[key] = str(value)

    if bool(config.get("diversify_open_answers", True)):
        diversify_open_answers(tokens, persona_id)

    return tokens, persona_id


def apply_tokens(value: str, tokens: dict[str, str]) -> str:
    text = value
    for _ in range(3):
        original = text
        for key, replacement in tokens.items():
            text = text.replace(f"{{{{{key}}}}}", replacement)
        if text == original:
            break
    return text


def normalize_lookup(text: str) -> str:
    value = unicodedata.normalize("NFKD", str(text))
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    value = value.replace("–", "-").replace("—", "-")
    # Keep letters/numbers and a small set of separators, discard symbols like €, ?, commas.
    value = re.sub(r"[^a-zA-Z0-9+\-\/]+", " ", value)
    value = re.sub(r"\s+", " ", value).strip().casefold()
    return value


def load_config(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise SystemExit(f"Config file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid JSON in config {path}: {exc}") from exc


def run_step(page: Page, step: dict[str, Any], tokens: dict[str, str]) -> None:
    action = step.get("action")
    selector = step.get("selector", "")
    scope_selector = step.get("scope_selector")
    timeout_ms = int(step.get("timeout_ms", 10_000))
    force = bool(step.get("force", False))
    scope = page.locator(scope_selector) if scope_selector else page

    if action == "fill":
        value = apply_tokens(str(step.get("value", "")), tokens)
        page.locator(selector).first.fill(value, timeout=timeout_ms, force=force)
        return

    if action == "click":
        loc = page.locator(selector).first
        try:
            loc.scroll_into_view_if_needed(timeout=timeout_ms)
            loc.click(timeout=timeout_ms, force=force)
        except Error:
            # Retry once with force for flaky visibility/viewport states.
            loc.click(timeout=timeout_ms, force=True)
        return

    if action == "check":
        loc = page.locator(selector).first
        try:
            loc.scroll_into_view_if_needed(timeout=timeout_ms)
            loc.check(timeout=timeout_ms, force=force)
        except Error:
            loc.check(timeout=timeout_ms, force=True)
        return

    if action == "select":
        value = apply_tokens(str(step.get("value", "")), tokens)
        page.locator(selector).first.select_option(
            value=value, timeout=timeout_ms, force=force
        )
        return

    if action == "radio":
        value = apply_tokens(str(step.get("value", "")), tokens)
        radio_selector = f"{selector}[value='{value}']"
        page.locator(radio_selector).first.check(timeout=timeout_ms, force=force)
        return

    if action == "radio_mapped":
        selector_base = str(step.get("selector", ""))
        raw_value = apply_tokens(str(step.get("value", "")), tokens)
        value_map = step.get("value_map", {})
        if not isinstance(value_map, dict):
            raise ValueError("radio_mapped requires 'value_map' object.")
        mapped = value_map.get(raw_value)
        if mapped is None:
            normalized_map = {
                normalize_lookup(str(k)): str(v) for k, v in value_map.items()
            }
            mapped = normalized_map.get(normalize_lookup(raw_value))
        if mapped is None:
            raise ValueError(f"No mapping for value '{raw_value}' in radio_mapped.")
        radio_selector = f"{selector_base}[value='{mapped}']"
        page.locator(radio_selector).first.check(timeout=timeout_ms, force=force)
        return

    if action == "check_values":
        selector_template = step.get("selector_template")
        if not selector_template:
            raise ValueError("check_values action requires 'selector_template'.")
        values = step.get("values", [])
        if isinstance(values, str):
            resolved = apply_tokens(values, tokens)
            values = [v.strip() for v in resolved.split("||") if v.strip()]
        elif isinstance(values, list):
            values = [apply_tokens(str(v), tokens) for v in values]
        else:
            raise ValueError(f"Invalid values for check_values: {values}")
        for value in values:
            sel = str(selector_template).replace("{{value}}", value)
            page.locator(sel).first.check(timeout=timeout_ms, force=force)
        return

    if action == "check_values_mapped":
        selector_template = step.get("selector_template")
        value_map = step.get("value_map", {})
        if not selector_template or not isinstance(value_map, dict):
            raise ValueError(
                "check_values_mapped requires 'selector_template' and 'value_map'."
            )
        values = step.get("values", [])
        if isinstance(values, str):
            resolved = apply_tokens(values, tokens)
            values = [v.strip() for v in resolved.split("||") if v.strip()]
        elif isinstance(values, list):
            values = [apply_tokens(str(v), tokens) for v in values]
        else:
            raise ValueError(f"Invalid values for check_values_mapped: {values}")
        normalized_map = {normalize_lookup(str(k)): str(v) for k, v in value_map.items()}
        for raw in values:
            mapped = value_map.get(raw)
            if mapped is None:
                mapped = normalized_map.get(normalize_lookup(raw))
            if mapped is None:
                raise ValueError(f"No mapping for value '{raw}' in check_values_mapped.")
            sel = str(selector_template).replace("{{value}}", str(mapped))
            page.locator(sel).first.check(timeout=timeout_ms, force=force)
        return

    if action == "choose_label":
        value = apply_tokens(str(step.get("value", "")), tokens)
        exact = bool(step.get("exact", True))
        scope.get_by_label(value, exact=exact).first.check(timeout=timeout_ms)
        return

    if action == "choose_labels":
        exact = bool(step.get("exact", True))
        values = step.get("values", [])
        if isinstance(values, str):
            resolved = apply_tokens(values, tokens)
            values = [v.strip() for v in resolved.split("||") if v.strip()]
        elif isinstance(values, list):
            values = [apply_tokens(str(v), tokens) for v in values]
        else:
            raise ValueError(f"Invalid values for choose_labels: {values}")
        for value in values:
            scope.get_by_label(value, exact=exact).first.check(timeout=timeout_ms)
        return

    if action == "wait":
        wait_ms = int(step.get("ms", 500))
        page.wait_for_timeout(wait_ms)
        return

    raise ValueError(f"Unsupported action '{action}' in step: {step}")


def run_once(page: Page, config: dict[str, Any], run_no: int, total_runs: int) -> None:
    url = str(config["url"])
    steps = config.get("steps", [])
    submit_selector = config.get("submit_selector")
    submit_text = config.get("submit_text")
    skip_submit = bool(config.get("skip_submit", False))
    post_submit_wait_ms = int(config.get("post_submit_wait_ms", 1_000))
    navigation_timeout_ms = int(config.get("navigation_timeout_ms", 20_000))

    print(f"[run {run_no}/{total_runs}] Opening {url}")
    page.goto(url, wait_until="domcontentloaded", timeout=navigation_timeout_ms)

    tokens, persona_id = build_tokens(config)
    print(f"[run {run_no}/{total_runs}] Persona: {persona_id}")
    for index, step in enumerate(steps, start=1):
        action = step.get("action", "unknown")
        print(f"[run {run_no}/{total_runs}] Step {index}: {action}")
        run_step(page, step, tokens)

    if skip_submit:
        print(f"[run {run_no}/{total_runs}] Submit step skipped (skip_submit=true).")
    elif submit_selector:
        print(f"[run {run_no}/{total_runs}] Submitting via selector: {submit_selector}")
        page.locator(submit_selector).first.click(timeout=10_000)
    elif submit_text:
        print(f"[run {run_no}/{total_runs}] Submitting via button text: {submit_text}")
        page.get_by_role("button", name=submit_text).first.click(timeout=10_000)
    else:
        raise ValueError("Config requires either 'submit_selector' or 'submit_text'.")

    page.wait_for_timeout(post_submit_wait_ms)


def run(config: dict[str, Any]) -> int:
    runs = int(config.get("runs", 1))
    run_all_personas_once = bool(config.get("run_all_personas_once", False))
    headless = bool(config.get("headless", True))
    slow_mo = int(config.get("slow_mo_ms", 0))
    delay_between_runs_ms = int(config.get("delay_between_runs_ms", 500))
    screenshot_on_error = bool(config.get("screenshot_on_error", True))
    screenshot_dir = Path(config.get("screenshot_dir", "artifacts"))
    screenshot_dir.mkdir(parents=True, exist_ok=True)

    stats = RunStats()

    with sync_playwright() as p:
        persona_batch: list[dict[str, Any]] | None = None
        if run_all_personas_once:
            persona_batch = load_personas(config)
            if not persona_batch:
                raise ValueError(
                    "run_all_personas_once=true requires personas/personas_file."
                )
            runs = len(persona_batch)

        for run_no in range(1, runs + 1):
            stats.attempted += 1
            browser = None
            context = None
            try:
                run_config = config
                if persona_batch is not None:
                    run_config = dict(config)
                    run_config["personas"] = [persona_batch[run_no - 1]]
                browser = p.chromium.launch(headless=headless, slow_mo=slow_mo)
                context = browser.new_context()
                page = context.new_page()
                page.set_default_timeout(int(config.get("default_timeout_ms", 10_000)))
                run_once(page, run_config, run_no, runs)
                stats.succeeded += 1
                print(f"[run {run_no}/{runs}] OK")
            except (TimeoutError, Error, ValueError) as exc:
                stats.failed += 1
                print(f"[run {run_no}/{runs}] FAILED: {exc}")
                if screenshot_on_error:
                    shot = screenshot_dir / f"error-run-{run_no}.png"
                    try:
                        if context is not None:
                            context.pages[-1].screenshot(path=str(shot), full_page=True)
                        print(f"[run {run_no}/{runs}] Screenshot saved: {shot}")
                    except Error:
                        print(f"[run {run_no}/{runs}] Failed to write screenshot.")
            finally:
                if context is not None:
                    context.close()
                if browser is not None:
                    browser.close()
                if run_no < runs:
                    time.sleep(delay_between_runs_ms / 1000)

    print(
        f"\nSummary: attempted={stats.attempted} "
        f"succeeded={stats.succeeded} failed={stats.failed}"
    )
    return 1 if stats.failed else 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run repeatable survey QA submissions from a JSON config."
    )
    parser.add_argument(
        "-c",
        "--config",
        default="survey.config.example.json",
        help="Path to JSON config file.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    config = load_config(Path(args.config))
    return run(config)


if __name__ == "__main__":
    sys.exit(main())
