# Module 7 — Intelligent Cost Optimizer

## Overview

The Intelligent Cost Optimizer uses a rule-based analysis to identify cloud cost optimization opportunities, generate recommendations, calculate potential savings and evaluate infrastructure spending against configurable budget and cost reduction targets.

## Implemented Functionality

- Generate and rank cost optimization recommendations.
- Integrate rightsizing analysis from Module 10.
- Calculate monthly and annual savings.
- Prevent duplicate savings for the same resource.
- Compare original and optimized infrastructure costs.
- Evaluate budget and cost reduction targets.
- Display interactive tables, filters and charts through Streamlit.

## Dashboard Interface

The Cost Optimizer provides a wide-layout interactive dashboard with:

- Sidebar controls for monthly budget and target cost reduction.
- KPI cards displaying original cost, optimized cost, monthly savings and annual savings.
- Interactive savings distribution and strategy comparison charts.
- Ranked optimization recommendations with strategy filtering.
- Dedicated tabs for overview, recommendations, budget analysis and methodology.
- Dynamically generated optimization findings and budget evaluations.

The redesigned interface preserves the existing rule-based optimization engine, pricing assumptions and integration with Module 10.

## Data Sources and Integration

- `data/sample/optimization_resources.csv`: Ten simulated infrastructure resources.
- `data/sample/resource_utilization.csv`: Ten simulated EC2 resources analyzed by Module 10.
- Module 1: Provides stored Floci pricing records.
- Module 10: Provides resource analysis and rightsizing recommendations.
- Reference pricing: Used when Floci pricing is unavailable.

Although the infrastructure data is simulated, recommendations and savings are dynamically calculated from the input records.

## Optimization Strategies

| Strategy | Description | Monthly Savings |
|---|---|---:|
| Rightsizing              | Recommend smaller EC2 configurations based on utilization. | $123.23 |
| Idle Resource Removal    | Remove eligible unused resources.                          | $100.45 |
| Resource Scheduling      | Reduce unnecessary running hours.                          | $319.11 |
| Storage Optimization     | Move eligible data to S3 Standard-IA.                      | $157.50 |
| Commitment-Based Pricing | Estimate discounts for predictable workloads.              | $690.00 |
| **Total** | | **$1,390.29** |

## Pricing and Usage Assumptions

- Currency: USD.
- Region: us-east-1.
- Billing period: Monthly.
- EC2: Linux, shared tenancy, On-Demand baseline pricing.
- Standard running hours: 730 hours/month.
- Scheduled running hours: 176 hours/month.
- S3 Standard-IA reference rate: $0.0125/GB-month.
- Simulated commitment discounts: 20% and 25%.
- Additional infrastructure costs are simulated.
- Monthly budget: $5,000.
- Target cost reduction: 15%.

## Calculations

| Calculation | Formula |
|---|---|
| Rightsizing savings | Current cost − Proposed cost |
| Idle resource savings | Current monthly cost |
| Scheduled resource cost | Current cost × Optimized hours / Current hours |
| Optimized storage cost | Storage quantity × Proposed rate |
| Commitment savings | Current cost × Discount / 100 |
| Total monthly savings | Sum of selected recommendation savings |
| Optimized infrastructure cost | Original cost − Total savings |
| Cost reduction (%) | Total savings / Original cost × 100 |
| Annual savings | Monthly savings × 12 |

Recommendations are ranked by monthly savings. Only the highest-saving recommendation per resource identifier is retained to prevent double-counting. Resources without recommendations remain included in the original infrastructure cost.

## Optimization Results

| Metric | Result |
|---|---:|
| Total resources | 20 |
| Recommendations | 12 |
| Optimization strategies | 5 |
| Original monthly cost | $4,983.71 |
| Optimized monthly cost | $3,593.42 |
| Monthly savings | $1,390.29 |
| Annual savings | $16,683.48 |
| Estimated cost reduction | 27.90% |
| Remaining monthly budget | $1,406.58 |
| Reduction target achieved | Yes |

## Limitations and Performance Considerations

- Infrastructure data, eligibility and commitment discounts are simulated.
- Recommendations use rule-based analysis rather than machine learning.
- Storage retrieval, transition and minimum-duration charges are excluded.
- Annual savings assume consistent monthly usage and pricing.
- Rightsizing requires CPU, memory, network and disk capacity validation.
- Resource removal and scheduling require dependency and availability checks.
- Storage and commitment recommendations require access pattern and workload validation.
- Recommendations do not automatically modify infrastructure or guarantee unchanged performance.

## Testing

Automated tests are located in `tests/test_module_7.py` and cover optimization strategies, module integration, eligibility, invalid inputs, dynamic calculations, ranking, duplicate prevention and budget evaluation.

All 61 automated test cases across Modules 1, 7 and 10 passed successfully.

## Conclusion

The simulated infrastructure achieves an estimated cost reduction of 27.90%, exceeding the 15% target while remaining within the $5,000 monthly budget. Actual implementation requires further performance and operational validation.