
import streamlit as st
import pandas as pd
import plotly.express as px

from common.banners import data_source_notice
from logic.infrastructure import load_scenarios
from logic.cost_estimator import estimate_infrastructure_cost

st.set_page_config(
    page_title="Cost Estimator",
    layout="wide",
)

st.title("Cloud Infrastructure Cost Estimator")
st.caption("Module 4 | Owner: Bhawan")

data_source_notice("simulated")

st.write(
    "Estimate infrastructure costs using saved configurations "
    "from the Infrastructure Builder."
)

# Load Module 3 scenarios
try:
    scenarios = load_scenarios()
except (OSError, ValueError) as error:
    st.error(f"Unable to load scenarios: {error}")
    st.stop()

if not scenarios:
    st.warning(
        "No saved scenarios found. Create a scenario "
        "in the Infrastructure Builder first."
    )
    st.stop()

# Scenario selection
st.subheader("1. Select Infrastructure Scenario")

scenario_map = {
    scenario["id"]: scenario
    for scenario in scenarios
}

selected_id = st.selectbox(
    "Saved infrastructure scenarios",
    options=list(scenario_map.keys()),
    format_func=lambda scenario_id: (
        f"{scenario_map[scenario_id]['name']} "
        f"({scenario_map[scenario_id]['region']})"
    ),
)

scenario = scenario_map[selected_id]

col1, col2, col3 = st.columns(3)

col1.metric("Region", scenario["region"])
col2.metric("AWS Services", len(scenario["resources"]))
col3.metric("Currency", "USD")

with st.expander("View Infrastructure Configuration"):
    st.json(scenario)

# Calculate infrastructure costs
if st.button("Estimate Cost", type="primary"):
    try:
        with st.spinner("Calculating infrastructure costs..."):
            result = estimate_infrastructure_cost(scenario)

        st.session_state["module4_estimate"] = result

    except (ValueError, KeyError, TypeError) as error:
        st.session_state.pop("module4_estimate", None)
        st.error(f"Unable to calculate costs: {error}")

result = st.session_state.get("module4_estimate")

# Prevent displaying an estimate for a different scenario
if result is None or result["scenario_id"] != selected_id:
    st.info("Click Estimate Cost to calculate the selected scenario.")
    st.stop()

st.divider()

# Cost summary
st.subheader("2. Estimated Infrastructure Costs")

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Average Hourly",
    f"${result['average_hourly_cost']:,.4f}",
)

col2.metric(
    "Average Daily",
    f"${result['average_daily_cost']:,.2f}",
)

col3.metric(
    "Monthly Cost",
    f"${result['monthly_total']:,.2f}",
)

col4.metric(
    "Annual Cost",
    f"${result['annual_total']:,.2f}",
)

st.caption(
    f"Running EC2 and RDS compute cost: "
    f"${result['hourly_compute_cost']:,.4f}/hour"
)

# Service breakdown
st.divider()
st.subheader("3. Cost Breakdown by Service")

service_rows = []

for item in result["breakdown"]:
    monthly = item["monthly_total"]

    percentage = (
        monthly / result["monthly_total"] * 100
        if result["monthly_total"] > 0
        else 0
    )

    service_rows.append({
        "Service": item["service"],
        "Average Hourly ($)": monthly / 730,
        "Daily ($)": monthly * 12 / 365,
        "Monthly ($)": monthly,
        "Annual ($)": monthly * 12,
        "Cost Share (%)": percentage,
    })

service_df = pd.DataFrame(service_rows)

st.dataframe(
    service_df.round(4),
    hide_index=True,
    use_container_width=True,
)

# Cost visualizations
st.subheader("4. Cost Visualization")
service_colors = {
    "EC2": "#0068C9",
    "S3": "#83C9FF",
    "DynamoDB": "#FF2B2B",
    "Lambda": "#FFABAB",
    "RDS": "#29B09D",
}
chart1, chart2 = st.columns(2)

with chart1:
    bar_chart = px.bar(
        service_df,
        x="Service",
        y="Monthly ($)",
        color="Service",
        title="Monthly Cost by AWS Service",
        text_auto=".2f",
        color_discrete_map=service_colors,
    )

    bar_chart.update_layout(showlegend=False)

    st.plotly_chart(
        bar_chart,
        use_container_width=True,
    )

with chart2:
    if result["monthly_total"] > 0:
        pie_chart = px.pie(
            service_df,
            names="Service",
            values="Monthly ($)",
            title="Infrastructure Cost Distribution",
            hole=0.4,
            color="Service",
            color_discrete_map=service_colors,
        )

        st.plotly_chart(
            pie_chart,
            use_container_width=True,
        )
    else:
        st.info("No positive costs to visualize.")

# Individual cost components
st.divider()
st.subheader("5. Resource Cost Details")

component_rows = []

component_mapping = {
    "monthly_compute_cost": (
        "Compute", "compute_pricing_source"
    ),
    "monthly_storage_cost": (
        "Storage", "storage_pricing_source"
    ),
    "monthly_read_cost": (
        "Read Requests", "read_pricing_source"
    ),
    "monthly_write_cost": (
        "Write Requests", "write_pricing_source"
    ),
    "monthly_request_cost": (
        "Invocations", "request_pricing_source"
    ),
    "monthly_execution_cost": (
        "Execution", "execution_pricing_source"
    ),
}

for item in result["breakdown"]:
    for cost_key, details in component_mapping.items():
        if cost_key in item:
            component_name, source_key = details

            component_rows.append({
                "Service": item["service"],
                "Component": component_name,
                "Monthly Cost ($)": item[cost_key],
                "Pricing Source": item.get(
                    source_key, "Unknown"
                ),
            })

component_df = pd.DataFrame(component_rows)

st.dataframe(
    component_df.round(4),
    hide_index=True,
    use_container_width=True,
)

# Detailed calculation results
with st.expander("View Detailed Calculation Results"):
    st.json(result)

# Pricing assumptions
st.divider()
st.subheader("6. Pricing Sources and Assumptions")

st.markdown("""
- All costs are estimated in USD.
- Infrastructure usage is hypothetical, not actual AWS spending.
- Floci Pricing API rates are used when matching prices are available.
- Missing prices use documented fallback assumptions.
- One month is assumed to contain 730 hours and 30 days.
- Annual estimates assume 12 identical months.
- Average hourly cost includes all configured services.
- Running compute cost includes EC2 and RDS instances only.
- EC2 storage assumes general-purpose gp3-style pricing.
- Free-tier discounts, taxes and unconfigured charges are excluded.
- Emulator and fallback prices are not verified live AWS prices.
""")

if result["warnings"]:
    with st.expander(
        f"Pricing Limitations ({len(result['warnings'])})",
        expanded=True,
    ):
        for warning in result["warnings"]:
            st.warning(warning)

# Export
st.divider()
st.subheader("7. Export Cost Estimate")

col1, col2 = st.columns(2)

with col1:
    st.download_button(
        label="Download Service Cost Breakdown",
        data=service_df.to_csv(index=False),
        file_name="infrastructure_cost_estimate.csv",
        mime="text/csv",
    )

with col2:
    st.download_button(
        label="Download Resource Cost Details",
        data=component_df.to_csv(index=False),
        file_name="resource_cost_details.csv",
        mime="text/csv",
    )
