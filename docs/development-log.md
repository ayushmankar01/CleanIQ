# AI development log

During implementation, Codex wrote the code and tests and made the corrections below. These are observed development errors. Gemini's live service was not involved.

|Stage|Original behavior and impact|Discovery and correction|Verification|
|-|-|-|-|
|First integration run|The recommendation builder used row.dtype to read a profiling field. Pandas returned the row object's own dtype. Calling lower() on it crashed the recommendations page.|The sample workflow failed when navigating to recommendations. Codex changed both field accesses to explicit dictionary-style indexing.|test\_recommendations and test\_session pass.|
|Conversion testing|A comparison involving nullable booleans tried to evaluate pandas.NA as a Python boolean. Conversion previews failed.|A parametrized operation test exposed the exception. Codex compared missingness separately and compared values only where both sides were populated.|The boolean-conversion case passes.|

During SDK integration testing, the generated response schema used Literal\[True]. The installed Google SDK rejected non-string literals while serializing the request. Codex switched the transport schema to a boolean and retained the local check that requires confirmation to be true. The mock HTTP round-trip regression test passes.

Malformed responses, invented column names and service timeouts in the test suite are deliberately simulated adversarial cases. No live Gemini failures were observed.

## V2 case study · mixed price data

**Human finding.** Ayush reported that V1 initially displayed zero outliers on his 515-row retail dataset. After manually converting Quantity and Unit\_Price, the app showed 99 flags. Removing 15 duplicates brought the total to 102. The previous profiler restricted IQR to columns already stored as numeric.

**Implemented change.** Codex added shared semantic inference and a temporary numeric representation for profiling and outlier inspection. This lets the user inspect flagged records before choosing whether to convert. Conversion previews separately count recognized numbers, approved markers, unparseable values and pre-existing blanks.

**Repeat check on the original retail CSV.** With the default global 1.5 IQR multiplier and minimum group size four, V2 flagged 99 price rows before any conversion. This included all five source indices 95–99, whose price was 9,999,999. The other 94 flags were prices of 55,000. The five extreme records are individually verified; the other flagged prices require business context. After deduplication, there were 97 price flags and five quantity flags, or 102 in total. The displayed thresholds and valid counts make the change inspectable.

The original had 40 missing cells and 15 duplicate rows. Email syntax flagged 10 populated fields. Two explicitly enabled non-negative rules flagged five quantities and five prices. The original CSV is excluded from the distribution. Tests use a separate deterministic fixture to assert known record identities.

**Score interpretation.** Deduplication improves uniqueness while conversion may reduce completeness or change the type checks that can be assessed. Results now reports the actual weighted change for each dimension. The score describes configured checks only.



\## V2 — Windows verification and live Gemini integration



Additional issues were identified during manual Windows testing and resolved through AI-assisted debugging and human verification.



| Issue | Correction | Verification |

| --- | --- | --- |

| Gemini structured schema rejected with HTTP 400 | Replaced response\_schema with response\_json\_schema using the Pydantic-generated JSON schema. | Live recommendations generated successfully. |

| Undefined percentages serialized as NaN | Converted non-finite outlier percentages to null and enabled strict JSON serialization. | Valid payload inspected and live request completed. |

| Unsafe email imputation recommendations | Added protected field-name and semantic restrictions. | Email imputation excluded from recommendations. |

| Inappropriate imputation for mixed numeric text | Restricted automatic imputation candidates to approved semantic classifications. | Mixed-type Quantity excluded from unsafe recommendations. |

| Connectivity status remained unverified after successful requests | Added request-based Gemini status tracking. | Successful connection status displayed in the application. |

| Leading and trailing spaces were difficult to distinguish in previews | Added visible whitespace markers to preview copies without modifying underlying values. | Ten whitespace corrections inspected and verified. |



\## Recommendation safety improvements



Automatic imputation recommendations now require suitable semantic evidence. Protected personal-information fields, identifier-like columns and unassessed fields are excluded from these candidates.



Two additional automated regression tests verify protected-field handling and behavior when semantic information is unavailable.



\## Verified cleaning case study



Using the original synthetic 515-row retail dataset, the user reviewed and accepted duplicate removal and city whitespace trimming through the Gemini-assisted workflow.



| Metric | Before | After |

| --- | ---: | ---: |

| Rows | 515 | 500 |

| Columns | 10 | 10 |

| Duplicate rows | 15 | 0 |

| Missing cells | 40 | 40 |

| Statistical outlier flags | 99 | 102 |

| Validation flags | 10 | 10 |

| Quality score | 98.4764 | 99.3607 |



The increase in statistical outlier flags reflects recalculated reference distributions rather than automatically indicating newly corrupted records.



The quality score represents configured assessment criteria, not model accuracy.



\## Final regression verification



\- Platform: Windows

\- Python: 3.13.13

\- pytest: 9.2.0

\- Result: 81 passed

\- Execution time: 15.26 seconds

\- Live Gemini recommendations and summary generation verified.

\- Temporary diagnostic logging removed.

\- Development backups moved outside the project directory.



The earlier statements regarding unverified Windows V2 execution and live Gemini connectivity describe the initial development stage and are superseded by this verification.



Public deployment remains unverified.

