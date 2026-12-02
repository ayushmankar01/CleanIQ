# Colour dashboard update

The Overview uses the active profile to show a score ring, assessed quality dimensions, rule coverage, and four independent issue counts. Each issue card opens its matching evidence. Missing records and duplicate groups have row previews. Statistical outliers open the inspector, and validation opens the rules tab. A count of zero is accompanied by “No active checks” when validation has no findings or rules to evaluate.

The recommended next step follows session state. It gives priority to a pending plan, the comparison after applied changes, or an available recommendation from the current source. With no available recommendation, it directs the user to remaining findings or to exports. Recommendation cards retain their priority, risk, source, affected-record estimates, acceptance and dismissal controls. The optional Gemini section contains the exact payload and explicit consent.

Amber identifies missing values, coral duplicate findings, orchid statistical outliers, teal validation, and blue dataset information. Neutral grey and violet distinguish original and current measurements. Status text accompanies colours, and confirmation remains required before changes. The workflow indicator reflects the current plan and prepared workbook. “Available” describes an export option; it does not certify that a file has been downloaded.

## Verification

The 82 existing tests passed on the starting project and on the updated application. The core modules, test modules, export template and dependency list were checked against the starting archive.

Chromium captured all eight pages and both Overview states at a 1440 × 900 CSS-pixel viewport with device pixel ratio 1 and visual viewport scale 1. Browser checks exercised all four issue-card destinations, suggested next actions for a messy and a clean file, recommendation acceptance, preview and confirmation, duplicate removal, comparison, workbook preparation and narrow-screen overflow. Screenshots use synthetic data.

Live Gemini and Windows-specific rendering were not independently repeated in this update. Report exports retain their existing self-contained print styling.

## Files

Changed app.py, views/components.py, views/inspect.py, assets/workspace.css, assets/refinement.svg and .streamlit/config.toml. Added views/dashboard.py. Updated the screenshots under docs/ and added this verification note.
