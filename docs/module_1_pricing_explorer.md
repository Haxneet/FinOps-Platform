# Module 1 — Cloud Service Pricing Explorer

**Developer:** Areeba Minhaj

## Overview
The Cloud Service Pricing Explorer retrieves cloud service pricing through the Floci Pricing API using Boto3. Users can explore available services, filter resource configurations, compare unit prices and calculate estimated usage costs through a Streamlit dashboard.



## Implemented Functionality
-Retrieve available cloud services.

-Retrieve supported service attributes and configuration options.

-Filter pricing by region and resource configuration.

-Display pricing information in a structured table.

-Calculate estimated usage costs.

-Store pricing records in a reusable JSON catalog.

-Refresh the pricing catalog.

-Handle unavailable pricing and API connection errors.

## Dashboard Interface

The Pricing Explorer provides a wide-layout interactive dashboard with:

- Sidebar controls for service selection, region and resource configuration.
- KPI cards displaying available services, catalog records, priced regions and matching records.
- Interactive Plotly charts comparing unit prices and estimated monthly costs.
- Dedicated tabs for pricing overview, cost estimation, stored catalog and assumptions.
- Dynamic cost calculations based on selected resources and usage quantities.

The redesigned interface preserves the existing Floci Pricing API integration, pricing calculations and reusable catalog storage.

## Pricing Source and Assumptions

-Pricing source: Floci Pricing API.

-Floci version tested: 2.1.0.

-Endpoint: http://localhost:4566.

-Currency: USD.

-Pricing model: On-Demand.

-Available priced region: us-east-1.

-Default monthly compute usage: 730 hours.

-Storage usage is measured in GB-months.

-Lambda request pricing is calculated using the number of requests.

The estimated cost is calculated by multiplying the unit price by the usage quantity.

## Retrieved Pricing
Service  |  Configuration           |  Unit  |  Price (USD)
EC2      | t3.micro, Linux, Shared  |  Hour  |  0.0104
EC2      | m5.large, Linux, Shared  |  Hour  |  0.096
EC2      | c5.large, Linux, Shared  |  Hour  |  0.085
S3       | Standard storage         |GB-month|  0.023
Lambda   | Function requests        | Request|  0.0000002

## Data Storage
Retrieved pricing records are stored in data/pricing/pricing_catalog.json.

The catalog contains pricing records, currency, source, retrieval timestamp and record count. Other modules can access the stored pricing information for cost estimation and optimization.

## Limitations
Floci provides a limited pricing catalog. Some advertised regions and resource configurations do not have corresponding pricing records.

During testing, five pricing records were available across EC2, S3 and Lambda, all located in us-east-1.

Unavailable prices are not treated as zero-cost resources. The estimator supports individual pricing dimensions and does not calculate multi-tier pricing, taxes, discounts, free-tier allowances or additional service charges.

## Testing
Automated tests are located in tests/test_module_1.py.

Testing covers API operations using mocked responses, price parsing, cost calculations, input validation, catalog storage and catalog refreshing.

All 21 automated test cases passed. Live Floci connectivity and Streamlit functionality were also verified manually.