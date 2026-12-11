
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from common.ui import (
    COLORS,
    SEQUENCE,
    kpi_row,
    money,
    chart,
    style,
    insights,
)

from logic.cost_optimizer import (
    generate_recommendations,
    summarize_optimization,
    MONTHLY_BUDGET,
    TARGET_REDUCTION,
)


# ---------------- Page configuration ----------------

st.set_page_config(
    page_title="Cost Optimizer",
    layout="wide",
)

st.title("Intelligent Cost Optimizer")
st.caption("Module 7 | Owner: Areeba")

st.warning(
    "Data source: Simulated infrastructure, Floci pricing "
    "and documented reference pricing assumptions. "
    "Savings require validation before implementation."
)


# ---------------- Sidebar configuration ----------------

with st.sidebar:

    st.header("Optimization settings")

    budget = st.number_input(
        "Monthly budget (USD)",
        min_value=1.0,
        value=float(MONTHLY_BUDGET),
        step=100.0,
    )

    target = st.number_input(
        "Target cost reduction (%)",
        min_value=0.0,
        max_value=100.0,
        value=float(TARGET_REDUCTION),
        step=1.0,
    )

    st.caption(
        "Budget and target settings evaluate the "
        "optimization results without modifying resources."
    )


# ---------------- Generate recommendations ----------------

try:

    recommendations = generate_recommendations()

    summary = summarize_optimization(
        recommendations,
        budget=budget,
        target=target,
    )

except (OSError, ValueError, KeyError) as error:

    st.error(
        f"Unable to generate recommendations: {error}"
    )

    st.stop()


# ---------------- Dashboard KPIs ----------------

kpi_row([
    (
        "Original monthly cost",
        money(summary["original_monthly_cost"]),
        f"{summary['total_resources']} resources",
        None,
        "off",
    ),
    (
        "Optimized monthly cost",
        money(summary["optimized_monthly_cost"]),
        f"-{summary['reduction_percentage']:.2f}%",
        None,
        "inverse",
    ),
    (
        "Monthly savings",
        money(summary["monthly_savings"]),
        f"{summary['total_recommendations']} recommendations",
        None,
        "off",
    ),
    (
        "Annual savings",
        money(summary["annual_savings"]),
        "Projected over 12 months",
        None,
        "off",
    ),
])


# ---------------- Strategy calculations ----------------

if not recommendations.empty:

    strategy_savings = (
        recommendations.groupby("strategy")["monthly_savings"]
        .sum()
        .sort_values(ascending=False)
        .reset_index()
    )

else:

    strategy_savings = pd.DataFrame(
        columns=["strategy", "monthly_savings"]
    )


# ---------------- Dashboard tabs ----------------

overview_tab, recommendations_tab, budget_tab, methods_tab = st.tabs([
    ":material/dashboard: Overview",
    ":material/list_alt: Recommendations",
    ":material/account_balance_wallet: Budget analysis",
    ":material/info: Methodology",
])


# ---------------- Tab 1: Overview ----------------

