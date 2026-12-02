# CleanIQ Studio release verification

The recommendations queue exposes supporting evidence, AI connection status and consent controls. The cleaning workspace supports ordered operations, preview and explicit confirmation. Comparison shows the original and current results together. Export groups cleaned data and audit files by purpose.

All 82 existing regression tests passed before and after the changes. The analytical core, tests and dependency manifest were compared byte for byte with the source archive.

Chromium verification covered all eight pages, CSV upload, consent controls, dismissing and restoring recommendations, adding and reordering two operations, preview, confirmation, apply, undo, reset and all six download formats. Both CSV and Excel contained 980 cleaned records from the 1,000-row sample. The audit log recorded duplicate removal followed by missing-value replacement. Nine screenshots in docs/screenshots show the running application at 1440 × 1000 and 100% zoom.

Verification used Linux Chromium. Native Windows execution and a live Gemini API request were outside the verified coverage. The test runner emitted one dependency deprecation warning.

## Changed or added files relative to the Colour Dashboard archive

- app.py
- assets/workspace.css
- docs/screenshots/about.png
- docs/screenshots/cleaning.png
- docs/screenshots/comparison.png
- docs/screenshots/export.png
- docs/screenshots/overview.png
- docs/screenshots/profile.png
- docs/screenshots/recommendations.png
- docs/screenshots/upload.png
- docs/screenshots/welcome.png
- views/components.py
- views/dashboard.py
- views/workbench.py
- docs/final-experience.md
- docs/test-results.txt
