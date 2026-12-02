# CleanIQ Studio motion verification

The source for this upgrade was CleanIQ_Studio.zip. The 82 existing tests passed in 6.89 seconds with one pytest plug-in deprecation warning. The release archive was compared against that source for byte-identical tests, analytical core, report and export implementations, Gemini integration, data and dependency manifest.

The 22.8-second walkthrough records the running application in Chromium 158 on Linux. The normal workflow used local recommendations, two plan additions, reorder in both directions, removal, preview, confirmation, apply, comparison and workbook preparation. The sample ended with 980 rows. Raw frame measurements and additional controlled browser experiments accompany this report.

| Animation | Technique | Status | Browser verification | Limitation |
|---|---|---|---|---|
| Welcome illustration | Independent vertical translation, 6-second cycle | Working | Float timeline advanced while the illustration stayed in its original container | Loop has no terminal state |
| Headline, description, three workflow sections | Opacity and translation with staggered delays | Working | Multiple intermediate frames on heading, paragraph and sections | Plays on welcome mount |
| Quality ring and score | Registered CSS angle and frame-based formatted counter | Working | Observed 0°, 137.388° and 356.959°. Number read 0.0, 57.2 and 99.2 at those frames | Number rounds to one decimal; ring uses underlying score |
| Five dimension bars | Width keyframes from previous measured value | Working | All five began at zero. Four advanced to their calculated widths | The sample's unassessed dimension correctly stayed at zero |
| Finding counts and feedback | Shared counters, native action, hover and press transform | Working | Four final counts matched 20, 20, 8 and 0. Selecting Missing cells opened detailed findings | Press lasts until release or navigation |
| Global KPI numbers | 720 ms requestAnimationFrame interpolation, server-retained previous display values, tabular numerals | Working | Sampled integers, grouped thousands, decimals, negative values and percentages. A profile toggle left all seven counters at their targets without replay | Equal values, including zero, intentionally remain still |
| Sidebar selection and hover | Border and background transitions, brief inset selection accent | Working | Browser logged intermediate transition frames as navigation changed. Collapse and expand restored navigation | Indicator animates within the selected row |
| Profile tabs, bars and donut | Tab-panel entrance, clipped SVG bar reveal and staggered sector fades | Working | Chart and active panel timelines advanced during profiling and tab changes | Sector opacity changes; sector angles remain accurate |
| Assistant request and accent | Real request-scoped status, rotating indicator and icon-opacity cycle | Verified with controlled timing | Browser recorded intermediate rotations and an animated accent while an isolated test replacement occupied the Gemini call site. Consent was required | No live Google request. Very short real operations can finish before the browser paints |
| Generated proposals, add and dismiss | Generation-keyed card entrances, activation feedback, toast and changed counts | Working | Three generated card entrances started and ended in the controlled run. Normal run captured add and dismiss animations and changed summary counters | A fast rerun can shorten exit feedback |
| Plan stages, add, reorder and remove | Stage accent, operation heading entrances and native toasts | Working | Build, preview and confirmation workflow executed. Both reorder directions and removal produced feedback | Reordering uses a status toast rather than dragging or interpolating row positions |
| Preview, apply and success | Shared counters, execution-scoped status and success toast | Working | Affected count reached 20, row change reached −20, and apply completed after confirmation. Processing rotation sampled separately under controlled timing | Execution speed determines indicator visibility |
| Comparison scores, outcomes and verified improvement | Counters, SVG reveal and measured duplicate-reduction feedback | Working | Current score changed from 99.16 to 99.82. Point change reached 0.66 and removed duplicate count reached 20 | Charts reveal updated geometry; bars do not interpolate between datasets. Success caption refers only to exact duplicates |
| Export hover, buttons, processing and ready states | Card elevation, press transition, scoped status and ready-state entrances | Working | Browser recorded elevation, workbook-ready alert and report-ready entrance. Controlled timing captured workbook and report rotations during actual generation | Ready indicates that a file can be downloaded. Browser download completion is not observed |
| Reduced motion | Media query and JS preference check | Working | Fresh reduced-motion welcome and Overview had no custom animations. Gauge showed its final angle and all counts had their final text | Tested in Chromium |
| Production branding | Streamlit viewer toolbar, scoped control selectors and PNG generated from the existing mark | Working | Browser read the requested title and custom icon. Sidebar omitted V2, About retained it. No visible default controls at widths 412–1440 and browser viewport zoom up to 150%. Sidebar collapse and expand exercised | Chromium viewport zoom and additional content scaling tested. Native Windows and other browser engines were not tested |

## Changed application files

- app.py
- .streamlit/config.toml
- assets/workspace.css
- assets/motion.js (new)
- assets/favicon.png (new)
- views/components.py
- views/dashboard.py
- views/workbench.py

New verification files are grouped in docs/motion. browser-trace.json contains timeline ranges and successive displayed KPI readings. accessibility-and-gauge.json contains actual computed angles, widths and rerun checks. browser-zoom.json records viewport zoom. metric-formats.json tests the production metric component with representative formatted inputs. controlled-timing.json records transient states observed using a QA-only delayed Gemini substitute and delayed calls around real local processing. The release contains no artificial processing delays.
