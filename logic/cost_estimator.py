"""Infrastructure cost calculation engine for Module 4."""
from logic.infrastructure import validate_scenario
from common.pricing import EC2_HOURLY, S3_CLASSES, RDS_HOURLY

from logic.pricing_service import (
    resolve_price,
    EBS_STORAGE_PER_GB,
    FALLBACK_SOURCE,
    FALLBACK_REGION,
    DYNAMODB_READ_PER_MILLION,
    DYNAMODB_WRITE_PER_MILLION,
    DYNAMODB_STORAGE_PER_GB,
    LAMBDA_REQUEST_PER_MILLION,
    LAMBDA_DURATION_PER_GB_SECOND,
    RDS_STORAGE_PER_GB,
)


def calculate_ec2_cost(config: dict, region: str) -> dict:
    """Calculate monthly EC2 compute and storage costs."""

    instance_type = config["instance_type"]
    instance_count = config["instance_count"]
    operating_system = config["operating_system"]
    monthly_hours = config["monthly_hours"]
    storage_gb = config["storage_gb"]

    # Retrieve compute pricing
    compute_pricing = resolve_price(
        service_code="AmazonEC2",
        attributes={
            "instanceType": instance_type,
            "operatingSystem": operating_system,
            "regionCode": region,
            "tenancy": "Shared",
        },
        unit="Hrs",
        fallback_price=EC2_HOURLY[instance_type],
        quantity=instance_count * monthly_hours,
    )

    hourly_rate = compute_pricing["price"]

    # Calculate compute and storage costs
    hourly_compute_cost = instance_count * hourly_rate

    monthly_compute_cost = (
        hourly_compute_cost * monthly_hours
    )

    monthly_storage_cost = (
        instance_count * storage_gb * EBS_STORAGE_PER_GB
    )

    monthly_total = (
        monthly_compute_cost + monthly_storage_cost
    )

    # Record pricing limitations
    warnings = []

    if compute_pricing["source"] == FALLBACK_SOURCE:
        if operating_system != "Linux":
            warnings.append(
                "Linux baseline pricing used. "
                "Windows licensing costs are not included."
            )

        if region != FALLBACK_REGION:
            warnings.append(
                "Compute fallback uses us-east-1 pricing."
            )

    if region != FALLBACK_REGION and storage_gb > 0:
        warnings.append(
            "EBS storage uses us-east-1 baseline pricing."
        )

    return {
        "service": "EC2",
        "instance_type": instance_type,
        "instance_count": instance_count,
        "region": region,
        "hourly_compute_cost": hourly_compute_cost,
        "monthly_compute_cost": monthly_compute_cost,
        "monthly_storage_cost": monthly_storage_cost,
        "monthly_total": monthly_total,
        "compute_pricing_source": compute_pricing["source"],
        "storage_pricing_source": FALLBACK_SOURCE,
        "warnings": warnings,
    }

def calculate_s3_cost(config: dict, region: str) -> dict:
    """Calculate monthly S3 storage costs."""

    storage_class = config["storage_class"]
    storage_gb = config["storage_gb"]

    # Retrieve storage pricing
    storage_pricing = resolve_price(
        service_code="AmazonS3",
        attributes={
            "volumeType": storage_class,
            "regionCode": region,
        },
        unit="GB-Mo",
        fallback_price=S3_CLASSES[storage_class]["storage"],
        quantity=storage_gb,
    )

    storage_rate = storage_pricing["price"]

    # Calculate monthly storage cost
    monthly_storage_cost = storage_gb * storage_rate

    warnings = []

    if (
        storage_pricing["source"] == FALLBACK_SOURCE
        and region != FALLBACK_REGION
    ):
        warnings.append(
            "S3 fallback uses us-east-1 baseline pricing."
        )

    if storage_gb > 51200:
        warnings.append(
            "Tiered storage pricing is not included."
        )

    warnings.append(
        "Storage-only estimate. Request, retrieval, "
        "data transfer and minimum storage duration "
        "charges are not included."
    )

    return {
        "service": "S3",
        "region": region,
        "storage_class": storage_class,
        "storage_gb": storage_gb,
        "storage_rate": storage_rate,
        "monthly_storage_cost": monthly_storage_cost,
        "monthly_total": monthly_storage_cost,
        "storage_pricing_source": storage_pricing["source"],
        "warnings": warnings,
    }

def calculate_dynamodb_cost(config: dict, region: str) -> dict:
    """Calculate monthly DynamoDB On-Demand costs."""

    read_requests = config["read_requests"]
    write_requests = config["write_requests"]
    storage_gb = config["storage_gb"]

    # Calculate request costs
    monthly_read_cost = (
        read_requests / 1_000_000
    ) * DYNAMODB_READ_PER_MILLION

    monthly_write_cost = (
        write_requests / 1_000_000
    ) * DYNAMODB_WRITE_PER_MILLION

    # Calculate storage cost
    monthly_storage_cost = (
        storage_gb * DYNAMODB_STORAGE_PER_GB
    )

    monthly_total = (
        monthly_read_cost
        + monthly_write_cost
        + monthly_storage_cost
    )

    warnings = [
        "DynamoDB pricing is unavailable in Floci. "
        "Documented On-Demand pricing assumptions are used.",
        "Each configured request is assumed to represent "
        "one billable request unit.",
        "Free tier, backups, replication and data "
        "transfer charges are not included.",
    ]

    if region != FALLBACK_REGION:
        warnings.append(
            "DynamoDB fallback uses us-east-1 baseline pricing."
        )

    return {
        "service": "DynamoDB",
        "region": region,
        "pricing_model": "On-Demand",
        "read_requests": read_requests,
        "write_requests": write_requests,
        "storage_gb": storage_gb,
        "monthly_read_cost": monthly_read_cost,
        "monthly_write_cost": monthly_write_cost,
        "monthly_storage_cost": monthly_storage_cost,
        "monthly_total": monthly_total,
        "read_pricing_source": FALLBACK_SOURCE,
        "write_pricing_source": FALLBACK_SOURCE,
        "storage_pricing_source": FALLBACK_SOURCE,
        "warnings": warnings,
    }
