import argparse
import csv
import hashlib
import json
import random
import sqlite3
from datetime import datetime
from pathlib import Path

rng = random.SystemRandom()
DB_FILE = Path(__file__).with_name("prompts.db")
MAX_TRIES = 10_000

DATA_DIR = Path(__file__).resolve().parent
DEFAULT_DATA = "highlight.json"


def load_data(name):
    global CHARACTER, NEGATIVE, PARAMS, leads, blouses, petticoats, locations, midriffs, poses, CATEGORIES
    data = json.loads((DATA_DIR / name).read_text(encoding="utf-8"))
    CHARACTER = data["character"]
    NEGATIVE = data["negative"]
    PARAMS = data["params"]
    leads = data["leads"]
    blouses = data["blouses"]
    petticoats = data["petticoats"]
    locations = data["locations"]
    midriffs = data["midriffs"]
    poses = data["poses"]
    CATEGORIES = data["categories"]


load_data(DEFAULT_DATA)
CORE_COLUMNS = ["id", "category", "location", "prompt"]
ALL_COLUMNS = ["id", "category", "location", "character", "negative", "params", "prompt"]


def make_prompt(cat, location):
    c = CATEGORIES[cat]
    return (
        f"{rng.choice(leads)}, adult woman in a {rng.choice(blouses)} and "
        f"{rng.choice(petticoats)}, {rng.choice(midriffs)}, "
        f"{rng.choice(poses)}, {rng.choice(c['setting'])}, "
        f"{rng.choice(c['lighting'])}, {rng.choice(c['camera'])}, "
        f"location: {location}"
    )


def fingerprint(prompt):
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()


def open_db():
    conn = sqlite3.connect(DB_FILE)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS prompts ("
        "fingerprint TEXT PRIMARY KEY, prompt TEXT NOT NULL, created_at TEXT NOT NULL)"
    )
    return conn


def build(conn, n=600):
    cats = list(CATEGORIES)
    rows = []
    created = datetime.now().isoformat(timespec="seconds")
    while len(rows) < n:
        cat = cats[len(rows) % len(cats)]  # round-robin => even spread
        for _ in range(MAX_TRIES):
            location = rng.choice(locations)
            prompt = make_prompt(cat, location)
            cur = conn.execute(
                "INSERT OR IGNORE INTO prompts (fingerprint, prompt, created_at) VALUES (?, ?, ?)",
                (fingerprint(prompt), prompt, created),
            )
            if cur.rowcount:
                break
        else:
            raise RuntimeError(f"No unused prompt left for category {cat!r}")
        rows.append({
            "id": len(rows) + 1,
            "category": cat,
            "location": location,
            "character": CHARACTER,
            "negative": NEGATIVE,
            "params": PARAMS,
            "prompt": prompt,
        })
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        prog="python3 Prompt-3.0.py",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=(
            "Generate fashion image prompts and save them to a CSV file.\n"
            "\n"
            "Each prompt combines a lead, a top, a bottom, a midriff detail, a pose,\n"
            "and a setting, lighting and camera taken from one category, plus a location.\n"
            f"Categories ({len(CATEGORIES)}) are used in rotation, so prompts are spread evenly across them."
        ),
        epilog=(
            "examples:\n"
            "  python3 Prompt-3.0.py                 10 prompts (default)\n"
            "  python3 Prompt-3.0.py -p 100          100 prompts\n"
            "  python3 Prompt-3.0.py -p 100 -s 24    100 prompts, blank row after every 24\n"
            "  python3 Prompt-3.0.py -p 100 -a       100 prompts, all columns\n"
            "  python3 Prompt-3.0.py -p 100 -o       100 prompts, core columns\n"
            "  python3 Prompt-3.0.py -o id prompt    only id and prompt (also: -o id,prompt)\n"
            "\n"
            "output:\n"
            "  A CSV named prompts_<DD-MM-YYYY>_<time>.csv is written to the current folder.\n"
            "  Default columns: prompt. With -a: " + ", ".join(ALL_COLUMNS) + ".\n"
            "  With -o: only the columns you list, in the order given.\n"
            "  The prompt header includes the JSON source filename, e.g. prompt(highlight-02.json).\n"
            "  A bare -o means: " + ", ".join(CORE_COLUMNS) + ".\n"
            "  A file created in the same minute gets a -2, -3 suffix.\n"
            "\n"
            "no repeats:\n"
            "  Every prompt is stored in prompts.db (next to this script) and is never generated again.\n"
            "  Delete prompts.db to reset.\n"
            "\n"
            "editing the content:\n"
            "  Prompt data lives in the JSON file given with -d (default highlight.json), next to this script.\n"
            "  Edit it and the next run picks up the changes."
        ),
    )
    parser.add_argument("-p", "--prompts", type=int, default=10, metavar="N",
                        help="how many prompts to generate (default: 10)")
    parser.add_argument("-s", "--split", type=int, default=0, metavar="N",
                        help="add a blank row in the CSV after every N prompts "
                             "(default: off, no blank rows)")
    parser.add_argument("-o", "--only", nargs="*", default=None, metavar="COLUMN",
                        help="write only these columns (space or comma separated). "
                             "Choices: " + ", ".join(ALL_COLUMNS) + ". "
                             "Bare -o means " + ", ".join(CORE_COLUMNS) + ". "
                             "Default: prompt")
    parser.add_argument("-a", "--all", action="store_true",
                        help="write all columns (default: prompt only)")
    parser.add_argument("-d", "--data", default=DEFAULT_DATA, metavar="FILE",
                        help="JSON file with the prompt content, next to this script "
                             "(default: highlight.json)")
    args = parser.parse_args()
    if args.prompts <= 0:
        parser.error("--prompts must be a positive number")
    if args.split < 0:
        parser.error("--split must be a positive number")
    try:
        load_data(args.data)
    except (OSError, KeyError, ValueError) as e:
        parser.error(f"cannot load {args.data}: {e}")

    columns = ALL_COLUMNS if args.all else ["prompt"]
    if args.only is not None:
        columns = list(dict.fromkeys(c for arg in args.only for c in arg.split(",") if c)) or CORE_COLUMNS
        unknown = [c for c in columns if c not in ALL_COLUMNS]
        if unknown:
            parser.error(f"unknown column(s): {', '.join(unknown)} (choose from: {', '.join(ALL_COLUMNS)})")
    conn = open_db()
    rows = build(conn, args.prompts)
    stamp = datetime.now().strftime("%d-%m-%Y_") + datetime.now().strftime("%I%p").lstrip("0") + "-" + datetime.now().strftime("%M") + "M"
    filename = f"prompts_{stamp}.csv"
    suffix = 1
    while Path(filename).exists():
        suffix += 1
        filename = f"prompts_{stamp}-{suffix}.csv"
    with open(filename, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        w.writerow({
            column: f"prompt({Path(args.data).name})" if column == "prompt" else column
            for column in columns
        })
        for i, row in enumerate(rows, 1):
            w.writerow(row)
            if args.split and i % args.split == 0 and i < len(rows):
                w.writer.writerow([])
    conn.commit()
    conn.close()
    print(f"wrote {len(rows)} prompts to {filename}")