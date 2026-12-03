import pandas as pd

from common.data import load_sample
from logic.resource_utilization import analyze_resources


# Final project scenario
MONTHLY_BUDGET = 5000
TARGET_REDUCTION = 15

# S3 Standard-IA reference price in USD per GB-month
S3_IA_PRICE = 0.0125


def load_optimization_resources():
    return load_sample("optimization_resources")


def get_rightsizing_recommendations():

    resources = analyze_resources()
    recommendations = []

    for _, resource in resources.iterrows():

        if resource["monthly_savings"] <= 0:
            continue

        recommendations.append({
            "resource_id": resource["resource_id"],
            "resource_name": resource["resource_name"],
            "service": "EC2",
            "strategy": "Rightsizing",
            "current_cost": resource["current_monthly_cost"],
            "optimized_cost": resource["recommended_monthly_cost"],
            "monthly_savings": resource["monthly_savings"],
            "recommendation": (
                f"Resize {resource['instance_type']} "
                f"to {resource['recommended_type']}."
            ),
            "validation": resource["recommendation"],
            "pricing_source": (
                f"{resource['current_price_source']} / "
                f"{resource['recommended_price_source']}"
            ),
        })

    return recommendations

def optimize_resource(resource):

    if not resource["eligible"]:
        return None

    strategy = resource["strategy"]
    current_cost = float(resource["monthly_cost"])

    if strategy == "Idle Resource Removal":

        optimized_cost = 0

        recommendation = (
            "Remove the confirmed unused resource."
        )

        validation = (
            "Verify dependencies, backups and retention requirements."
        )

        source = "Simulated monthly cost"

    elif strategy == "Resource Scheduling":

        current_hours = resource["current_usage"]
        optimized_hours = resource["optimized_usage"]

        if not 0 <= optimized_hours <= current_hours or current_hours <= 0:
            raise ValueError("Invalid resource scheduling hours.")

        optimized_cost = (
            current_cost * optimized_hours / current_hours
        )

        recommendation = (
            f"Reduce monthly running hours from "
            f"{current_hours} to {optimized_hours}."
        )

        validation = (
            "Confirm operating hours and workload availability."
        )

        source = "Simulated monthly cost"

    elif strategy == "Storage Optimization":

        optimized_cost = (
            resource["optimized_usage"] * S3_IA_PRICE
        )

        recommendation = (
            "Move infrequently accessed data to S3 Standard-IA."
        )

        validation = (
            "Review retrieval charges, minimum storage duration "
            "and data access requirements."
        )

        source = "Simulated cost / Reference S3 pricing"

    elif strategy == "Commitment-Based Pricing":

        discount = resource["discount_percent"]

        if not 0 <= discount <= 100:
            raise ValueError("Invalid commitment discount.")

        optimized_cost = current_cost * (1 - discount / 100)

        recommendation = (
            f"Evaluate commitment-based pricing "
            f"with an estimated {discount}% discount."
        )

        validation = (
            "Confirm predictable usage and commitment suitability."
        )

        source = "Simulated commitment discount"

    else:
        raise ValueError(f"Unsupported strategy: {strategy}")

    optimized_cost = round(optimized_cost, 2)
    savings = round(current_cost - optimized_cost, 2)

    if savings <= 0:
        return None

    return {
        "resource_id": resource["resource_id"],
        "resource_name": resource["resource_name"],
        "service": resource["service"],
        "strategy": strategy,
        "current_cost": current_cost,
        "optimized_cost": optimized_cost,
        "monthly_savings": savings,
        "recommendation": recommendation,
        "validation": validation,
        "pricing_source": source,
    }


def generate_recommendations(resources=None):

    if resources is None:
        resources = load_optimization_resources()

    recommendations = get_rightsizing_recommendations()

    for _, resource in resources.iterrows():

        result = optimize_resource(resource)

        if result is not None:
            recommendations.append(result)

    results = pd.DataFrame(recommendations)

    if results.empty:
        return results

    # Rank recommendations by potential monthly savings
    results = results.sort_values(
        "monthly_savings",
        ascending=False
    )

    # Prevent multiple recommendations for the same resource
    results = results.drop_duplicates(
        subset="resource_id",
        keep="first"
    ).reset_index(drop=True)

    results["annual_savings"] = (
        results["monthly_savings"] * 12
    ).round(2)

    results["savings_percentage"] = (
        results["monthly_savings"]
        / results["current_cost"] * 100
    ).round(2)

    results.insert(0, "rank", range(1, len(results) + 1))

    return results


def summarize_optimization(
    recommendations,
    resources=None,
    budget=MONTHLY_BUDGET,
    target=TARGET_REDUCTION
):

    if resources is None:
        resources = load_optimization_resources()

    rightsizing_resources = analyze_resources()

    # Combine original infrastructure costs
    original_resources = pd.concat([
        rightsizing_resources[
            ["resource_id", "current_monthly_cost"]
        ].rename(columns={
            "current_monthly_cost": "monthly_cost"
        }),
        resources[["resource_id", "monthly_cost"]]
    ], ignore_index=True)

    if not original_resources["resource_id"].is_unique:
        raise ValueError("Duplicate infrastructure resource IDs.")

    original_cost = round(
        original_resources["monthly_cost"].sum(), 2
    )

    total_savings = (
        round(recommendations["monthly_savings"].sum(), 2)
        if not recommendations.empty
        else 0
    )

    optimized_cost = round(
        original_cost - total_savings, 2
    )

    reduction = (
        round(total_savings / original_cost * 100, 2)
        if original_cost > 0
        else 0
    )

    return {
        "total_resources": len(original_resources),
        "total_recommendations": len(recommendations),
        "original_monthly_cost": original_cost,
        "optimized_monthly_cost": optimized_cost,
        "monthly_savings": total_savings,
        "annual_savings": round(total_savings * 12, 2),
        "reduction_percentage": reduction,
        "monthly_budget": budget,
        "target_reduction": target,
        "target_met": reduction >= target,
        "within_budget": optimized_cost <= budget,
        "budget_remaining": round(budget - optimized_cost, 2),
    }