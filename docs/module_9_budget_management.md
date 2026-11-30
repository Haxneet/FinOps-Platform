# Module 9 – Cloud Budget Management

**Developer:** Bhawandeep Kaur Gill

## Overview

This module allows organizations to create monthly cloud budgets, monitor departmental spending, calculate budget utilization and identify potential overspending using the Floci Budgets API.

## Features

- Create, retrieve, update and delete monthly budgets.
- Initialize five default departmental budgets.
- Configure simulated spending.
- Retrieve Floci-reported spending.
- Calculate budget utilization, remaining balance and overspending.
- Display threshold alerts.
- Visualize allocated budgets and spending.
- Export budget reports in CSV format.

## Implementation Files

| File | Purpose |
|---|---|
| `logic/budget_management.py` | Budget API operations and calculations |
| `pages/9_Budget_Management.py` | Streamlit dashboard |
| `tests/test_module_9.py` | Automated tests |
| `common/data.py` | Shared default departmental budgets |

## Floci API Operations

The following operations were successfully tested using Floci 2.3.0-compat:

- `create_budget`
- `describe_budget`
- `describe_budgets`
- `update_budget`
- `delete_budget`

All five operations were supported by the local emulator.

## Budget Thresholds

| Utilization | Status |
|---|---|
| Below 50% | Within Budget |
| 50% to below 80% | Normal |
| 80% to below 100% | Warning |
| Exactly 100% | Reached |
| Above 100% | Exceeded |

## Calculations

- Budget utilization = Spending / Allocated Budget × 100
- Remaining budget = Allocated Budget − Spending
- Overspending = Maximum of zero or Spending − Allocated Budget

## Demonstration Results

| Department | Budget | Spending | Utilization | Status |
|---|---:|---:|---:|---|
| Development | $1,000 | $500 | 50% | Normal |
| E-commerce | $3,000 | $2,400 | 80% | Warning |
| Analytics | $1,500 | $1,500 | 100% | Reached |
| Customer Services | $800 | $960 | 120% | Exceeded |
| IT Operations | $700 | $210 | 30% | Within Budget |

Total allocated budget: $7,000

Total simulated spending: $5,570

Remaining budget: $1,430

Overall utilization: 79.6%

## Testing

Module 9 includes 27 automated tests covering threshold boundaries, budget calculations, input validation, API operations, spending sources and departmental initialization.

The complete project test suite returned:

```
74 passed in 0.95s
```

Automated API tests use mocked responses. Manual API integration tests were also performed against the running Floci container.

## Limitations

- Floci-reported spending does not represent real AWS billing.
- Simulated spending is maintained in the Streamlit session.
- Budget definitions did not survive a Docker container restart under the tested configuration.
- Default departmental budgets can be restored using the initialization button.
- Custom budgets and modified budget limits must be recreated after a restart.
- Threshold alerts are displayed within the dashboard rather than sent externally.
- Organization totals assume that individual budgets do not overlap.

## Future Improvements

- Persistent budget storage across container restarts.
- Integration with actual AWS billing data.
- Automated email or notification alerts.