with overview_tab:

    left, right = st.columns([1, 1])

    with left:

        if not strategy_savings.empty:

            fig = go.Figure(go.Pie(
                labels=strategy_savings["strategy"],
                values=strategy_savings["monthly_savings"],
                hole=0.60,
                sort=False,
                marker=dict(colors=SEQUENCE),
                textinfo="percent",
                hovertemplate=(
                    "%{label}<br>"
                    "$%{value:,.2f}<br>"
                    "%{percent}<extra></extra>"
                ),
            ))

            fig.add_annotation(
                text=(
                    f"<b>{money(summary['monthly_savings'], 0)}</b>"
                    "<br>Monthly savings"
                ),
                x=0.5,
                y=0.5,
                showarrow=False,
                font=dict(size=15),
            )

            fig.update_layout(
                title="Savings distribution"
            )

            chart(style(
                fig,
                height=320,
                legend=False,
            ))

        else:

            st.info(
                "No optimization opportunities identified."
            )

    with right:

        if not strategy_savings.empty:

            fig = px.bar(
                strategy_savings.sort_values(
                    "monthly_savings"
                ),
                x="monthly_savings",
                y="strategy",
                orientation="h",
                title="Monthly savings by strategy",
                text_auto=".2f",
                color="strategy",
                color_discrete_map=dict(
                    zip(strategy_savings["strategy"], SEQUENCE)
                    ),
            )

            fig.update_xaxes(tickprefix="$")

            chart(style(
                fig,
                height=320,
                x_title="Monthly savings (USD)",
                y_title="",
                legend=False,
            ))

        else:

            st.info("No strategy savings available.")


    # Dynamic findings

    findings = [
        (
            f"Identified **{summary['total_recommendations']} "
            f"optimization opportunities** across "
            f"{summary['total_resources']} resources."
        ),
        (
            f"Estimated cost reduction: "
            f"**{summary['reduction_percentage']:.2f}%**, "
            f"with potential annual savings of "
            f"**{money(summary['annual_savings'])}**."
        ),
    ]

    if not strategy_savings.empty:

        largest = strategy_savings.iloc[0]

        findings.append(
            f"Largest savings opportunity: "
            f"**{largest['strategy']}**, contributing "
            f"**{money(largest['monthly_savings'])} per month**."
        )

    if summary["target_met"]:

        findings.append(
            f"The {target:.2f}% reduction target has been met."
        )

    else:

        findings.append(
            f"The {target:.2f}% reduction target "
            "has not been met."
        )

    insights(
        "Key optimization findings",
        findings,
        "success"
        if summary["target_met"] and summary["within_budget"]
        else "warning",
    )


    # Infrastructure cost waterfall

    st.subheader("Infrastructure cost breakdown")

    waterfall_labels = (
        ["Original cost"]
        + strategy_savings["strategy"].tolist()
        + ["Optimized cost"]
    )

    waterfall_values = (
        [summary["original_monthly_cost"]]
        + [
            -value
            for value in strategy_savings["monthly_savings"]
        ]
        + [0]
    )

    waterfall_measures = (
        ["absolute"]
        + ["relative"] * len(strategy_savings)
        + ["total"]
    )

    waterfall_text = (
        [money(summary["original_monthly_cost"])]
        + [
            f"-{money(value)}"
            for value in strategy_savings["monthly_savings"]
        ]
        + [money(summary["optimized_monthly_cost"])]
    )

    fig = go.Figure(go.Waterfall(
        x=waterfall_labels,
        y=waterfall_values,
        measure=waterfall_measures,
        text=waterfall_text,
        textposition="outside",
        decreasing=dict(
            marker_color=COLORS["good"]
        ),
        increasing=dict(
            marker_color=COLORS["bad"]
        ),
        totals=dict(
            marker_color=COLORS["primary"]
        ),
        connector=dict(
            line=dict(
                color=COLORS["muted"],
                dash="dot",
            )
        ),
    ))

    fig.update_layout(
        title="Original to optimized monthly cost"
    )

    fig.update_yaxes(tickprefix="$")

    chart(style(
        fig,
        height=340,
        y_title="Monthly cost (USD)",
        legend=False,
    ))

    st.caption(
        "Overall costs include resources without "
        "optimization recommendations."
    )


# ---------------- Tab 2: Recommendations ----------------

