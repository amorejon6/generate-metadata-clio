# CSV Metadata Generation with LLMs

A Python pipeline for automatically generating table-level and column-level metadata from CSV files using a local large language model (LLM) through Ollama. The pipeline combines semantic metadata generation with deterministic extraction of real sample values from the original data.

## Metadata schema

| Level | Field | Description | Extraction method |
| --- | --- | --- | --- |
| Table | `title` | Concise and representative table title. | LLM |
| Table | `description` | Brief description of the table. | LLM |
| Table | `theme` | Main topic, expressed in no more than four words. | LLM |
| Column | `name` | Original column name. | LLM, validated against the CSV header |
| Column | `description` | Brief description based on the column name and values. | LLM |
| Column | `type` | Inferred data type. | LLM |
| Column | `sampleValue` | First non-empty value from the original column. | Python |

The prompt defines five data types: `string`, `integer`, `float`, `date`, and `boolean`. The model is instructed to return the string `"None"` when uncertain.

Unlike the semantic metadata, `sampleValue` is extracted directly from the CSV without involving the LLM. Values are preserved as strings, including leading zeros and original formatting. Empty or whitespace-only cells are skipped. If a column has no non-empty values, its `sampleValue` is set to JSON `null`.

## Pipeline workflow

1. Read the input CSV file using UTF-8 encoding (with optional BOM support).
2. Detect the delimiter, unless explicitly provided, and extract the original headers and sample values.
3. Submit the complete CSV and metadata generation prompt to the LLM through Ollama, using JSON mode and a temperature of `0`.
4. Parse the generated JSON and validate the required textual fields and the exact column names and order.
5. Add the extracted `sampleValue` to each column.
6. Save the enriched metadata as a JSON file.

```mermaid
flowchart TD
    A[CSV file] --> B[LLM metadata generation via Ollama]
    A --> C[Sample value extraction via Python]
    B --> D[Validation and integration]
    C --> D
    D --> E[JSON metadata]
```

## Requirements

- Python 3.8 or later.
- Ollama installed and running ([installation instructions](https://ollama.com/download)).
- An Ollama-compatible model capable of generating JSON responses.
- Python packages: `ollama` and `tqdm` (use versions compatible with your Python installation; Python 3.10+ is recommended).

### Installation

From the repository root, create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install ollama tqdm
```

Download the default model, Phi-4:

```bash
ollama pull phi4:14b-q8_0
```

If the Ollama service is not already running, start it in a separate terminal:

```bash
ollama serve
```

## Usage

### Process all CSV files in a directory

```bash
python pipeline_csv_metadata.py \
    --input_dir samples/ \
    --output_dir generated_metadata/
```

### Process a single CSV file

```bash
python pipeline_csv_metadata.py \
    --input_dir samples/ \
    --output_dir generated_metadata/ \
    --file cities.csv
```

### Use a different model

```bash
ollama pull qwen3:8b
python pipeline_csv_metadata.py \
    --model qwen3:8b \
    --input_dir samples/ \
    --output_dir generated_metadata/
```

### Specify a delimiter manually

```bash
python pipeline_csv_metadata.py --input_dir samples/ --delimiter ';'
```

### Regenerate existing metadata

```bash
python pipeline_csv_metadata.py \
    --input_dir samples/ \
    --output_dir generated_metadata/ \
    --overwrite
```

By default, files with existing JSON metadata are skipped.

## Command-line arguments

| Argument | Default | Description |
| --- | --- | --- |
| `--model` | `phi4:14b-q8_0` | Ollama model identifier. |
| `--file` | Not set | Process only the specified file within the input directory. |
| `--engine` | `ollama` | Inference engine. Currently only Ollama is supported. |
| `--input_dir` | `samples/` | Directory containing the CSV files. |
| `--output_dir` | `generated_metadata/baseline/full-table/` | Base directory for generated metadata. |
| `--delimiter` | Automatic | CSV delimiter: comma, semicolon, tab or pipe. If detection fails, a comma is used. |
| `--overwrite` | Disabled | Regenerate metadata even if the output JSON already exists. |

## Input and output example

Given the input file `cities.csv`:

```csv
City,Country,Population,Date
Alicante,Spain,358720,2024-01-01
Seville,Spain,687488,2024-01-01
Madrid,Spain,3425416,2024-01-01
```

A possible output is:

```json
{
  "title": "Population by City",
  "description": "Population figures for cities by country and date.",
  "theme": "Urban Population",
  "columns": [
    {
      "name": "City",
      "description": "Name of the city.",
      "type": "string",
      "sampleValue": "Alicante"
    },
    {
      "name": "Country",
      "description": "Country where the city is located.",
      "type": "string",
      "sampleValue": "Spain"
    },
    {
      "name": "Population",
      "description": "Population of the city.",
      "type": "integer",
      "sampleValue": "358720"
    },
    {
      "name": "Date",
      "description": "Date of the population record.",
      "type": "date",
      "sampleValue": "2024-01-01"
    }
  ]
}
```

The semantic metadata may vary depending on the selected model. The sample values are deterministic for a given CSV and row order.

## Directory structure

Example structure after running the pipeline with `--output_dir generated_metadata/`:

```text
.
├── README.md
├── pipeline_csv_metadata.py
├── samples/
│   └── cities.csv
└── generated_metadata/
    └── phi4:14b-q8_0/
        └── cities.json
```

Each output file retains the stem of its corresponding input filename. Outputs are grouped by model identifier.

## Validation and error handling

- The number of fields in each non-blank CSV row must match the header.
- Generated column names and their order must exactly match the original CSV header.
- Required table-level fields and column descriptions and types must be strings.
- JSON files are written via temporary files before replacing the final output.
- Processing errors are recorded in a `.txt` file alongside the intended JSON output, including the model response when available. Processing continues with the next file.
- A previous error file is removed after successful processing of the corresponding CSV.

## Limitations

- The complete CSV is read into memory and sent to the LLM. No row sampling, chunking or automatic context-window management is implemented. Large tables may exceed the model's context capacity or be truncated by the inference engine.
- The semantic quality and correctness of generated metadata depend on the selected LLM. Structural validation does not guarantee semantic correctness or enforce every prompt constraint.
- CSV files must contain a header row and use a supported delimiter.
- Sample values are actual source data, not anonymized or synthetic values. Review outputs before publishing metadata from sensitive datasets.

## Funding and Acknowledgements

This work has been supported by the following project and funding programme:

- **Project:** Descubrimiento de datos basado en CatáLogos Inteligentes para espacios de datOs (CLIO).
- **Funding organization / institution:** Ministerio para la Transformación Digital y de la Función Pública.
- **Program or grant:** Convocatoria 2024 para la concesión de ayudas, en el ámbito de la digitalización, para la transformación digital de los sectores productivos estratégicos mediante el desarrollo de productos y servicios tecnológicos para espacios de datos.
- **Project code / reference:** TSI-100130-2024-69.

<p align="center">
  <img src="images/banner-footer.png" alt="Funding institutions and acknowledgements" width="100%">
</p>
