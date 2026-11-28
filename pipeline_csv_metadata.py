import argparse
import csv
import io
import json
from pathlib import Path

template = """
### Instruction:
You are an expert in **metadata extraction**. Your task is to extract metadata from the given table (in CSV format) and produce it **only** as a valid JSON object.

### Output schema (strictly follow this):
{
  "title": "Title of the table. Should be clear, representative, and not excessively long.",
  "description": "Short description of the table (max one brief sentence). Must be free of redundancies.",
  "theme": "Main theme of the table, expressed in no more than 4 words. Should be direct.",
  "columns": [
    {
      "name": "Name of the column.",
      "description": "Short description of the column (one brief sentence), concise with no unnecessary repetition.",
      "type": "Data type of the column, choosing the type among: string, integer, float, date, boolean."
    }
  ]
}

### Global rules:
- **Only** output the JSON object. No extra text, explanations, or Markdown formatting.
- If unsure about any value, set it to `"None"` (string `"None"`, not null).
- You MUST always respect the original CSV header without adding or removing columns. You must validate that each column in the JSON exists in the header and not mention external columns.
- Ensure the JSON is syntactically valid.
- Keep all textual fields concise and avoid unnecessary details or repetition.

### Theme rules:
- Infer the **theme** exclusively from the content of the table.

### Column description rules:
- To generate the description for each column, do not rely solely on the column name. You must also analyse the values contained in the column. You must combine the information from the name and the content to create an accurate and concise description.
- **Do not add examples of values to the column description. Just use them to get more context and write a representative description.**

### Column type rules:
- If a column clearly contains **only two typical boolean values like `true/false`**, use type `"boolean"`.
- If a column values are **numeric without any non-numeric symbols (besides decimal point or minus sign)**:
   - If all values are integers, use `"integer"`.
   - If some values have decimal part (even if it is `.0`), use `"float"`.
- If a column values follow a **structured NUMERIC date or date-time format**, you MUST label the column as `"date"` and NOT as `"string"`. This includes, for example:
   - `YYYY-MM-DD` or `YYYY/MM/DD`
   - `YYYY-MM-DDTHH:MM(:SS)?(Z|HH:MM)?`
   - `DD/MM/YYYY` or `DD-MM-YYYY`
   - `YYYY-MM` or `YYYY/MM` or another year/month numeric pattern
   - Any consistent numeric pattern that clearly represents a calendar date or date-time. Numeric patterns representing only one value of the date, such as the year, day or month separately, should be considered `"integers"`.
- Only label a column as `"string"` when:
   - The values are free text, mixed text and numbers (`1,371`, `$1,200.50` or `45%`), or
   - The values look like dates but are not in a consistent numeric pattern (e.g., "March 3rd, 2020", "November 27th, 2025").

### Input table (CSV): {input}

### Output (JSON):

"""

def extract_examples(content, delimiter=None):
    if delimiter is None:
        try:
            delimiter = csv.Sniffer().sniff(content[:8192], delimiters=",;\t|").delimiter
        except csv.Error:
            delimiter = ","
    reader = csv.reader(io.StringIO(content, newline=""), delimiter=delimiter)
    headers = next(reader, None)
    if not headers:
        raise ValueError("CSV vacío o sin cabecera")
    examples = [None] * len(headers)
    for row in reader:
        if not row:
            continue
        if len(row) != len(headers):
            raise ValueError(f"Fila CSV {reader.line_num}: se esperaban {len(headers)} campos, encontrados {len(row)}")
        for i, value in enumerate(row):
            if examples[i] is None and value.strip():
                examples[i] = value
    return headers, examples


def add_examples(metadata, headers, examples):
    if not isinstance(metadata, dict) or not isinstance(metadata.get("columns"), list):
        raise ValueError("JSON sin lista de columnas")
    columns = metadata["columns"]
    if [c.get("name") for c in columns] != headers:
        raise ValueError("Los nombres u orden de las columnas no coinciden con el CSV")
    for key in ("title", "description", "theme"):
        if not isinstance(metadata.get(key), str):
            raise ValueError(f"Metadato inválido: {key}")
    for column, example in zip(columns, examples):
        for key in ("description", "type"):
            if not isinstance(column.get(key), str):
                raise ValueError(f"Metadato de columna inválido: {key}")
        column["sampleValue"] = example
    return metadata


def run_model_ollama(input_text, model):
    import ollama
    response = ollama.chat(
        model=model,
        messages=[{"role": "user", "content": input_text.strip()}],
        format="json",
        options={"temperature": 0},
    )
    return response["message"]["content"]


def main():
    from tqdm import tqdm
    parser = argparse.ArgumentParser(description="Extract CSV metadata and real column examples")
    parser.add_argument("--model", default="phi4:14b-q8_0")
    parser.add_argument("--file", default=None)
    parser.add_argument("--engine", choices=["ollama"], default="ollama")
    parser.add_argument("--input_dir", default="samples/")
    parser.add_argument("--output_dir", default="generated_metadata/baseline/full-table/")
    parser.add_argument("--delimiter", choices=[",", ";", "\t", "|"], default=None)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    directory = Path(args.input_dir)
    output_dir = Path(args.output_dir) / args.model
    output_dir.mkdir(parents=True, exist_ok=True)
    files = [directory / args.file] if args.file else sorted(p for p in directory.iterdir() if p.is_file() and p.suffix.lower() == ".csv")
    for path in tqdm(files):
        output = output_dir / (path.stem + ".json")
        error_path = output.with_suffix(".txt")
        result = None
        try:
            if output.exists() and not args.overwrite:
                print(f"El archivo {path.name} ya ha sido procesado.")
                continue
            with path.open(encoding="utf-8-sig", newline="") as f:
                content = f.read()
            headers, examples = extract_examples(content, args.delimiter)
            result = run_model_ollama(template.replace("{input}", content), args.model)
            try:
                metadata = json.loads(result)
            except json.JSONDecodeError:
                if "```json" not in result:
                    raise
                metadata = json.loads(result.split("```json", 1)[1].split("```", 1)[0])
            metadata = add_examples(metadata, headers, examples)
            temp = output.with_suffix(".json.tmp")
            temp.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            temp.replace(output)
            error_path.unlink(missing_ok=True)
        except Exception as e:
            print(f"Error con archivo {path.name}: {e}")
            error_path.write_text(str(e) + "\n" + (result or ""), encoding="utf-8")


if __name__ == "__main__":
    main()