with recommendations_tab:

    if recommendations.empty:

        st.warning(
            "No cost optimization opportunities identified."
        )

    else:

        left, right = st.columns([2, 1])

        with left:

            strategies = ["All"] + sorted(
                recommendations["strategy"]
                .unique()
                .tolist()
            )

            selected_strategy = st.selectbox(
                "Optimization strategy",
                options=strategies,
            )

        filtered = recommendations.copy()

        if selected_strategy != "All":

            filtered = filtered[
                filtered["strategy"] == selected_strategy
            ]

        with right:

            st.metric(
                "Selected monthly savings",
                money(filtered["monthly_savings"].sum()),
                f"{len(filtered)} recommendations",
                delta_color="off",
                border=True,
            )

        recommendation_columns = {
            "rank": "Rank",
            "resource_name": "Resource",
            "service": "Service",
            "strategy": "Optimization strategy",
            "current_cost": "Current cost",
            "optimized_cost": "Optimized cost",
            "monthly_savings": "Monthly savings",
            "savings_percentage": "Savings (%)",
            "recommendation": "Recommendation",
            "validation": "Validation required",
            "pricing_source": "Pricing source",
        }

        display_df = filtered[
            list(recommendation_columns)
        ].rename(
            columns=recommendation_columns
        )

        st.dataframe(
            display_df,
            hide_index=True,
            width="stretch",
            height=350,
            column_config={
                "Current cost":
                    st.column_config.NumberColumn(
                        format="$%.2f"
                    ),
                "Optimized cost":
                    st.column_config.NumberColumn(
                        format="$%.2f"
                    ),
                "Monthly savings":
                    st.column_config.NumberColumn(
                        format="$%.2f"
                    ),
                "Savings (%)":
                    st.column_config.ProgressColumn(
                        min_value=0,
                        max_value=100,
                        format="%.2f%%",
                    ),
            },
        )

        st.caption(
            "Recommendations are ranked by monthly savings. "
            "Only one recommendation per resource is counted."
        )


        # Selected recommendation details

        with st.expander(
            "Inspect an individual recommendation"
        ):

            selected_id = st.selectbox(
                "Select resource",
                options=filtered["resource_id"].tolist(),
                format_func=lambda resource_id: (
                    filtered.loc[
                        filtered["resource_id"] == resource_id,
                        "resource_name",
                    ].iloc[0]
                ),
            )

            selected = filtered.loc[
                filtered["resource_id"] == selected_id
            ].iloc[0]

            left, right = st.columns(2)

            with left:

                st.markdown("**Recommended action**")
                st.write(selected["recommendation"])

                st.markdown("**Validation required**")
                st.write(selected["validation"])

            with right:

                st.metric(
                    "Potential monthly savings",
                    money(selected["monthly_savings"]),
                    border=True,
                )

                st.caption(
                    f"Pricing source: "
                    f"{selected['pricing_source']}"
                )


        # Resource comparison charts

        left, right = st.columns(2)

        with left:

            ordered = filtered.sort_values(
                "monthly_savings",
                ascending=True,
            )

            fig = px.bar(
                ordered,
                x="monthly_savings",
                y="resource_name",
                orientation="h",
                title="Ranked resource savings",
                color_discrete_sequence=[
                    COLORS["good"]
                ],
                text_auto=".2f",
            )

            fig.update_xaxes(tickprefix="$")

            chart(style(
                fig,
                height=max(300, len(filtered) * 30 + 70),
                x_title="Monthly savings (USD)",
                y_title="",
                legend=False,
            ))

        with right:

            fig = go.Figure()

            fig.add_bar(
                y=ordered["resource_name"],
                x=ordered["current_cost"],
                orientation="h",
                name="Current",
                marker_color=COLORS["primary"],
            )

            fig.add_bar(
                y=ordered["resource_name"],
                x=ordered["optimized_cost"],
                orientation="h",
                name="Optimized",
                marker_color=COLORS["good"],
            )

            fig.update_layout(
                title="Current vs optimized resource cost",
                barmode="group",
            )

            fig.update_xaxes(tickprefix="$")

            chart(style(
                fig,
                height=max(300, len(filtered) * 30 + 70),
                x_title="Monthly cost (USD)",
                y_title="",
            ))

        st.download_button(
            "Download recommendations (CSV)",
            data=filtered.to_csv(
                index=False
            ).encode("utf-8"),
            file_name="optimization_recommendations.csv",
            mime="text/csv",
            icon=":material/download:",
        )


# ---------------- Tab 3: Budget analysis ----------------

