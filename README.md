# CleanIQ — AI Data Cleaning Assistant

![Python](https://img.shields.io/badge/Python-3.12%20%7C%203.13-355070)
![Streamlit](https://img.shields.io/badge/UI-Streamlit-8B5CF6)
![Gemini](https://img.shields.io/badge/AI-Google%20Gemini-4285F4)
![Tests](https://img.shields.io/badge/Tests-82%20passed-238636)
![License](https://img.shields.io/badge/License-MIT-555555)
[![Live Demo](https://img.shields.io/badge/Live%20Demo-Launch%20CleanIQ-8B5CF6)](https://cleaniq-studio.streamlit.app)

**Messy Data. Smarter Cleaning.**

Inspect a CSV or Excel worksheet, decide which changes make sense, and export the result with an audit trail. Analysts can review repeated sales orders, inconsistent labels and missing fields before those issues reach a dashboard.

**Live Application:** [Try CleanIQ Studio](https://cleaniq-studio.streamlit.app)

No installation required. Load the built-in sample dataset or upload your own CSV or Excel file to explore CleanIQ. For the quickest hosted demo, start with the sample dataset.

## Project overview

CleanIQ is a human-in-the-loop data preparation workspace for analysts. It combines deterministic Python transformations with optional AI-assisted prioritization, helping users review data quality issues before reporting or dashboard development.

| Cleaning operations | Automated tests passed | Largest tested dataset | Local loading (100K rows) |
|---:|---:|---:|---:|
|26|82|100,000 records|~2.5 s|

The workspace includes eight application views and three statistical outlier methods.

## Key features

* CSV and Excel ingestion, interactive profiling and explainable quality scoring.
* Semantic type inference, configurable numeric conversion and business validation rules.
* Global and grouped IQR, Z-score and modified Z-score outlier inspection.
* Optional Gemini recommendations with explicit sharing consent and structured response validation.
* Reviewable cleaning plans, before/after previews, undo, reset and audit history.
* CSV, Excel, audit history and self-contained HTML report exports.
* Animated metrics, quality gauge and progress bars, chart entrances and workflow feedback, with reduced-motion support.

## Technology stack

|Technology|Purpose|
|-|-|
|Python, Pandas, NumPy|Data processing and statistical analysis|
|Streamlit, Plotly|Interactive workspace and visualizations|
|Google Gemini API, Pydantic|Optional AI prioritization and response validation|
|pytest|Automated regression testing|

## Contents

[Setup](#run-on-windows) · [Sample](#try-the-sample) · [Architecture](#workflow-and-architecture) · [Quality methodology](#what-the-dashboard-measures) · [AI configuration](#optional-gemini-configuration) · [Testing](#testing-and-verification) · [Performance](#performance-and-validation) · [Development](#ai-assisted-development) · [Deployment](#verify-and-deploy)

## Application screenshots

![CleanIQ welcome page](docs/screenshots/welcome.png)

![CleanIQ dataset overview](docs/screenshots/overview.png)

![CleanIQ AI recommendations](docs/screenshots/recommendations.png)

![CleanIQ cleaning workspace](docs/screenshots/cleaning.png)

![CleanIQ results and comparison](docs/screenshots/comparison.png)

[Watch the application walkthrough (WebM)](docs/motion/walkthrough.webm) · [Motion verification report](docs/motion/verification.md)

## Run on Windows

Download or clone the repository and open PowerShell in the folder containing app.py. Use Python 3.12 or 3.13.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

On macOS/Linux, use `python3 -m venv .venv`, then `.venv/bin/python` for the install and launch commands. In an activated environment the launch command is `streamlit run app.py`.

## Try the sample

Choose **Load sample dataset**. Check the duplicate count, open AI Recommendations and add the duplicate recommendation to the plan. Preview the affected rows in Data Cleaning. After confirming, compare the two datasets and download a cleaned workbook. Undo restores the last operation. Reset restores the imported baseline. Loading another dataset replaces session history.

The fixed-seed sample has 980 distinct synthetic orders and 20 appended duplicates. Twenty cities are missing, 20 have padded lowercase labels, ten categories have a spelling variation, ten payment methods are “unknown”, ten quantities contain “pending”, and ten dates use a second format. Four studio monitor purchases are intentionally expensive. Regenerate with `python scripts/generate_sample_data.py`.

## Workflow and architecture

```mermaid
flowchart TD
    U["CSV, Excel or sample"] --> P["Pandas profile"]
    P --> R["Evidence-based candidates"]
    R --> G["Optional Gemini review"]
    G --> V["Pydantic validation"]
    V --> H["User-reviewed plan"]
    R --> H
    H --> C["Python transformations"]
    C --> E["Comparison and exports"]
```

|File or directory|Responsibility|
|-|-|
|app.py|Eight Streamlit views, session history, previews, atomic batch application|
|core/data.py|Delimiter detection, worksheet import, profiling and scoring|
|core/semantics.py and core/validation.py|Semantic inference, configurable numeric parsing, grouped statistics and validation|
|core/workspace.py|Session assessment and attributable outlier changes|
|core/report.py and views/inspect.py|Self-contained HTML report and interactive inspection dashboard|
|core/clean.py|26 deterministic cleaning operations|
|core/advice.py|Local candidates, aliased aggregate payload, structured model response validation|
|core/export.py|Excel and CSV serialization|
|data/ and scripts/|Demonstration CSV and reproducible generator|
|tests/|Pytest and Streamlit interaction tests|
|docs/|Testing, development log, demo script, recruiter and resume material|
|.streamlit/ and .env.example|Theme, upload cap and optional configuration|
|requirements.txt and LICENSE|Dependencies and MIT terms|

## What the dashboard measures

Pandas and NumPy calculate statistics. Plotly displays missing counts, type distribution, IQR flags, histograms and comparisons. Outliers beyond Q1 − 1.5 × IQR or Q3 + 1.5 × IQR trigger review. Identifier-like fields and columns with fewer than four finite observations skip the IQR check. A manual range operation can still be applied after review.

### Explainable quality score

Each assessed dimension earns 100 × (1 − failed observations / eligible observations). The overall score is the weighted mean. Unavailable checks carry zero effective weight. Coverage is the sum of available base weights; the UI shows the denominator and effective weight for each dimension.

|Dimension|Base weight|Evidence|
|-|-:|-|
|Completeness|40|Nonblank, nonmissing cells / all cells|
|Uniqueness|30|Rows after first occurrences / all rows|
|Consistency|15|Populated text-like fields with clean surrounding whitespace and, for inferred categories, canonical capitalization within a case-insensitive label. The most frequent spelling wins, with lexical tie breaking. Each cell contributes once.|
|Validity|10|Distinct cells passing applicable validation checks. Missing values are excluded. Required failures are reported under completeness. Unparseable numeric values are excluded from numeric business checks.|
|Type conformity|5|Parsable populated values in inferred currency or numeric-candidate text columns. Native numeric storage does not provide an independent text parsing check.|

Statistical outliers are separate diagnostics. The comparison tab shows each dimension's weighted contribution to the score change. A higher overall score can accompany additional missing cells. Confirmed checks apply to both frames wherever the selected column still exists.

### Retail regression walkthrough

Upload **data/regression_retail.csv**. This separate fixed-seed fixture contains 515 rows, 15 appended duplicates, 40 missing values, ten malformed email addresses, five negative quantities and five negative prices. The five extreme price records have IDs R0000 through R0004. Check their presence in the global IQR results before converting anything. The generator is scripts/generate_regression_retail.py.

* **Inference.** The default dominant-pattern threshold is 80%. Change it in Profile → Detection settings. Name hints, protected IDs, leading zeros and native storage also contribute. Field semantics are suggestions.
* **Numeric conversion.** Plain format handles signed decimal-point numbers. US grouping and European decimal-comma formats require selection. English zero through twenty and leading currency symbols are opt-in. Missing-marker approval and the final preview give separate control over information loss. Conversion uses floating-point values; retain sensitive or high-precision identifiers as text.
* **Outliers.** Global KPI defaults are IQR 1.5 and four valid observations. The inspector supports grouping, population Z-scores and modified Z-scores. A zero IQR collapses bounds to the quartile; exact constants stay unflagged. A zero standard deviation or MAD leaves the corresponding check unassessed. Group settings are exploratory. The report explicitly labels its global baseline.
* **Validation.** Email syntax is assessed automatically for email fields. Confirm required, phone-length, identifier uniqueness, date, numeric range, non-negative or allowed-category rules in Validation. A syntactically valid address may still be unreachable. Date checks require user judgment about day-first interpretation.
* **Outcomes.** Inspect per-record explanations and unchanged row indices. In comparison, newly flagged surviving records are attributed to newly available measurements, edited values, or changed thresholds. Renamed fields cannot be matched automatically. Export reports contain aggregated findings and a redacted audit table; detailed history exports include user-entered parameters.

## Optional Gemini configuration

Create an API key in [Google AI Studio](https://aistudio.google.com/apikey). Copy .env.example to .env and set GEMINI_API_KEY and GEMINI_MODEL to your key and an available text model that supports structured output. Check the [model catalog](https://ai.google.dev/gemini-api/docs/models) for account availability. Leave both blank to use local recommendations.

Open AI Recommendations, inspect the exact payload, approve sharing, then generate. Column aliases, counts, types, local candidates and any optional context go to Google. Avoid personal information in the context. The model selects and prioritizes evidence-backed actions. Validation rejects unknown fields, fabricated counts, changed explanations and unsupported parameters. Python supplies the measured facts and risk explanations. Exports include a deterministic summary. You can also let Gemini order verified findings by importance after reviewing the exact aggregate facts. See [structured outputs](https://ai.google.dev/gemini-api/docs/structured-output).

### Recommendation safeguards

Automatic imputation candidates are restricted to supported categorical, integer and decimal semantics. Protected name patterns, identifier-like fields, free text, ambiguous numeric text and fields without semantic information are excluded from automatic imputation suggestions. These heuristics reduce risk but cannot identify every sensitive field. Review every proposed operation before applying it.

Trim previews display visible markers for spaces, tabs, carriage returns and newlines. These markers affect only the preview, not the stored data. The sidebar reports the outcome of the most recent Gemini request; failed requests fall back to local recommendations.

## Testing and verification

The full regression suite passed on Windows: **82 passed in 8.06 seconds**, after the motion upgrade and upload-limit change.

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

Coverage includes semantic inference, numeric parsing, cleaning operations, outlier methods, validation, scoring, session history, recommendation safety, SDK request handling and summary ordering. Live Gemini recommendations were manually verified on Windows in the final release; summary generation was verified in an earlier version.

Browser motion verification on Chromium/Linux measured the gauge and metric animations, checked unrelated reruns and confirmed reduced-motion behavior. Gemini loading feedback was tested with a controlled substitute. Comparison charts reveal updated bars rather than interpolating between datasets; fast operations may finish before a loading indicator appears. See [motion verification](docs/motion/verification.md).

### Example manual verification

On a synthetic 515-row retail dataset, a reviewed plan removed 15 duplicate rows and trimmed 10 city values. The result contained 500 rows, with the quality score changing from 98.4764 to 99.3607. Missing values remained at 40 and global outlier flags increased from 99 to 102 as the statistical bounds were recalculated. The score is a heuristic, not an accuracy measure.

## Performance and validation

CleanIQ was manually evaluated on synthetic datasets containing up to **100,000 records**, including data quality detection, numerical validation, conversion safety and large-dataset handling.

### Dataset loading benchmarks

| Dataset size | Local (Windows) | Streamlit Community Cloud |
|---:|---:|---:|
| 10,000 records | 0.99 s | 5.4 s |
| 50,000 records | 1.6 s | 29 s |
| 100,000 records | 2.5 s | ~120 s |

These are observed manual timings from dataset loading to initial dashboard readiness, including initial profiling. They are not complete cleaning or export workflow timings, repeated-run averages, or production throughput measurements.

### Large-dataset validation

The 100,000-record evaluation covered data quality detection, numerical validation, data conversion safety and dataset handling. The assessment was qualitative; it does not establish detection accuracy, precision or recall. The smaller retail regression fixture above remains a separate functional verification example with known outcomes.

### Performance limitations

Local loading remained responsive across the tested sizes, while cloud loading slowed substantially at 50,000 and 100,000 records. The exact cause has not been isolated. Local execution is recommended for larger datasets; the hosted demo is best explored using the built-in sample or smaller files. The 100 MB upload setting is a file-size limit, not a verified processing capacity.

## AI-assisted development

CleanIQ was developed with AI assistance and refined through manual testing and regression checks. The following issues were identified and corrected during development:

|Issue|Resolution|
|-|-|
|Gemini rejected the generated structured schema|Used the SDK JSON schema configuration with the Pydantic-generated schema|
|Undefined percentages produced nonstandard JSON NaN values|Converted nonfinite outlier percentages to null and enabled strict JSON serialization|
|Imputation suggestions included email and ambiguous numeric text|Restricted automatic imputation candidates using semantic and protected-field checks; added two regression tests|
|Whitespace changes were difficult to see|Added visible markers to Trim previews|
|Sidebar connectivity remained unverified after a successful request|Tracked the latest request outcome|

The AI does not directly execute transformations. Python supplies measured evidence and performs the selected operations after user confirmation.

## Data handling and limits

Uploads and transformations stay in Streamlit session memory. Up to three previous frames and 500 audit events are retained. Save your work before the session ends. The default 100 MB upload limit can be set in .streamlit/config.toml. Memory needs can considerably exceed file size, especially for Excel. Excel archives retain a separate 150 MiB uncompressed-content limit. Processing at the full 100 MB upload cap has not been benchmarked. Duplicate or blank headers are rejected for correction. Excel identifiers formatted with display-only leading zeros should be stored as text before upload. Date conversion uses an explicit format. Ambiguous missing markers stay intact unless replaced manually. Row-order fills use the existing dataset order.

CSV exports prefix formula-like text with an apostrophe, including affected headers. XLSX exports store formulas from text as literal strings. Excel and CSV have different type and size limits. The quality report escapes uploaded text. Neither a security audit nor a production load benchmark has been performed.

## Verify and deploy

The public demo is deployed on [Streamlit Community Cloud](https://cleaniq-studio.streamlit.app). The following steps describe how to deploy your own instance.

See [testing notes](docs/testing.md), [development log](docs/development-log.md) and [portfolio notes](docs/portfolio.md) for supporting documentation. The latest verified regression result is recorded above; older supporting documents may describe earlier releases.

1. Create a GitHub repository and push the extracted project, including .streamlit/config.toml. Keep .env and .streamlit/secrets.toml private.
2. In [Streamlit Community Cloud](https://share.streamlit.io/), create an app, select the repository and branch, then set the entry point to app.py.
3. In advanced settings, select Python 3.12. Optionally paste the two entries from .streamlit/secrets.toml.example into Secrets and supply your own values.
4. Deploy, open the resulting URL in a fresh session, and run the sample walkthrough before adding the link to a portfolio.

## Future enhancements

* Disk-backed processing for datasets larger than memory.
* Broader semantic inference and configurable recommendation safeguards.
* Profile and optimize cloud startup and large-dataset loading.
* Broader performance benchmarking and independent security review.

## License

Released under the [MIT License](LICENSE).

