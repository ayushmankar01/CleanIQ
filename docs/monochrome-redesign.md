# Premium Monochrome implementation

## Visual changes by page

| Page | Implementation |
| --- | --- |
| Overview | Two states. New sessions open with a locally illustrated data-grid hero, file and sample actions, and a three-stage workflow. Loaded sessions show the actual filename, score, coverage, findings and direct navigation. |
| Upload Dataset | A larger file target displays supported formats, the configured limit, and processing context. Native delimiter, worksheet, preview and replacement controls are retained. |
| Data Profiling | A compact metric strip leads into the four evidence tabs. Chart heights adapt to horizontal category counts; inspection tables and statistics remain available. |
| AI Recommendations | Source and availability, Gemini metadata review and consent, and the filtered recommendation queue are visually distinct. Priority, risk, scope and estimated records remain visible. |
| Data Cleaning | The operation builder and ordered plan share a row on wide screens. Preview, whitespace markers, conversion warnings, confirmation and execution follow at full width. |
| Results & Comparison | Score movement, coverage and outcome changes appear first. Measurement tables, weighted contributions, flag attribution, previews and audit history follow. |
| Export Data | CSV and workbook preparation have dedicated panels. History, local and Gemini summaries, and the offline HTML report remain downloadable. |
| About CleanIQ | A product overview groups capabilities, implementation, privacy, configuration and limitations. |

## Modified and added files

Modified app.py, views/inspect.py, assets/workspace.css and .streamlit/config.toml. Replaced the two existing README screenshots at docs/overview-v2.png and docs/profiling.png with actual captures. Added views/components.py, assets/mark.svg, assets/refinement.svg, tests/test_presentation.py, this report, and nine page/state screenshots in docs/screenshots/.

The authoritative Windows source was used. The core directory, all three supplied test modules, requirements, export template and existing documentation text were preserved. The distributed archive omits the supplied data/Testing Export directory (previous user-generated analysis outputs), local caches, environments and credentials. Both reproducible datasets and their generators are included.

## Verification

- Original baseline on Python 3.12.16: 81 passed. Final suite: 82 passed (81 supplied plus one escaping regression). One deprecation warning originated in the installed AnyIO Pytest plugin.
- Chromium opened all eight pages, exercised the welcome and loaded states, uploaded CSV and XLSX, inspected profiling/outlier/validation controls, and verified disabled consent and execution controls. With no credentials, generation fell back to local recommendations.
- Accepted the sample duplicate recommendation, previewed and confirmed removal, checked 20 rows removed, prepared and downloaded an Excel workbook containing 980 records, downloaded CSV and HTML, then used undo and reset.
- Streamlit interaction checks separately exercised priority filtering, manual Trim preview, visible whitespace markers, and the offline summary fallback. Existing regressions cover validation, statistical fixtures, session isolation, stale previews and Gemini responses.
- Checked welcome-state document width at 1366×768, 1440×900, 1920×1080 and 390×844. Screenshots were captured in Chromium at 1440×900 using synthetic data only.
- Live Gemini was not invoked in this run. The prior Windows verification is documented in the supplied source. Native widgets, tables and narrow-screen sidebar behavior are provided by the pinned Streamlit release. A full keyboard/screen-reader audit and a repeat Windows run were outside this verification.

## Launch on Windows

Open PowerShell in the extracted folder containing app.py.

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
~~~
