import pandas as pd

from common.data import load_sample
from logic.pricing_explorer import load_pricing_data


# EC2 instance specifications
INSTANCE_SPECS = {
    "t3.micro": {"vcpu": 2, "memory": 1},
    "t3.small": {"vcpu": 2, "memory": 2},
    "t3.medium": {"vcpu": 2, "memory": 4},
    "t3.large": {"vcpu": 2, "memory": 8},
    "m5.large": {"vcpu": 2, "memory": 8},
    "m5.xlarge": {"vcpu": 4, "memory": 16},
}


# Reference hourly prices in USD for us-east-1
# Used when pricing is unavailable in Floci
REFERENCE_PRICES = {
    "t3.micro": 0.0104,
    "t3.small": 0.0208,
    "t3.medium": 0.0416,
    "t3.large": 0.0832,
    "m5.large": 0.096,
    "m5.xlarge": 0.192,
}


# Smaller instance options within the same family
DOWNSIZE_OPTIONS = {
    "t3.small": "t3.micro",
    "t3.medium": "t3.small",
    "t3.large": "t3.medium",
    "m5.xlarge": "m5.large",
}


# Utilization thresholds
LOW_UTILIZATION = 30
HIGH_UTILIZATION = 90
TARGET_UTILIZATION = 80


def load_resources():
    return load_sample("resource_utilization")


def get_hourly_price(instance_type, region="us-east-1"):

    # Retrieve pricing records from Module 1
    records = load_pricing_data()

    for record in records:
        if (
            record.get("service") == "AmazonEC2"
            and record.get("instance_type") == instance_type
            and record.get("region") == region
            and record.get("operating_system") == "Linux"
            and record.get("tenancy") == "Shared"
            and record.get("unit") == "Hrs"
            and record.get("pricing_model") == "On-Demand"
        ):
            return record["price_usd"], "Floci Pricing API"

    # Use reference pricing if Floci has no matching record
    if region == "us-east-1" and instance_type in REFERENCE_PRICES:
        return REFERENCE_PRICES[instance_type], "Reference pricing"

    raise ValueError(
        f"Pricing unavailable for {instance_type} in {region}."
    )

def calculate_monthly_cost(instance_type, hours=730, region="us-east-1"):

    if not 0 <= hours <= 744:
        raise ValueError("Invalid monthly running hours.")

    hourly_price, source = get_hourly_price(instance_type, region)

    return round(hourly_price * hours, 2), source

def classify_utilization(resource):

    if (
        resource["peak_cpu"] >= HIGH_UTILIZATION
        or resource["peak_memory"] >= HIGH_UTILIZATION
    ):
        return "Overloaded"

    if (
        resource["peak_network"] >= TARGET_UTILIZATION
        or resource["peak_disk"] >= TARGET_UTILIZATION
    ):
        return "Capacity constrained"

    if (
        resource["avg_cpu"] < LOW_UTILIZATION
        and resource["avg_memory"] < LOW_UTILIZATION
        and resource["peak_cpu"] <= TARGET_UTILIZATION
        and resource["peak_memory"] <= TARGET_UTILIZATION
    ):
        return "Underutilized"

    return "Adequately utilized"

def calculate_projected_utilization(resource, recommended_type):

    current = INSTANCE_SPECS[resource["instance_type"]]
    recommended = INSTANCE_SPECS[recommended_type]

    projected_cpu = (
        resource["peak_cpu"]
        * current["vcpu"]
        / recommended["vcpu"]
    )

    projected_memory = (
        resource["peak_memory"]
        * current["memory"]
        / recommended["memory"]
    )

    return round(projected_cpu, 2), round(projected_memory, 2)



def recommend_instance(resource):

    current_type = resource["instance_type"]
    status = classify_utilization(resource)

    if status == "Overloaded":
        return current_type, "Review larger instance or workload scaling."

    if status == "Capacity constrained":
        return current_type, "Review network or disk bottlenecks."

    if status == "Adequately utilized":
        return current_type, "Keep current instance."

    candidate = DOWNSIZE_OPTIONS.get(current_type)

    if candidate is None:
        return current_type, "No smaller supported instance available."

    projected_cpu, projected_memory = (
        calculate_projected_utilization(resource, candidate)
    )

    if (
        projected_cpu <= TARGET_UTILIZATION
        and projected_memory <= TARGET_UTILIZATION
        and resource["peak_network"] < 40
        and resource["peak_disk"] < 40
    ):
        if current_type.startswith("t3."):
            return (
                candidate,
                "Potential downsize; validate CPU credits and I/O capacity."
            )

        return candidate, "Potential downsize; validate workload performance."

    return current_type, "Keep current instance due to capacity requirements."

def analyze_resource(resource):

    current_type = resource["instance_type"]
    region = resource["region"]
    hours = resource["monthly_hours"]

    status = classify_utilization(resource)

    recommended_type, recommendation = recommend_instance(resource)

    current_cost, current_source = calculate_monthly_cost(
        current_type, hours, region
    )

    recommended_cost, recommended_source = calculate_monthly_cost(
        recommended_type, hours, region
    )

    savings = round(current_cost - recommended_cost, 2)

    if savings < 0:
        recommended_type = current_type
        recommended_cost = current_cost
        recommended_source = current_source
        recommendation = "Keep current instance; no cost benefit."
        savings = 0

    savings_percentage = (
        round(savings / current_cost * 100, 2)
        if current_cost > 0
        else 0
    )

    projected_cpu, projected_memory = (
        calculate_projected_utilization(
            resource, recommended_type
        )
    )

    return {
        **dict(resource),
        "status": status,
        "recommended_type": recommended_type,
        "recommendation": recommendation,
        "projected_cpu": projected_cpu,
        "projected_memory": projected_memory,
        "current_monthly_cost": current_cost,
        "recommended_monthly_cost": recommended_cost,
        "monthly_savings": savings,
        "savings_percentage": savings_percentage,
        "current_price_source": current_source,
        "recommended_price_source": recommended_source,
    }

def analyze_resources(resources=None):

    if resources is None:
        resources = load_resources()

    results = []

    for _, resource in resources.iterrows():
        results.append(analyze_resource(resource))

    return pd.DataFrame(results)

def summarize_resources(results):

    current_cost = results["current_monthly_cost"].sum()
    recommended_cost = results["recommended_monthly_cost"].sum()
    total_savings = results["monthly_savings"].sum()

    return {
        "total_resources": len(results),

        "underutilized": int(
            (results["status"] == "Underutilized").sum()
        ),

        "overloaded": int(
            (results["status"] == "Overloaded").sum()
        ),

        "adequately_utilized": int(
            (results["status"] == "Adequately utilized").sum()
        ),

        "capacity_constrained": int(
            (results["status"] == "Capacity constrained").sum()
        ),

        "rightsizing_candidates": int(
            (results["monthly_savings"] > 0).sum()
        ),

        "current_monthly_cost": round(current_cost, 2),

        "recommended_monthly_cost": round(recommended_cost, 2),

        "total_monthly_savings": round(total_savings, 2),

        "savings_percentage": (
            round(total_savings / current_cost * 100, 2)
            if current_cost > 0
            else 0
        ),
    }