def calculate_lambda_cost(config: dict, region: str) -> dict:
    """Calculate monthly Lambda request and execution costs."""

    invocations = config["invocations"]
    memory_mb = config["memory_mb"]
    duration_ms = config["duration_ms"]

    # Convert memory and duration
    memory_gb = memory_mb / 1024
    duration_seconds = duration_ms / 1000

    # Retrieve request pricing
    request_pricing = resolve_price(
        service_code="AWSLambda",
        attributes={
            "group": "AWS-Lambda-Requests",
            "regionCode": region,
        },
        unit="Requests",
        fallback_price=LAMBDA_REQUEST_PER_MILLION / 1_000_000,
        quantity=invocations,
    )

    # Calculate request cost
    monthly_request_cost = (
        invocations * request_pricing["price"]
    )

    # Calculate execution usage and cost
    total_gb_seconds = (
        invocations * memory_gb * duration_seconds
    )

    monthly_execution_cost = (
        total_gb_seconds * LAMBDA_DURATION_PER_GB_SECOND
    )

    monthly_total = (
        monthly_request_cost + monthly_execution_cost
    )

    warnings = [
        "Execution cost uses documented x86 pricing assumptions.",
        "Free tier, provisioned concurrency, additional "
        "ephemeral storage and data transfer are not included.",
    ]

    if region != FALLBACK_REGION:
        warnings.append(
            "Lambda execution fallback uses us-east-1 "
            "baseline pricing."
        )

        if request_pricing["source"] == FALLBACK_SOURCE:
            warnings.append(
                "Lambda request fallback uses us-east-1 "
                "baseline pricing."
            )

    return {
        "service": "Lambda",
        "region": region,
        "invocations": invocations,
        "memory_mb": memory_mb,
        "duration_ms": duration_ms,
        "total_gb_seconds": total_gb_seconds,
        "monthly_request_cost": monthly_request_cost,
        "monthly_execution_cost": monthly_execution_cost,
        "monthly_total": monthly_total,
        "request_pricing_source": request_pricing["source"],
        "execution_pricing_source": FALLBACK_SOURCE,
        "warnings": warnings,
    }

def calculate_rds_cost(config: dict, region: str) -> dict:
    """Calculate monthly RDS instance and storage costs."""

    instance_type = config["instance_type"]
    database_engine = config["database_engine"]
    instance_count = config["instance_count"]
    monthly_hours = config["monthly_hours"]
    storage_gb = config["storage_gb"]

    # Retrieve documented fallback rates
    hourly_rate = RDS_HOURLY[instance_type]

    # Calculate instance costs
    hourly_compute_cost = instance_count * hourly_rate

    monthly_compute_cost = (
        hourly_compute_cost * monthly_hours
    )

    # Calculate storage cost
    monthly_storage_cost = (
        instance_count * storage_gb * RDS_STORAGE_PER_GB
    )

    monthly_total = (
        monthly_compute_cost + monthly_storage_cost
    )

    warnings = [
        "RDS pricing is unavailable in Floci. "
        "Documented pricing assumptions are used.",
        "Single-AZ On-Demand deployment is assumed.",
        "MySQL and PostgreSQL use the same baseline "
        "instance pricing assumption.",
        "Backup, additional IOPS, data transfer and "
        "Multi-AZ charges are not included.",
    ]

    if region != FALLBACK_REGION:
        warnings.append(
            "RDS fallback uses us-east-1 baseline pricing."
        )

    return {
        "service": "RDS",
        "region": region,
        "instance_type": instance_type,
        "database_engine": database_engine,
        "instance_count": instance_count,
        "hourly_compute_cost": hourly_compute_cost,
        "monthly_compute_cost": monthly_compute_cost,
        "monthly_storage_cost": monthly_storage_cost,
        "monthly_total": monthly_total,
        "compute_pricing_source": FALLBACK_SOURCE,
        "storage_pricing_source": FALLBACK_SOURCE,
        "warnings": warnings,
    }

def estimate_infrastructure_cost(scenario: dict) -> dict:
    """Calculate the total cost of an infrastructure scenario."""

    region = scenario["region"]
    resources = scenario["resources"]

    calculators = {
        "EC2": calculate_ec2_cost,
        "S3": calculate_s3_cost,
        "DynamoDB": calculate_dynamodb_cost,
        "Lambda": calculate_lambda_cost,
        "RDS": calculate_rds_cost,
    }

    breakdown = []
    warnings = []

    for service, config in resources.items():

        if service not in calculators:
            raise ValueError(f"Unsupported service: {service}")

        result = calculators[service](config, region)

        breakdown.append(result)

        for warning in result.get("warnings", []):
            warnings.append(f"{service}: {warning}")

    monthly_total = sum(
        item["monthly_total"] for item in breakdown
    )

    hourly_compute_total = sum(
        item.get("hourly_compute_cost", 0)
        for item in breakdown
    )

    return {
        "scenario_id": scenario["id"],
        "scenario_name": scenario["name"],
        "region": region,
        "currency": "USD",
        "service_count": len(breakdown),
        "hourly_compute_cost": hourly_compute_total,
        "average_hourly_cost": monthly_total / 730,
        "average_daily_cost": monthly_total * 12 / 365,
        "monthly_total": monthly_total,
        "annual_total": monthly_total * 12,
        "breakdown": breakdown,
        "warnings": warnings,
    }