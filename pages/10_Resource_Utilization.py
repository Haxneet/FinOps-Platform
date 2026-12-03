import streamlit as st
import pandas as pd

from logic.resource_utilization import (
    analyze_resources,
    summarize_resources,
)


st.title("Resource Utilization & Rightsizing")

st.write(
    "Analyze EC2 resource utilization, identify inefficient "
    "configurations, and estimate potential cost savings."
)

st.info(
    "This module uses simulated monthly resource utilization data. "
    "Recommendations require workload validation before implementation."
)


# Load and analyze resource data
try:
    results = analyze_resources()
    summary = summarize_resources(results)

except (OSError, ValueError, KeyError) as error:
    st.error(f"Unable to analyze resources: {error}")
    st.stop()


# 1. Resource overview
st.header("1. Resource Overview")

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Total Resources",
    summary["total_resources"]
)

col2.metric(
    "Underutilized",
    summary["underutilized"]
)

col3.metric(
    "Overloaded",
    summary["overloaded"]
)

col4.metric(
    "Rightsizing Candidates",
    summary["rightsizing_candidates"]
)


# 2. Resource utilization analysis
st.header("2. Resource Utilization Analysis")

statuses = ["All"] + sorted(
    results["status"].unique().tolist()
)

selected_status = st.selectbox(
    "Filter by utilization status",
    statuses
)

filtered = results.copy()

if selected_status != "All":
    filtered = filtered[
        filtered["status"] == selected_status
    ]

utilization_columns = {
    "resource_name": "Resource",
    "instance_type": "Instance Type",
    "avg_cpu": "Average CPU (%)",
    "peak_cpu": "Peak CPU (%)",
    "avg_memory": "Average Memory (%)",
    "peak_memory": "Peak Memory (%)",
    "peak_network": "Peak Network (%)",
    "peak_disk": "Peak Disk (%)",
    "status": "Status",
}

st.dataframe(
    filtered[list(utilization_columns)]
    .rename(columns=utilization_columns),
    use_container_width=True,
    hide_index=True
)


# 3. Utilization charts
st.header("3. Utilization Charts")

col1, col2 = st.columns(2)

with col1:
    st.subheader("CPU Utilization")

    cpu_data = filtered.set_index("resource_name")[
        ["avg_cpu", "peak_cpu"]
    ].rename(columns={
        "avg_cpu": "Average CPU",
        "peak_cpu": "Peak CPU",
    })

    st.bar_chart(cpu_data, stack=False)

with col2:
    st.subheader("Memory Utilization")

    memory_data = filtered.set_index("resource_name")[
        ["avg_memory", "peak_memory"]
    ].rename(columns={
        "avg_memory": "Average Memory",
        "peak_memory": "Peak Memory",
    })

    st.bar_chart(memory_data, stack=False)

st.caption("All utilization measurements are percentages.")


# 4. Rightsizing recommendations
st.header("4. Rightsizing Recommendations")

recommendation_columns = {
    "resource_name": "Resource",
    "instance_type": "Current Instance",
    "recommended_type": "Proposed Instance",
    "projected_cpu": "Projected Peak CPU (%)",
    "projected_memory": "Projected Peak Memory (%)",
    "recommendation": "Recommendation",
    "monthly_savings": "Monthly Savings ($)",
}

recommendations = filtered.sort_values(
    "monthly_savings",
    ascending=False
)

st.dataframe(
    recommendations[list(recommendation_columns)]
    .rename(columns=recommendation_columns),
    use_container_width=True,
    hide_index=True,
    column_config={
        "Monthly Savings ($)": st.column_config.NumberColumn(
            format="$%.2f"
        )
    }
)

st.caption(
    "Downsizing candidates must satisfy projected CPU and "
    "memory capacity checks. Network, disk and CPU credit "
    "requirements must also be validated."
)


# 5. Monthly cost comparison
st.header("5. Monthly Cost Comparison")

cost_columns = {
    "resource_name": "Resource",
    "region": "Region",
    "monthly_hours": "Monthly Hours",
    "current_monthly_cost": "Current Cost ($)",
    "recommended_monthly_cost": "Proposed Cost ($)",
    "monthly_savings": "Savings ($)",
    "current_price_source": "Current Price Source",
    "recommended_price_source": "Proposed Price Source",
}

st.dataframe(
    filtered[list(cost_columns)]
    .rename(columns=cost_columns),
    use_container_width=True,
    hide_index=True
)

cost_chart = filtered.set_index("resource_name")[
    ["current_monthly_cost", "recommended_monthly_cost"]
].rename(columns={
    "current_monthly_cost": "Current Monthly Cost",
    "recommended_monthly_cost": "Proposed Monthly Cost",
})

st.bar_chart(cost_chart, stack=False)


# 6. Overall savings
st.header("6. Overall Potential Cost Savings")

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Current Monthly Cost",
    f"${summary['current_monthly_cost']:,.2f}"
)

col2.metric(
    "Proposed Monthly Cost",
    f"${summary['recommended_monthly_cost']:,.2f}"
)

col3.metric(
    "Monthly Savings",
    f"${summary['total_monthly_savings']:,.2f}"
)

col4.metric(
    "Cost Reduction",
    f"{summary['savings_percentage']:.2f}%"
)

st.success(
    f"Estimated annual savings: "
    f"${summary['total_monthly_savings'] * 12:,.2f}"
)

st.caption(
    "Overall savings include all resources regardless of the "
    "selected utilization filter."
)


# Pricing and analysis assumptions
with st.expander("Pricing and Analysis Assumptions"):

    st.markdown("""
    - Utilization data is simulated.
    - Prices are in USD.
    - EC2 Linux, shared tenancy, On-Demand pricing.
    - Monthly usage is defined in the resource dataset.
    - Floci pricing is retrieved from the Module 1 catalog.
    - Reference pricing is used when Floci pricing is unavailable.
    - Average utilization below 30% identifies potential candidates.
    - Peak CPU or memory of 90% or higher indicates overload.
    - Projected peak CPU and memory must not exceed 80%.
    - Downsizing requires peak network and disk utilization below 40%.
    - Storage, networking, taxes and additional charges are excluded.
    - Recommendations are hypothetical and do not modify resources.
    """)