with budget_tab:

    left, right = st.columns(2)

    with left:

        with st.container(border=True):

            st.subheader("Monthly budget utilization")

            kpi_row([
                ("Budget", money(budget)),
                (
                    "Remaining budget",
                    money(summary["budget_remaining"]),
                ),
            ])

            budget_usage = (
                summary["optimized_monthly_cost"] / budget
            )

            st.progress(
                max(0.0, min(budget_usage, 1.0))
            )

            st.caption(
                f"{budget_usage * 100:.2f}% "
                "of monthly budget used."
            )

            if summary["within_budget"]:

                st.success(
                    "Optimized infrastructure is within budget."
                )

            else:

                st.error(
                    "Optimized infrastructure exceeds budget."
                )

            if summary["original_monthly_cost"] <= budget:

                st.caption(
                    "The original infrastructure was also "
                    "within the selected budget."
                )

    with right:

        with st.container(border=True):

            st.subheader("Cost reduction target")

            kpi_row([
                ("Target reduction", f"{target:.2f}%"),
                (
                    "Estimated reduction",
                    f"{summary['reduction_percentage']:.2f}%",
                ),
            ])

            if target > 0:

                target_progress = (
                    summary["reduction_percentage"] / target
                )

                st.progress(
                    max(0.0, min(target_progress, 1.0))
                )

            difference = (
                summary["reduction_percentage"] - target
            )

            if summary["target_met"]:

                st.success(
                    "Estimated cost reduction target achieved."
                )

                st.caption(
                    f"Target exceeded by "
                    f"{difference:.2f} percentage points."
                )

            else:

                st.warning(
                    "Additional optimization is required."
                )

                st.caption(
                    f"Remaining reduction required: "
                    f"{abs(difference):.2f} percentage points."
                )


    # Budget comparison chart

    comparison = pd.DataFrame({
        "Scenario": [
            "Original infrastructure",
            "Optimized infrastructure",
        ],
        "Monthly cost": [
            summary["original_monthly_cost"],
            summary["optimized_monthly_cost"],
        ],
    })

    fig = px.bar(
        comparison,
        x="Scenario",
        y="Monthly cost",
        color="Scenario",
        color_discrete_sequence=[
            COLORS["primary"],
            COLORS["good"],
        ],
        text_auto=".2f",
        title="Infrastructure costs against monthly budget",
    )

    fig.add_hline(
        y=budget,
        line_dash="dash",
        line_color=COLORS["secondary"],
        annotation_text=f"Budget: {money(budget)}",
        annotation_position="top left",
    )

    fig.update_yaxes(tickprefix="$")

    chart(style(
        fig,
        height=350,
        y_title="Monthly cost (USD)",
        x_title="",
        legend=False,
    ))

    st.caption(
        "Changing the budget or reduction target evaluates "
        "the existing recommendations. It does not change "
        "the optimization calculations."
    )


# ---------------- Tab 4: Methodology ----------------

with methods_tab:

    left, right = st.columns(2)

    with left:

        st.subheader("Optimization strategies")

        strategy_methods = pd.DataFrame({
            "Strategy": [
                "Rightsizing",
                "Idle resource removal",
                "Resource scheduling",
                "Storage optimization",
                "Commitment-based pricing",
            ],
            "Method": [
                "Module 10 utilization analysis",
                "Remove confirmed unused resources",
                "Reduce monthly operating hours",
                "Move eligible data to Standard-IA",
                "Apply hypothetical commitment discounts",
            ],
        })

        st.dataframe(
            strategy_methods,
            hide_index=True,
            width="stretch",
        )

        st.subheader("Calculation methods")

        st.code(
            "Monthly savings = Current cost - Optimized cost\n"
            "Annual savings = Monthly savings x 12\n"
            "Reduction (%) = Savings / Original cost x 100",
            language="text",
        )

    with right:

        st.subheader("Pricing and assumptions")

        st.markdown("""
        - All costs are expressed in USD.
        - Infrastructure utilization and additional resource
          costs are simulated.
        - EC2 rightsizing recommendations come from Module 10.
        - Module 10 uses the Module 1 pricing catalog
          and reference pricing.
        - Billing period: one month.
        - EC2 rightsizing uses the Module 10 regional
          and operating-hour assumptions.
        - Scheduling assumes compute costs scale
          with operating hours.
        - S3 Standard-IA reference rate:
          $0.0125 per GB-month.
        - Commitment-based discounts are hypothetical.
        """)

    with st.expander(
        "Limitations and validation requirements",
        expanded=True,
    ):

        st.markdown("""
        - Idle resources must be confirmed unused.
        - Storage retrieval, transition and minimum-duration
          charges are excluded.
        - Only one recommendation per resource is counted.
        - Recommendations do not automatically modify
          infrastructure.
        - Workload performance and availability must be
          validated before implementing recommendations.
        - Savings are potential estimates, not verified
          production savings.
        """)
