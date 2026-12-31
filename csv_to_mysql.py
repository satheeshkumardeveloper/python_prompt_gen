import argparse
import csv
import re
from pathlib import Path


def quote_value(value):
    parts = []
    for part in re.split(r"([\x00\t\n\r\x1a\\])", value):
        if not part:
            continue
        if len(part) == 1 and part in "\x00\t\n\r\x1a\\":
            parts.append(f"CHAR({ord(part)})")
        else:
            parts.append("'" + part.replace("'", "''") + "'")
    if not parts:
        return "''"
    return " || ".join(parts)


def convert(input_path, output_path, category):
    with input_path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, strict=True)
        try:
            headers = next(reader)
        except StopIteration:
            raise ValueError("CSV file is empty") from None
        if not headers or any(not name for name in headers) or len(headers) != len(set(headers)):
            raise ValueError("CSV headers must be nonempty and unique")

        prompt_columns = [
            index for index, name in enumerate(headers)
            if name == "prompt" or (name.startswith("prompt(") and name.endswith(")"))
        ]
        if len(prompt_columns) != 1:
            raise ValueError("CSV must have exactly one prompt or prompt(filename) column")
        prompt_index = prompt_columns[0]
        category_sql = quote_value(category)

        created = False
        try:
            with output_path.open("x", encoding="utf-8", newline="\n") as output:
                created = True
                count = 0
                for row in reader:
                    if not row:
                        continue
                    if len(row) != len(headers):
                        raise ValueError(f"CSV row ending on line {reader.line_num} has {len(row)} fields; expected {len(headers)}")
                    prompt_sql = quote_value(row[prompt_index])
                    output.write(
                        "INSERT INTO `prompt_collection` (`prompt`, `category`) "
                        f"VALUES ({prompt_sql}, {category_sql});\n"
                    )
                    count += 1
        except (OSError, UnicodeError, csv.Error, ValueError):
            if created:
                output_path.unlink()
            raise
    return count


def main():
    parser = argparse.ArgumentParser(description="Convert CSV prompts into SQLite prompt_collection INSERT statements.")
    parser.add_argument("input", type=Path, help="input CSV file (UTF-8)")
    parser.add_argument("-o", "--output", type=Path, help="output SQL file (default: input name with .sql extension)")
    args = parser.parse_args()
    output = args.output or args.input.with_suffix(".sql")
    try:
        category = input("Category: ")
        count = convert(args.input, output, category)
    except (OSError, UnicodeError, csv.Error, ValueError, EOFError) as error:
        if isinstance(error, EOFError):
            parser.exit(1, "error: category input is required\n")
        parser.exit(1, f"error: {error}\n")
    print(f"wrote {count} INSERT statements to {output}")


if __name__ == "__main__":
    main()
