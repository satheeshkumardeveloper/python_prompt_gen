# Prompt Studio

Prompt Studio creates image-generation prompts from reusable JSON data. Generate prompts from the command line or use the local browser interface to create CSV files, preview and download them, and edit JSON data files.

## Requirements

- Python 3.9 or newer
- No Python packages to install; the generator and web server use the Python standard library
- The browser interface loads Bootstrap and JSON syntax highlighting from public CDNs

## Generate prompts from the command line

From this directory, run:

```bash
python3 Prompt-3.0.py
```

By default, this reads `highlight.json` and creates 10 prompts in a timestamped CSV in the current directory. The CSV's prompt header identifies the source data file, for example `prompt(highlight.json)`. Select a different JSON file with `-d`; the default file is not needed when another file is selected:

```bash
python3 Prompt-3.0.py -p 100 -d highlight-02.json
```

### Options

| Option | Description |
| --- | --- |
| `-p N`, `--prompts N` | Number of prompts to generate (default: `10`; must be positive). |
| `-s N`, `--split N` | Add a blank CSV row after each N prompts (default: off). |
| `-d FILE`, `--data FILE` | JSON data file to use (default: `highlight.json`). |
| `-a`, `--all` | Include all available CSV columns. |
| `-o [COLUMN ...]`, `--only [COLUMN ...]` | Include only the listed columns. Separate names with spaces or commas. A bare `-o` selects `id`, `category`, `location`, and `prompt`. |

Available columns are `id`, `category`, `location`, `character`, `negative`, `params`, and `prompt`. The `prompt` header includes the selected data filename, such as `prompt(highlight-02.json)`.

Examples:

```bash
python3 Prompt-3.0.py -p 100 -s 25
python3 Prompt-3.0.py -p 100 -a
python3 Prompt-3.0.py -o id prompt
python3 Prompt-3.0.py -o id,prompt,category
```

Generated CSV files are ignored by Git. The generator stores previously used prompt text in `prompts.db`, next to the script, and avoids generating the same prompt again. Remove that database file if you intentionally want to reset the history.

## Convert CSV to SQLite inserts

Convert a UTF-8 CSV with a `prompt` or `prompt(filename)` header into a SQL file:

```bash
python3 csv_to_mysql.py prompts.csv
```

Enter a category when prompted; it is used for every row, even if the CSV has a category column. The inserts target `prompt_collection` and supply only `prompt` and `category`, so the database supplies `id` and `created_at`. Other CSV columns are ignored. Blank separator rows are skipped, and empty values remain empty strings.

By default, the SQL file has the same name as the CSV with a `.sql` extension. Use `-o output.sql` to choose another path; existing files are not overwritten. The generated SQL uses SQLite syntax and UTF-8 and does not create the destination table. The script retains its original `csv_to_mysql.py` filename.

## Use the browser interface

Start the local server from this directory:

```bash
python3 prompt_web.py
```

Then open [http://127.0.0.1:8000](http://127.0.0.1:8000). To use another port, pass it as an argument:

```bash
python3 prompt_web.py 8080
```

The interface lets you choose a JSON data file and prompt count, optionally set a split size, run the generator, browse and preview generated CSV files, and download them. Select **Edit JSON** to view or edit the available JSON files.

The server listens on `127.0.0.1` (localhost). Keep it local: the editor can save changes to JSON data files.

## Prompt data files

The default data file is `highlight.json`. Other JSON files in this directory can be selected with `-d` or from the browser interface. A data file is a JSON object with these required top-level keys:

| Key | Expected value |
| --- | --- |
| `character`, `negative`, `params` | Strings copied to the corresponding CSV columns when using `-a`. |
| `leads`, `blouses`, `petticoats`, `locations`, `midriffs`, `poses` | Lists of strings used to assemble prompts. |
| `categories` | An object keyed by category name. Each category must contain `setting`, `lighting`, and `camera` lists of strings. |

Categories are selected in rotation to spread prompts evenly across them. For each prompt, the generator randomly chooses entries from the data lists and adds a location.

## Project files

- `Prompt-3.0.py` — command-line prompt generator.
- `prompt_web.py` — local web server for the browser interface.
- `index.html` — prompt generation, CSV browsing, preview, and download UI.
- `edit.html` — JSON data editor.
- `highlight*.json` — prompt content and configuration.
- `prompts.db` — local history used to avoid duplicate prompt text; not needed to run the web interface itself.
