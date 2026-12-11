
#Business logic for Module 1: Cloud Service Pricing Explorer.
import json
import math

from pathlib import Path
from datetime import datetime, timezone
from common.floci import client

# defines the location of the reusable pricing catalog
PRICING_FILE = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "pricing"
    / "pricing_catalog.json"
)

#this function retrieves the AWS services supported by the floci pricing api
def get_available_services() -> list[dict]:

    #i am reusing the client factory from common/floci.py therefore i dont need to configure boto3 or the endpoint
    pricing = client("pricing")

    #a paginator retrieves all pages of api results rather than just the first page
    paginator = pricing.get_paginator("describe_services")

    services = []

    for page in paginator.paginate():

        #this adds the services from each response page into one list
        services.extend(page.get("Services", []))

    return services


#this function determines which configuration options are relevant to the selected service
"as each aws service has different pricing attributes"
def get_service_attributes(service_code: str) -> list[str]:

    services = get_available_services()

    for service in services:
        if service["ServiceCode"] == service_code:
            return service.get("AttributeNames", [])

    return []


#this function retrieves the possible values for a specific attributes
def get_attribute_values(
    service_code: str,
    attribute_name: str,
) -> list[str]:
    """Retrieve available values for a service attribute."""

    pricing = client("pricing")
    paginator = pricing.get_paginator("get_attribute_values")

    values = []

    for page in paginator.paginate(
        ServiceCode=service_code,
        AttributeName=attribute_name,
    ):
        for attribute in page.get("AttributeValues", []):
            values.append(attribute["Value"])

    return sorted(set(values))


# retrieves product records based on the selected service and filters
def get_products(
    service_code: str,
    filters: dict[str, str] | None = None,
) -> list[dict]:

    pricing = client("pricing")
    paginator = pricing.get_paginator("get_products")

    # convert the selected filters into the format required by AWS
    api_filters = []

    for field, value in (filters or {}).items():
        api_filters.append({
            "Type": "TERM_MATCH",
            "Field": field,
            "Value": value,
        })

    products = []

    # retrieve all matching product records
    for page in paginator.paginate(
        ServiceCode=service_code,
        Filters=api_filters,
    ):
        for item in page.get("PriceList", []):

            # convert the JSON string into a Python dictionary
            product = json.loads(item)
            products.append(product)

    return products



# extracts relevant pricing information from the product records
def parse_pricing(products: list[dict]) -> list[dict]:

    pricing_records = []

    for item in products:

        # retrieve the product and its configuration attributes
        product = item.get("product", {})
        attributes = product.get("attributes", {})

        # retrieve the on-demand pricing terms
        on_demand = item.get("terms", {}).get("OnDemand", {})

        for term in on_demand.values():

            # each product can have multiple pricing dimensions
            dimensions = term.get("priceDimensions", {})

            for dimension in dimensions.values():

                # retrieve the price in USD
                usd_price = dimension.get(
                    "pricePerUnit", {}
                ).get("USD")

                # skip missing or invalid prices
                try:
                    price = float(usd_price)
                except (TypeError, ValueError):
                    continue

                if not math.isfinite(price) or price < 0:
                    continue

                # create a simplified pricing record
                record = {
                    "service": item.get("serviceCode"),
                    "sku": product.get("sku"),
                    "product_family": product.get("productFamily"),
                    "region": attributes.get("regionCode"),
                    "location": attributes.get("location"),
                    "instance_type": attributes.get("instanceType"),
                    "operating_system": attributes.get("operatingSystem"),
                    "tenancy": attributes.get("tenancy"),
                    "storage_class": attributes.get("storageClass"),
                    "volume_type": attributes.get("volumeType"),
                    "group": attributes.get("group"),
                    "group_description": attributes.get("groupDescription"),
                    "description": dimension.get("description"),
                    "unit": dimension.get("unit"),
                    "price_usd": price,
                    "begin_range": dimension.get("beginRange"),
                    "end_range": dimension.get("endRange"),
                    "rate_code": dimension.get("rateCode"),
                    "effective_date": term.get("effectiveDate"),
                    "pricing_model": "On-Demand",
                    "source": "Floci Pricing API",
                }

                pricing_records.append(record)

    return pricing_records



# stores retrieved pricing records in a local JSON file
def save_pricing_data(records: list[dict]) -> Path:

    # create the pricing directory if it does not exist
    PRICING_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    # include metadata about the stored pricing information
    catalog = {
        "source": "Floci Pricing API",
        "currency": "USD",
        "retrieved_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "record_count": len(records),
        "records": records,
    }

    # write to a temporary file before replacing the catalog
    temporary_file = PRICING_FILE.with_suffix(".tmp")

    with temporary_file.open("w", encoding="utf-8") as file:
        json.dump(catalog, file, indent=2)

    temporary_file.replace(PRICING_FILE)

    return PRICING_FILE


# retrieves previously stored pricing information
def load_pricing_data() -> list[dict]:

    # return an empty list if no pricing catalog exists
    if not PRICING_FILE.exists():
        return []

    # read the stored JSON pricing catalog
    with PRICING_FILE.open("r", encoding="utf-8") as file:
        catalog = json.load(file)

    return catalog.get("records", [])



# retrieves and stores pricing for all supported services
def refresh_pricing_catalog() -> list[dict]:

    services = get_available_services()

    all_records = []

    for service in services:

        service_code = service["ServiceCode"]

        # retrieve product information
        products = get_products(service_code)

        # extract pricing information
        records = parse_pricing(products)

        # combine pricing records from all services
        all_records.extend(records)

    # avoid overwriting an existing catalog with empty data
    if not all_records:
        raise ValueError("No pricing records were retrieved.")

    # store the complete pricing catalog
    save_pricing_data(all_records)

    return all_records



# calculates estimated cost based on a pricing record and usage
def calculate_estimated_cost(
    record: dict,
    quantity: float,
) -> float:

    if not math.isfinite(quantity) or quantity < 0:
        raise ValueError("Usage must be a finite, non-negative number.")

    # retrieve the supported pricing range
    begin_range = float(record.get("begin_range") or 0)

    end_range = float(
        record.get("end_range") or "inf"
    )

    # this calculation supports pricing starting at zero
    if begin_range != 0:
        raise ValueError(
            "This pricing tier requires a tiered cost calculation."
        )

    # prevent calculations beyond the available pricing tier
    if quantity > end_range:
        raise ValueError(
            "Usage exceeds the available pricing range."
        )

    # calculate the estimated cost
    return record["price_usd"] * quantity




# retrieves metadata about the stored pricing catalog
def get_catalog_metadata() -> dict:

    if not PRICING_FILE.exists():
        return {}

    with PRICING_FILE.open("r", encoding="utf-8") as file:
        catalog = json.load(file)

    return {
        "source": catalog.get("source"),
        "currency": catalog.get("currency"),
        "retrieved_at": catalog.get("retrieved_at"),
        "record_count": catalog.get("record_count", 0),
    }
