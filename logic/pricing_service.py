"""Pricing retrieval and fallback support for Module 4."""
from common.pricing import EC2_HOURLY, RDS_HOURLY, S3_CLASSES
import json
import logging
import math

from botocore.exceptions import BotoCoreError, ClientError

from common.floci import client

logger = logging.getLogger(__name__)

# Documented fallback pricing assumptions.
# Approximate us-east-1 prices in USD.
# These values are not retrieved from Floci.

FALLBACK_REGION = "us-east-1"

FLOCI_SOURCE = "Floci Pricing API"
FALLBACK_SOURCE = "Documented pricing assumption"

REGION_LOCATIONS = {
    "us-east-1": "US East (N. Virginia)",
    "us-west-2": "US West (Oregon)",
    "ca-central-1": "Canada (Central)",
}

# Storage pricing per GB-month
EBS_STORAGE_PER_GB = 0.08
RDS_STORAGE_PER_GB = 0.115

# DynamoDB On-Demand pricing assumptions
DYNAMODB_READ_PER_MILLION = 0.125
DYNAMODB_WRITE_PER_MILLION = 0.625
DYNAMODB_STORAGE_PER_GB = 0.25

# Lambda pricing assumptions
LAMBDA_REQUEST_PER_MILLION = 0.20
LAMBDA_DURATION_PER_GB_SECOND = 0.0000166667
def get_floci_price(
    service_code: str,
    attributes: dict,
    unit: str,
    quantity: float = 1,
) -> float | None:
    """Retrieve a matching On-Demand USD price from Floci.

    Return None when a matching price is unavailable.
    """

    try:
        pricing = client("pricing")
        paginator = pricing.get_paginator("get_products")

        filters = [
            {
                "Type": "TERM_MATCH",
                "Field": field,
                "Value": str(value),
            }
            for field, value in attributes.items()
        ]

        for page in paginator.paginate(
            ServiceCode=service_code,
            Filters=filters,
        ):
            for item in page.get("PriceList", []):
                product = json.loads(item)

                product_attributes = product.get(
                    "product", {}
                ).get("attributes", {})

                if not all(
                    product_attributes.get(key) == str(value)
                    for key, value in attributes.items()
                ):
                    continue

                terms = product.get("terms", {}).get(
                    "OnDemand", {}
                )

                for term in terms.values():
                    dimensions = term.get(
                        "priceDimensions", {}
                    )

                    for dimension in dimensions.values():
                        if dimension.get("unit") != unit:
                            continue

                        start = float(
                            dimension.get("beginRange", "0")
                        )
                        end = float(
                            dimension.get("endRange", "Inf")
                        )

                        # Only use a rate covering the full usage.
                        if start != 0 or quantity > end:
                            continue

                        usd = dimension.get(
                            "pricePerUnit", {}
                        ).get("USD")

                        if usd is not None:
                            price = float(usd)

                            if math.isfinite(price) and price >= 0:
                                return price

        return None

    except (
        BotoCoreError,
        ClientError,
        ValueError,
        TypeError,
        KeyError,
    ) as error:
        logger.warning(
            "Floci pricing unavailable for %s: %s",
            service_code,
            error,
        )
        return None

def resolve_price(
    service_code: str,
    attributes: dict,
    unit: str,
    fallback_price: float,
    quantity: float = 1,
) -> dict:
    """Return a price together with its pricing source."""

    price = get_floci_price(
        service_code=service_code,
        attributes=attributes,
        unit=unit,
        quantity=quantity,
    )

    if price is not None:
        return {
            "price": price,
            "source": FLOCI_SOURCE,
            "unit": unit,
        }

    return {
        "price": fallback_price,
        "source": FALLBACK_SOURCE,
        "unit": unit,
    }