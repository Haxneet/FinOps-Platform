"""Automated tests for Module 7 - Intelligent Cost Optimizer."""

import pytest
import pandas as pd

from logic import cost_optimizer as co
from logic import resource_utilization as ru


@pytest.fixture(autouse=True)
def mock_pricing_catalog(monkeypatch):
    monkeypatch.setattr(
        ru, "load_pricing_data", lambda: []
    )


@pytest.fixture
def resources():
    return co.load_optimization_resources()


def test_load_resources(resources):
    assert len(resources) == 10
    assert resources["resource_id"].is_unique


def test_rightsizing_integration():
    recommendations = co.get_rightsizing_recommendations()

    assert len(recommendations) == 4

    savings = sum(
        item["monthly_savings"]
        for item in recommendations
    )

    assert savings == pytest.approx(123.23)


@pytest.mark.parametrize("index, expected", [
    (0, 70.08),
    (1, 30.37),
    (2, 212.74),
    (3, 106.37),
    (4, 105.00),
    (5, 52.50),
    (6, 450.00),
    (7, 240.00),
])
def test_optimization_strategies(resources, index, expected):
    result = co.optimize_resource(resources.iloc[index])

    assert result["monthly_savings"] == pytest.approx(
        expected
    )

    assert result["optimized_cost"] >= 0


@pytest.mark.parametrize("index", [8, 9])
def test_ineligible_resources(resources, index):
    assert co.optimize_resource(
        resources.iloc[index]
    ) is None


def test_invalid_scheduling(resources):
    resource = resources.iloc[2].copy()
    resource["optimized_usage"] = 800

    with pytest.raises(ValueError):
        co.optimize_resource(resource)


def test_invalid_discount(resources):
    resource = resources.iloc[6].copy()
    resource["discount_percent"] = 110

    with pytest.raises(ValueError):
        co.optimize_resource(resource)


def test_dynamic_discount(resources):
    resource = resources.iloc[6].copy()
    resource["discount_percent"] = 10

    result = co.optimize_resource(resource)

    assert result["monthly_savings"] == pytest.approx(180)
    assert result["optimized_cost"] == pytest.approx(1620)


def test_ranked_recommendations():
    results = co.generate_recommendations()

    assert len(results) == 12
    assert results["monthly_savings"].is_monotonic_decreasing
    assert results["resource_id"].is_unique
    assert results["strategy"].nunique() == 5


def test_prevent_duplicate_recommendations(resources):
    duplicated = pd.concat([
        resources,
        resources.iloc[[0]]
    ], ignore_index=True)

    results = co.generate_recommendations(duplicated)

    assert results["resource_id"].is_unique
    assert len(results) == 12


def test_optimization_summary():
    results = co.generate_recommendations()
    summary = co.summarize_optimization(results)

    assert summary["total_resources"] == 20
    assert summary["total_recommendations"] == 12

    assert summary["original_monthly_cost"] == pytest.approx(
        4983.71
    )

    assert summary["optimized_monthly_cost"] == pytest.approx(
        3593.42
    )

    assert summary["monthly_savings"] == pytest.approx(
        1390.29
    )

    assert summary["annual_savings"] == pytest.approx(
        16683.48
    )

    assert summary["reduction_percentage"] == pytest.approx(
        27.90
    )


@pytest.mark.parametrize(
    "budget, target, within_budget, target_met",
    [
        (5000, 15, True, True),
        (2000, 15, False, True),
        (5000, 50, True, False),
    ]
)
def test_budget_and_targets(
    budget, target, within_budget, target_met
):
    results = co.generate_recommendations()

    summary = co.summarize_optimization(
        results,
        budget=budget,
        target=target
    )

    assert summary["within_budget"] == within_budget
    assert summary["target_met"] == target_met
