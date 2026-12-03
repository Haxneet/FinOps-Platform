import streamlit as st
import pandas as pd

from logic.cost_optimizer import (
    generate_recommendations,
    summarize_optimization,
    MONTHLY_BUDGET,
    TARGET_REDUCTION,
)


st.title("Intelligent Cost Optimizer")

st.write(
    "Identify cloud cost optimization opportunities, rank "
    "recommendations by potential savings, and evaluate "
    "infrastructure spending against budget targets."
)

st.info(
    "This module uses simulated infrastructure data, "
    "Floci pricing and reference pricing assumptions. "
    "Recommendations require validation before implementation."
)


# 1. Optimization configuration
st.header("1. Optimization Configuration")

col1, col2 = st.columns(2)

with col1:
    budget = st.number_input(
        "Monthly Budget (USD)",
        min_value=1.0,
        value=float(MONTHLY_BUDGET),
        step=100.0
    )

with col2:
    target = st.number_input(
        "Target Cost Reduction (%)",
        min_value=0.0,
        max_value=100.0,
        value=float(TARGET_REDUCTION),
        step=1.0
    )


# Generate optimization recommendations
try:
    recommendations = generate_recommendations()

    summary = summarize_optimization(
        recommendations,
        budget=budget,
        target=target
    )

except (OSError, ValueError, KeyError) as error:
    st.error(f"Unable to generate recommendations: {error}")
    st.stop()


# 2. Infrastructure overview
st.header("2. Infrastructure Cost Overview")

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Total Resources",
    summary["total_resources"]
)

col2.metric(
    "Recommendations",
    summary["total_recommendations"]
)

col3.metric(
    "Original Monthly Cost",
    f"${summary['original_monthly_cost']:,.2f}"
)

col4.metric(
    "Optimized Monthly Cost",
    f"${summary['optimized_monthly_cost']:,.2f}"
)

col1, col2, col3 = st.columns(3)

col1.metric(
    "Monthly Savings",
    f"${summary['monthly_savings']:,.2f}"
)

col2.metric(
    "Annual Savings",
    f"${summary['annual_savings']:,.2f}"
)

col3.metric(
    "Cost Reduction",
    f"{summary['reduction_percentage']:.2f}%"
)


# 3. Ranked optimization recommendations
st.header("3. Ranked Optimization Recommendations")

if recommendations.empty:
    st.warning("No cost optimization opportunities identified.")

else:
    strategies = ["All"] + sorted(
        recommendations["strategy"].unique().tolist()
    )

    selected_strategy = st.selectbox(
        "Filter by optimization strategy",
        strategies
    )

    filtered = recommendations.copy()

    if selected_strategy != "All":
        filtered = filtered[
            filtered["strategy"] == selected_strategy
        ]

    recommendation_columns = {
        "rank": "Rank",
        "resource_name": "Resource",
        "service": "Service",
        "strategy": "Optimization Strategy",
        "current_cost": "Current Cost ($)",
        "optimized_cost": "Optimized Cost ($)",
        "monthly_savings": "Monthly Savings ($)",
        "savings_percentage": "Savings (%)",
        "recommendation": "Recommendation",
        "validation": "Validation Required",
        "pricing_source": "Pricing Source",
    }

    st.dataframe(
        filtered[list(recommendation_columns)]
        .rename(columns=recommendation_columns),
        hide_index=True,
        use_container_width=True,
        column_config={
            "Current Cost ($)": st.column_config.NumberColumn(
                format="$%.2f"
            ),
            "Optimized Cost ($)": st.column_config.NumberColumn(
                format="$%.2f"
            ),
            "Monthly Savings ($)": st.column_config.NumberColumn(
                format="$%.2f"
            ),
            "Savings (%)": st.column_config.NumberColumn(
                format="%.2f%%"
            ),
        }
    )

    st.caption(
        "Recommendations are ranked by potential monthly savings. "
        "Only one recommendation per resource is counted."
    )

    st.metric(
        "Savings from Selected Strategy",
        f"${filtered['monthly_savings'].sum():,.2f}"
    )


# 4. Optimization charts
st.header("4. Optimization Analysis")

if not recommendations.empty:

    st.subheader("Potential Savings by Strategy")

    strategy_savings = (
        recommendations.groupby("strategy")["monthly_savings"]
        .sum()
        .sort_values(ascending=False)
        .rename("Monthly Savings ($)")
    )

    st.bar_chart(strategy_savings)

    st.subheader("Current vs. Optimized Resource Costs")

    resource_costs = filtered.set_index("resource_name")[
        ["current_cost", "optimized_cost"]
    ].rename(columns={
        "current_cost": "Current Cost",
        "optimized_cost": "Optimized Cost",
    })

    st.bar_chart(resource_costs, stack=False)


# 5. Overall infrastructure cost comparison
st.header("5. Original vs. Optimized Infrastructure Cost")

cost_comparison = pd.DataFrame({
    "Scenario": [
        "Original Infrastructure",
        "Optimized Infrastructure",
    ],
    "Monthly Cost ($)": [
        summary["original_monthly_cost"],
        summary["optimized_monthly_cost"],
    ],
}).set_index("Scenario")

st.bar_chart(cost_comparison)

st.caption(
    "Overall infrastructure costs include resources without "
    "optimization recommendations."
)


# 6. Budget and savings targets
st.header("6. Budget and Cost Reduction Targets")

col1, col2 = st.columns(2)

with col1:
    st.subheader("Monthly Budget")

    st.metric(
        "Budget",
        f"${budget:,.2f}"
    )

    st.metric(
        "Remaining Budget",
        f"${summary['budget_remaining']:,.2f}"
    )

    budget_usage = (
        summary["optimized_monthly_cost"] / budget
    )

    st.progress(min(budget_usage, 1.0))

    st.caption(
        f"{budget_usage * 100:.2f}% of monthly budget used."
    )

    if summary["within_budget"]:
        st.success("Optimized infrastructure is within budget.")
    else:
        st.error("Optimized infrastructure exceeds budget.")

with col2:
    st.subheader("Cost Reduction Target")

    st.metric(
        "Target Reduction",
        f"{target:.2f}%"
    )

    st.metric(
        "Estimated Reduction",
        f"{summary['reduction_percentage']:.2f}%"
    )

    if target > 0:
        target_progress = (
            summary["reduction_percentage"] / target
        )

        st.progress(min(target_progress, 1.0))

    if summary["target_met"]:
        st.success("Estimated cost reduction target achieved.")
    else:
        st.warning("Additional optimization is required.")


# 7. Assumptions and limitations
with st.expander("Pricing and Optimization Assumptions"):

    st.markdown("""
    - All costs are expressed in USD.
    - Infrastructure utilization and additional resource costs
      are simulated.
    - EC2 rightsizing recommendations are retrieved from Module 10.
    - Module 10 uses the Module 1 pricing catalog and reference prices.
    - Resource scheduling assumes compute costs scale with running hours.
    - Idle resources must be confirmed unused before removal.
    - S3 Standard-IA pricing uses a reference rate of $0.0125 per GB-month.
    - Storage retrieval, transition and minimum-duration charges
      are excluded.
    - Commitment-based discounts are hypothetical estimates.
    - Only one optimization recommendation per resource is counted.
    - Recommendations do not automatically modify infrastructure.
    - Workload performance and operational requirements must be
      validated before implementing recommendations.
    """)

st.caption(
    "All savings are potential estimates rather than verified "
    "production savings."
)
