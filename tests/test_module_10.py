"""Automated tests for Module 10 - Resource Utilization."""

import pytest

from logic import resource_utilization as ru


@pytest.fixture
def resources():
    return ru.load_resources()


@pytest.fixture(autouse=True)
def mock_pricing_catalog(monkeypatch):
    monkeypatch.setattr(
        ru, "load_pricing_data", lambda: []
    )


def test_load_resources(resources):
    assert len(resources) == 10
    assert resources["resource_id"].is_unique


def test_floci_pricing(monkeypatch):
    records = [{
        "service": "AmazonEC2",
        "instance_type": "m5.large",
        "region": "us-east-1",
        "operating_system": "Linux",
        "tenancy": "Shared",
        "unit": "Hrs",
        "pricing_model": "On-Demand",
        "price_usd": 0.096,
    }]

    monkeypatch.setattr(
        ru, "load_pricing_data", lambda: records
    )

    assert ru.get_hourly_price("m5.large") == (
        0.096, "Floci Pricing API"
    )


def test_reference_pricing():
    assert ru.get_hourly_price("m5.xlarge") == (
        0.192, "Reference pricing"
    )


def test_unavailable_pricing():
    with pytest.raises(ValueError):
        ru.get_hourly_price("unknown.instance")


def test_monthly_cost():
    cost, source = ru.calculate_monthly_cost("m5.large")
    assert cost == pytest.approx(70.08)


@pytest.mark.parametrize("hours", [-1, 745])
def test_invalid_hours(hours):
    with pytest.raises(ValueError):
        ru.calculate_monthly_cost("m5.large", hours)


@pytest.mark.parametrize("index, expected", [
    (0, "Underutilized"),
    (2, "Adequately utilized"),
    (3, "Overloaded"),
    (7, "Overloaded"),
    (8, "Overloaded"),
])
def test_utilization_classification(resources, index, expected):
    assert ru.classify_utilization(
        resources.iloc[index]
    ) == expected


def test_capacity_constrained(resources):
    resource = resources.iloc[0].copy()
    resource["peak_network"] = 85

    assert ru.classify_utilization(resource) == (
        "Capacity constrained"
    )


def test_projected_utilization(resources):
    cpu, memory = ru.calculate_projected_utilization(
        resources.iloc[0], "m5.large"
    )

    assert cpu == 60
    assert memory == 70


def test_downsize_recommendation(resources):
    instance, reason = ru.recommend_instance(
        resources.iloc[0]
    )

    assert instance == "m5.large"


def test_unsafe_downsize(resources):
    resource = resources.iloc[0].copy()
    resource["peak_memory"] = 60

    instance, reason = ru.recommend_instance(resource)

    assert instance == "m5.xlarge"


def test_overloaded_resource(resources):
    instance, reason = ru.recommend_instance(
        resources.iloc[3]
    )

    assert instance == "m5.large"
    assert "Review" in reason


def test_resource_savings(resources):
    result = ru.analyze_resource(resources.iloc[0])

    assert result["current_monthly_cost"] == 140.16
    assert result["recommended_monthly_cost"] == 70.08
    assert result["monthly_savings"] == 70.08
    assert result["savings_percentage"] == 50


def test_analysis_summary(resources):
    results = ru.analyze_resources(resources)
    summary = ru.summarize_resources(results)

    assert summary["total_resources"] == 10
    assert summary["underutilized"] == 5
    assert summary["overloaded"] == 3
    assert summary["rightsizing_candidates"] == 4
    assert summary["total_monthly_savings"] == pytest.approx(
        123.23
    )
    assert summary["savings_percentage"] == pytest.approx(
        16.06
    )
