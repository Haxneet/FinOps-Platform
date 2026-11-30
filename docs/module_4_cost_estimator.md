# Module 4 – Cloud Infrastructure Cost Estimator

**Developer:** Bhawandeep Kaur Gill

## Overview

This module estimates infrastructure costs using saved configurations from Module 3. It retrieves pricing from the Floci Pricing API and uses documented pricing assumptions when API pricing is unavailable.

## Supported Services

| Service | Cost Components |
|---|---|
| EC2 | Instance usage and storage |
| S3 | Storage |
| DynamoDB | Read requests, write requests and storage |
| Lambda | Invocations and execution duration |
| RDS | Database instances and storage |

## Features

- Integration with saved infrastructure scenarios from Module 3.
- Hourly, daily, monthly and annual cost estimates.
- Service-level and resource-component cost breakdowns.
- Interactive bar and donut charts.
- Pricing source identification.
- Pricing limitations and regional warnings.
- CSV export functionality.

## Implementation Files

| File | Purpose |
|---|---|
| `logic/pricing_service.py` | Pricing API retrieval and fallback mechanism |
| `logic/cost_estimator.py` | Infrastructure cost calculations |
| `pages/5_Cost_Estimator.py` | Streamlit dashboard |
| `tests/test_module_4.py` | Automated unit tests |

## Pricing Assumptions

- All prices are in USD.
- Monthly estimates use 730 hours.
- Daily estimates are calculated using 365 days per year.
- Annual estimates assume 12 identical months.
- On-Demand pricing is assumed.
- Infrastructure usage is hypothetical.
- Missing regional prices use us-east-1 baseline assumptions with warnings.
- Free-tier discounts, taxes and additional unconfigured charges are excluded.
- Lambda uses x86 execution pricing assumptions.
- RDS assumes Single-AZ deployment.
- DynamoDB assumes one billable request unit per configured request.

## Fallback Pricing

| Component | Assumed Rate |
|---|---:|
| EC2 EBS storage | $0.08/GB-month |
| DynamoDB reads | $0.125/million |
| DynamoDB writes | $0.625/million |
| DynamoDB storage | $0.25/GB-month |
| Lambda requests | $0.20/million |
| Lambda execution | $0.0000166667/GB-second |
| RDS storage | $0.115/GB-month |

EC2 instance, RDS instance and S3 storage fallback rates are obtained from `common/pricing.py`.

## Example Results

| Scenario | Monthly Cost | Annual Cost |
|---|---:|---:|
| E-commerce Application | $81.05 | $972.62 |
| Development Environment | $32.64 | $391.68 |
| Production Environment | $246.80 | $2,961.64 |

## Testing

Fourteen automated tests were implemented for Module 4, covering individual service calculations, pricing sources, zero usage, regional warnings, combined estimates and time-period calculations.

The complete project test suite returned:

```text
47 passed in 0.90s
```

Automated tests use mocked pricing responses. Floci integration was tested separately through manual API requests.

## Limitations

Floci provides a limited pricing catalog. Unsupported prices are calculated using documented assumptions rather than live AWS pricing.

The estimator relies on configurations validated by Module 3. It does not independently perform comprehensive input validation.

The calculated costs are estimates and do not represent actual AWS billing.