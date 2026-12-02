# \# CleanIQ V2 — Testing and Verification

# 

# \## Automated test results

# 

# | Environment | Result |

# | --- | --- |

# | V1 baseline — Linux, Python 3.12.14 | 41 passed |

# | Initial V2 — Linux, Python 3.12.14 | 79 passed |

# | Initial V2 — Linux, Python 3.13.5 | 79 passed |

# | Updated V2 — Windows, Python 3.13.13 | 81 passed |

# 

# \### Latest regression results

# 

# \- Total tests: 81

# \- Passed: 81

# \- Failed: 0

# \- Skipped: 0

# \- Execution time: 15.26 seconds

# \- Test framework: pytest 9.2.0

# 

# \## Automated test coverage

# 

# \- CSV and Excel ingestion

# \- All 26 cleaning operations

# \- Semantic type inference

# \- Configurable numeric parsing

# \- Identifier protection

# \- Global and grouped outlier detection

# \- IQR, Z-score and modified Z-score methods

# \- Business validation rules

# \- Quality scoring and assessment coverage

# \- Recommendation safety restrictions

# \- Structured AI response validation

# \- Gemini SDK request handling

# \- Failure fallback

# \- Session history, undo and reset

# \- Report escaping and summary ordering

# 

# \## Manual Windows verification

# 

# The application was manually tested using a synthetic retail dataset containing 515 rows and 10 columns.

# 

# | Test | Result |

# | --- | --- |

# | Application startup | Passed |

# | CSV upload and profiling | Passed |

# | Mixed-type numeric conversion | Passed |

# | Global and grouped outlier inspection | Passed |

# | Email and non-negative validation | Passed |

# | Duplicate removal | Passed |

# | Whitespace preview and trimming | Passed |

# | Before-and-after comparison | Passed |

# | Undo and reset | Passed |

# | CSV and Excel export | Passed |

# | Audit history export | Passed |

# | HTML quality report | Passed |

# 

# \## Live Gemini integration

# 

# | Test | Result |

# | --- | --- |

# | API connectivity | Passed |

# | Payload inspection and sharing consent | Passed |

# | Structured response validation | Passed |

# | Rule-based fallback | Passed |

# | Live AI recommendations | Passed |

# | Recommendation integration with cleaning plan | Passed |

# | Operation preview | Passed |

# | Confirmed operation execution | Passed |

# | AI-prioritized cleaning summary | Passed |

# 

# \## Reproducing automated tests

# 

# From the project root on Windows:

# 

# ```powershell

# .\\.venv\\Scripts\\python.exe -m pytest -v

# ```

# 

# Alternatively, in an activated Python environment:

# 

# ```bash

# python -m pytest -q

# ```

# 

# \## Test limitations

# 

# The reported results apply to the tested environments, datasets and scenarios. Passing all automated tests does not guarantee the absence of defects.

# 

# Production load testing, an independent security audit and public deployment verification have not yet been performed. Existing documentation screenshots originate from earlier V2 verification.

