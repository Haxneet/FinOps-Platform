
import pytest

from logic import cost_estimator as ce
from logic.pricing_service import (
    FLOCI_SOURCE,
    FALLBACK_SOURCE,
)


@pytest.fixture(autouse=True)
def mock_pricing(monkeypatch):
    """Use predictable pricing without requiring Floci."""

    def fake_resolve(
        service_code, attributes, unit,
        fallback_price, quantity=1
    ):
        price = fallback_price
        source = FALLBACK_SOURCE

        if attributes.get("regionCode") == "us-east-1":
            if (
                service_code == "AmazonEC2"
                and attributes.get("instanceType") == "m5.large"
                and attributes.get("operatingSystem") == "Linux"
            ):
                price = 0.096
                source = FLOCI_SOURCE

            elif (
                service_code == "AmazonS3"
                and attributes.get("volumeType") == "Standard"
                and quantity <= 51200
            ):
                price = 0.023
                source = FLOCI_SOURCE

            elif service_code == "AWSLambda":
                price = 0.0000002
                source = FLOCI_SOURCE

        return {
            "price": price,
            "source": source,
            "unit": unit,
        }

    monkeypatch.setattr(
        ce, "resolve_price", fake_resolve
    )


@pytest.fixture
def production_scenario():
    return {
        "id": "test-production",
        "name": "Production Environment",
        "region": "us-east-1",
        "resources": {
            "EC2": {
                "instance_type": "t3.medium",
                "instance_count": 4,
                "operating_system": "Linux",
                "monthly_hours": 730,
                "storage_gb": 100,
            },
            "S3": {
                "storage_class": "Standard",
                "storage_gb": 1000,
            },
            "DynamoDB": {
                "read_requests": 2000000,
                "write_requests": 1000000,
                "storage_gb": 25,
            },
            "Lambda": {
                "invocations": 2000000,
                "memory_mb": 256,
                "duration_ms": 200,
            },
            "RDS": {
                "instance_type": "db.t3.medium",
                "database_engine": "MySQL",
                "instance_count": 1,
                "monthly_hours": 730,
                "storage_gb": 100,
            },
        },
    }


def test_ec2_cost(production_scenario):
    result = ce.calculate_ec2_cost(
        production_scenario["resources"]["EC2"],
        "us-east-1",
    )
    assert result["monthly_total"] == pytest.approx(153.472)


def test_ec2_api_pricing(production_scenario):
    config = production_scenario["resources"]["EC2"]
    config["instance_type"] = "m5.large"

    result = ce.calculate_ec2_cost(config, "us-east-1")

    assert result["compute_pricing_source"] == FLOCI_SOURCE


def test_ec2_windows_warning(production_scenario):
    config = production_scenario["resources"]["EC2"]
    config["operating_system"] = "Windows"

    result = ce.calculate_ec2_cost(config, "us-east-1")

    assert any(
        "Windows" in warning
        for warning in result["warnings"]
    )


def test_s3_cost(production_scenario):
    result = ce.calculate_s3_cost(
        production_scenario["resources"]["S3"],
        "us-east-1",
    )
    assert result["monthly_total"] == pytest.approx(23)
    assert result["storage_pricing_source"] == FLOCI_SOURCE


def test_s3_fallback():
    result = ce.calculate_s3_cost({
        "storage_class": "Glacier Flexible Retrieval",
        "storage_gb": 1000,
    }, "us-east-1")

    assert result["monthly_total"] == pytest.approx(3.6)
    assert result["storage_pricing_source"] == FALLBACK_SOURCE


def test_dynamodb_cost(production_scenario):
    result = ce.calculate_dynamodb_cost(
        production_scenario["resources"]["DynamoDB"],
        "us-east-1",
    )
    assert result["monthly_total"] == pytest.approx(7.125)


def test_dynamodb_zero_usage():
    result = ce.calculate_dynamodb_cost({
        "read_requests": 0,
        "write_requests": 0,
        "storage_gb": 0,
    }, "us-east-1")

    assert result["monthly_total"] == 0


def test_lambda_cost(production_scenario):
    result = ce.calculate_lambda_cost(
        production_scenario["resources"]["Lambda"],
        "us-east-1",
    )

    assert result["total_gb_seconds"] == 100000
    assert result["monthly_total"] == pytest.approx(2.06667)


def test_lambda_zero_usage():
    result = ce.calculate_lambda_cost({
        "invocations": 0,
        "memory_mb": 128,
        "duration_ms": 200,
    }, "us-east-1")

    assert result["monthly_total"] == 0


def test_rds_cost(production_scenario):
    result = ce.calculate_rds_cost(
        production_scenario["resources"]["RDS"],
        "us-east-1",
    )
    assert result["monthly_total"] == pytest.approx(61.14)


def test_regional_warning(production_scenario):
    result = ce.calculate_rds_cost(
        production_scenario["resources"]["RDS"],
        "ca-central-1",
    )

    assert any(
        "us-east-1" in warning
        for warning in result["warnings"]
    )


def test_combined_cost(production_scenario):
    result = ce.estimate_infrastructure_cost(
        production_scenario
    )

    assert result["service_count"] == 5
    assert result["monthly_total"] == pytest.approx(246.80367)


def test_time_periods(production_scenario):
    result = ce.estimate_infrastructure_cost(
        production_scenario
    )

    monthly = result["monthly_total"]

    assert result["average_hourly_cost"] == pytest.approx(
        monthly / 730
    )
    assert result["average_daily_cost"] == pytest.approx(
        monthly * 12 / 365
    )
    assert result["annual_total"] == pytest.approx(
        monthly * 12
    )


def test_unsupported_service(production_scenario):
    production_scenario["resources"]["Unknown"] = {}

    with pytest.raises(ValueError):
        ce.estimate_infrastructure_cost(production_scenario)
