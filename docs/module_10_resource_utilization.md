# Module 10 — Resource Utilization and Rightsizing

## Overview

The Resource Utilization and Rightsizing module analyzes EC2 resource utilization to identify underutilized, adequately utilized, overloaded and capacity-constrained resources. It recommends alternative instance configurations and estimates potential cost savings while considering workload capacity requirements.

## Implemented Functionality

- Analyze average and peak CPU and memory utilization.
- Evaluate peak network and disk utilization.
- Classify resources based on utilization thresholds.
- Identify potential rightsizing candidates.
- Calculate projected CPU and memory utilization.
- Compare current and proposed monthly costs.
- Calculate monthly and annual potential savings.
- Display utilization charts and recommendations through Streamlit.

## Dashboard Interface

The Resource Utilization dashboard provides a wide-layout interactive interface with:

- Sidebar filters for utilization status, instance type and rightsizing candidates.
- KPI cards displaying resource counts, underutilized resources, overloaded resources and rightsizing candidates.
- A resource health distribution chart.
- An interactive CPU and memory utilization scatter plot with threshold indicators.
- Detailed utilization analysis and rightsizing recommendations.
- Dedicated tabs for utilization overview, rightsizing, financial impact and methodology.

The redesigned interface preserves the existing utilization classification rules, projected capacity calculations and pricing integration.

## Data Source

The module uses `data/sample/resource_utilization.csv`, containing ten simulated EC2 resources with different utilization patterns.

The dataset includes resource identifiers, instance types, regions, average and peak utilization measurements, and monthly running hours.

The utilization measurements are simulated and are not collected directly from AWS CloudWatch.

## Analysis Rules

| Condition                                                                      | Classification or action |
|---|---|
| Peak CPU or memory at least 90%                                                | Overloaded |
| Peak network or disk at least 80%, without CPU or memory overload              | Capacity constrained |
| Average CPU and memory below 30%, with CPU and memory peaks no higher than 80% | Underutilized, subject to other capacity checks |
| Remaining resources                                                            | Adequately utilized |
| Projected peak CPU and memory no higher than 80%                               | Required for downsizing |
| Peak network and disk below 40%                                                | Required for downsizing |

The module evaluates peak utilization before average utilization to avoid recommending smaller instances for resources experiencing significant workload spikes.

## Pricing Source and Assumptions

- Region: us-east-1.
- Currency: USD.
- Pricing model: On-Demand.
- Operating system: Linux.
- Tenancy: Shared.
- Monthly running hours: 730 per sample resource.
- Primary pricing source: Module 1 Floci pricing catalog.
- Secondary pricing source: Project reference prices when Floci pricing is unavailable.

The pricing source is displayed for both current and proposed configurations.

## Calculations

Monthly cost = Hourly price × Monthly running hours

Projected CPU utilization = Current peak CPU × Current vCPUs / Proposed vCPUs

Projected memory utilization = Current peak memory × Current memory capacity / Proposed memory capacity

Monthly savings = Current monthly cost − Proposed monthly cost

Savings percentage = Monthly savings / Current monthly cost × 100

Annual savings = Monthly savings × 12

## Results

| Metric | Result |
|---|---:|
| Total resources | 10 |
| Underutilized resources | 5 |
| Adequately utilized resources | 2 |
| Overloaded resources | 3 |
| Capacity-constrained resources | 0 |
| Rightsizing candidates | 4 |
| Current monthly cost | $767.38 |
| Proposed monthly cost | $644.15 |
| Potential monthly savings | $123.23 |
| Potential annual savings | $1,478.76 |
| Potential cost reduction | 16.06% |

## Rightsizing Recommendations

| Resource | Current instance | Proposed instance | Monthly savings |
|---|---|---|---:|
| Development Server | m5.xlarge | m5.large | $70.08 |
| Backend API Server | t3.large | t3.medium | $30.37 |
| Reporting Server | t3.medium | t3.small | $15.19 |
| Internal Tools Server | t3.small | t3.micro | $7.59 |

## Module Integration

Module 10 retrieves stored pricing records from Module 1 through `load_pricing_data()`.

The resource analysis and savings calculations can also be reused by Module 7 to generate cost optimization recommendations.

## Limitations

- Resource utilization data is simulated.
- Instance comparisons are limited to supported EC2 configurations.
- Utilization thresholds are project-defined assumptions.
- Projected utilization does not guarantee equivalent application performance.
- T3 CPU credits, network capacity and disk throughput require additional validation.
- Storage, data transfer, taxes and additional infrastructure charges are excluded.
- Overloaded resources receive scaling or upgrade review recommendations rather than automatic configuration changes.
- Recommendations do not modify deployed infrastructure.

## Testing

Automated tests are located in `tests/test_module_10.py`.

Testing covers dataset loading, pricing retrieval, fallback pricing, utilization classification, projected utilization, rightsizing recommendations, invalid inputs and savings calculations.

The Streamlit dashboard was also manually tested to verify resource filtering, visualization and cost comparisons.

## Reference

Week 10 Lab — AWS Lambda Power Tuning: Optimizing Memory, Performance, and Cost Using Floci.

The lab's cost-performance optimization methodology was adapted for EC2 resource rightsizing.