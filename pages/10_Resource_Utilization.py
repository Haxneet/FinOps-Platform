
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from common.ui import (
    COLORS,
    kpi_row,
    money,
    chart,
    style,
    insights,
)

from logic.resource_utilization import (
    analyze_resources,
    summarize_resources,
    LOW_UTILIZATION,
    HIGH_UTILIZATION,
    TARGET_UTILIZATION,
)


# ---------------- Page configuration ----------------

st.set_page_config(
    page_title="Resource Utilization",
    layout="wide",
)

st.title("Resource Utilization & Rightsizing")
st.caption("Module 10 | Owner: Areeba")

st.warning(
    "Data source: Simulated monthly EC2 utilization, "
    "Floci pricing and documented reference pricing. "
    "Recommendations require workload validation."
)


# ---------------- Load resource analysis ----------------

try:

    results = analyze_resources()
    summary = summarize_resources(results)

except (OSError, ValueError, KeyError) as error:

    st.error(f"Unable to analyze resources: {error}")
    st.stop()


# ---------------- Status configuration ----------------

STATUS_COLORS = {
    "Underutilized": COLORS["secondary"],
    "Overloaded": COLORS["bad"],
    "Adequately utilized": COLORS["good"],
    "Capacity constrained": COLORS["accent"],
}


# ---------------- Sidebar controls ----------------

with st.sidebar:

    st.header("Resource filters")

    statuses = ["All"] + sorted(
        results["status"].unique().tolist()
    )

    selected_status = st.selectbox(
        "Utilization status",
        options=statuses,
    )

    instance_types = ["All"] + sorted(
        results["instance_type"].unique().tolist()
    )

    selected_instance = st.selectbox(
        "Instance type",
        options=instance_types,
    )

    candidates_only = st.checkbox(
        "Show rightsizing candidates only"
    )

    st.divider()

    st.subheader("Analysis thresholds")

    st.caption(
        f"Low utilization: below {LOW_UTILIZATION}%"
    )

    st.caption(
        f"Overload threshold: {HIGH_UTILIZATION}%"
    )

    st.caption(
        f"Projected CPU and memory limit: "
        f"{TARGET_UTILIZATION}%"
    )

    st.caption(
        "Downsizing requires peak network and disk "
        "utilization below 40%."
    )

    st.caption(
        "Filters affect detailed analysis only. "
        "Overall KPIs remain infrastructure-wide."
    )


# ---------------- Apply filters ----------------

filtered = results.copy()

if selected_status != "All":

    filtered = filtered[
        filtered["status"] == selected_status
    ]

if selected_instance != "All":

    filtered = filtered[
        filtered["instance_type"] == selected_instance
    ]

if candidates_only:

    filtered = filtered[
        filtered["monthly_savings"] > 0
    ]


# ---------------- Dashboard KPIs ----------------

total = summary["total_resources"]

underutilized_percentage = (
    summary["underutilized"] / total * 100
    if total > 0
    else 0
)

kpi_row([
    (
        "Total resources",
        total,
        "EC2 instances",
        None,
        "off",
    ),
    (
        "Underutilized",
        summary["underutilized"],
        f"{underutilized_percentage:.0f}% of resources",
        None,
        "off",
    ),
    (
        "Overloaded",
        summary["overloaded"],
        "Requires capacity review",
        None,
        "off",
    ),
    (
        "Rightsizing candidates",
        summary["rightsizing_candidates"],
        f"{money(summary['total_monthly_savings'])}/month",
        None,
        "off",
    ),
])


# ---------------- Dashboard tabs ----------------

overview_tab, rightsizing_tab, financial_tab, methods_tab = st.tabs([
    ":material/dashboard: Utilization overview",
    ":material/tune: Rightsizing",
    ":material/payments: Financial impact",
    ":material/info: Methodology",
])


# ---------------- Tab 1: Utilization overview ----------------

with overview_tab:

    left, right = st.columns([1, 1.3])

    with left:

        status_counts = (
            results["status"]
            .value_counts()
            .rename_axis("status")
            .reset_index(name="count")
        )

        fig = go.Figure(go.Pie(
            labels=status_counts["status"],
            values=status_counts["count"],
            hole=0.60,
            sort=False,
            marker=dict(
                colors=[
                    STATUS_COLORS.get(
                        status,
                        COLORS["muted"],
                    )
                    for status in status_counts["status"]
                ]
            ),
            textinfo="percent",
            hovertemplate=(
                "%{label}<br>"
                "%{value} resources<br>"
                "%{percent}<extra></extra>"
            ),
        ))

        fig.add_annotation(
            text=f"<b>{total}</b><br>Resources",
            x=0.5,
            y=0.5,
            showarrow=False,
            font=dict(size=16),
        )

        fig.update_layout(
            title="Overall resource health"
        )

        fig = style(
            fig,
            height=330,
            legend=True,
        )

        fig.update_layout(
            legend=dict(
                orientation="h",
                y=-0.08,
                x=0.5,
                xanchor="center",
            ),
            margin=dict(l=10, r=10, t=45, b=65),
        )

        chart(fig)

    with right:

        if filtered.empty:

            st.info(
                "No resources match the selected filters."
            )

        else:

            fig = px.scatter(
                filtered,
                x="avg_cpu",
                y="avg_memory",
                color="status",
                color_discrete_map=STATUS_COLORS,
                hover_name="resource_name",
                hover_data=[
                    "instance_type",
                    "peak_cpu",
                    "peak_memory",
                    "peak_network",
                    "peak_disk",
                ],
                title="Average CPU vs memory utilization",
            )

            fig.update_traces(
                marker=dict(size=13, opacity=0.85)
            )

            # Highlight the low-utilization region.
            fig.add_shape(
                type="rect",
                x0=0,
                x1=LOW_UTILIZATION,
                y0=0,
                y1=LOW_UTILIZATION,
                fillcolor=COLORS["secondary"],
                opacity=0.10,
                line_width=0,
                layer="below",
            )

            fig.add_vline(
                x=LOW_UTILIZATION,
                line_dash="dash",
                line_color=COLORS["muted"],
            )

            fig.add_hline(
                y=LOW_UTILIZATION,
                line_dash="dash",
                line_color=COLORS["muted"],
            )

            fig.update_xaxes(
                range=[0, 105],
                ticksuffix="%",
            )

            fig.update_yaxes(
                range=[0, 105],
                ticksuffix="%",
            )

            fig = style(
                fig,
                height=330,
                x_title="Average CPU",
                y_title="Average memory",
            )

            fig.update_layout(
                hovermode="closest",
                legend=dict(
                    orientation="h",
                    y=-0.28,
                    x=0.5,
                    xanchor="center",
                ),
                margin=dict(l=10, r=10, t=45, b=75),
            )

            chart(fig)

    st.caption(
        "The shaded scatter region identifies low average "
        "CPU and memory usage. Classification also considers "
        "peak utilization, network and disk capacity."
    )


    # Dynamic utilization findings

    findings = [
        (
            f"**{summary['underutilized']} of {total} resources** "
            "are classified as underutilized."
        ),
        (
            f"**{summary['rightsizing_candidates']} resources** "
            "have cost-saving rightsizing recommendations."
        ),
        (
            f"Potential monthly savings: "
            f"**{money(summary['total_monthly_savings'])}**, "
            f"equivalent to a "
            f"**{summary['savings_percentage']:.2f}%** "
            "reduction in EC2 compute costs."
        ),
    ]

    if summary["overloaded"] > 0:

        findings.append(
            f"**{summary['overloaded']} overloaded resources** "
            "require capacity review rather than downsizing."
        )

    if summary["capacity_constrained"] > 0:

        findings.append(
            f"**{summary['capacity_constrained']} resources** "
            "have network or disk capacity constraints."
        )

    insights(
        "Key utilization findings",
        findings,
        "info",
    )


    # Resource utilization table

    st.subheader("Resource utilization")

    st.caption(
        f"Displaying {len(filtered)} of {total} resources."
    )

    utilization_columns = {
        "resource_name": "Resource",
        "instance_type": "Instance type",
        "avg_cpu": "Average CPU (%)",
        "peak_cpu": "Peak CPU (%)",
        "avg_memory": "Average memory (%)",
        "peak_memory": "Peak memory (%)",
        "peak_network": "Peak network (%)",
        "peak_disk": "Peak disk (%)",
        "status": "Status",
    }

    utilization_display = filtered[
        list(utilization_columns)
    ].rename(columns=utilization_columns)

    utilization_config = {
        label: st.column_config.ProgressColumn(
            min_value=0,
            max_value=100,
            format="%.1f%%",
        )
        for label in utilization_columns.values()
        if "(%)" in label
    }

    st.dataframe(
        utilization_display,
        hide_index=True,
        width="stretch",
        height=350,
        column_config=utilization_config,
    )


    # Detailed CPU and memory charts

    if not filtered.empty:

        with st.expander(
            "Detailed CPU and memory analysis"
        ):

            left, right = st.columns(2)

            chart_height = max(
                300,
                len(filtered) * 32 + 80,
            )

            with left:

                fig = go.Figure()

                fig.add_bar(
                    y=filtered["resource_name"],
                    x=filtered["avg_cpu"],
                    orientation="h",
                    name="Average CPU",
                    marker_color=COLORS["primary"],
                )

                fig.add_bar(
                    y=filtered["resource_name"],
                    x=filtered["peak_cpu"],
                    orientation="h",
                    name="Peak CPU",
                    marker_color=COLORS["secondary"],
                )

                fig.update_layout(
                    title="CPU utilization",
                    barmode="group",
                )

                fig.add_vline(
                    x=HIGH_UTILIZATION,
                    line_dash="dash",
                    line_color=COLORS["bad"],
                )

                fig.update_xaxes(
                    range=[0, 105],
                    ticksuffix="%",
                )

                chart(style(
                    fig,
                    height=chart_height,
                    x_title="CPU utilization",
                    y_title="",
                ))

            with right:

                fig = go.Figure()

                fig.add_bar(
                    y=filtered["resource_name"],
                    x=filtered["avg_memory"],
                    orientation="h",
                    name="Average memory",
                    marker_color=COLORS["teal"],
                )

                fig.add_bar(
                    y=filtered["resource_name"],
                    x=filtered["peak_memory"],
                    orientation="h",
                    name="Peak memory",
                    marker_color=COLORS["accent"],
                )

                fig.update_layout(
                    title="Memory utilization",
                    barmode="group",
                )

                fig.add_vline(
                    x=HIGH_UTILIZATION,
                    line_dash="dash",
                    line_color=COLORS["bad"],
                )

                fig.update_xaxes(
                    range=[0, 105],
                    ticksuffix="%",
                )

                chart(style(
                    fig,
                    height=chart_height,
                    x_title="Memory utilization",
                    y_title="",
                ))

    st.download_button(
        "Download utilization data",
        data=utilization_display.to_csv(
            index=False
        ).encode("utf-8"),
        file_name="resource_utilization.csv",
        mime="text/csv",
        icon=":material/download:",
    )


# ---------------- Tab 2: Rightsizing ----------------

with rightsizing_tab:

    recommendations = filtered.sort_values(
        "monthly_savings",
        ascending=False,
    )

    candidates = recommendations[
        recommendations["monthly_savings"] > 0
    ]

    kpi_row([
        (
            "Matching resources",
            len(recommendations),
        ),
        (
            "Rightsizing candidates",
            len(candidates),
        ),
        (
            "Selected monthly savings",
            money(candidates["monthly_savings"].sum()),
        ),
    ])

    if recommendations.empty:

        st.info(
            "No resources match the selected filters."
        )

    else:

        st.subheader("Instance recommendations")

        recommendation_columns = {
            "resource_name": "Resource",
            "instance_type": "Current instance",
            "recommended_type": "Proposed instance",
            "projected_cpu": "Projected peak CPU (%)",
            "projected_memory": "Projected peak memory (%)",
            "recommendation": "Recommendation",
            "monthly_savings": "Monthly savings",
        }

        recommendation_display = recommendations[
            list(recommendation_columns)
        ].rename(columns=recommendation_columns)

        st.dataframe(
            recommendation_display,
            hide_index=True,
            width="stretch",
            height=350,
            column_config={
                "Projected peak CPU (%)":
                    st.column_config.NumberColumn(
                        format="%.1f%%",
                    ),
                "Projected peak memory (%)":
                    st.column_config.NumberColumn(
                        format="%.1f%%",
                    ),
                "Monthly savings":
                    st.column_config.NumberColumn(
                        format="$%.2f",
                    ),
            },
        )


        # Individual resource inspection

        st.subheader("Inspect resource recommendation")

        selected_id = st.selectbox(
            "Select resource",
            options=recommendations["resource_id"].tolist(),
            format_func=lambda resource_id: (
                recommendations.loc[
                    recommendations["resource_id"] == resource_id,
                    "resource_name",
                ].iloc[0]
            ),
        )

        selected = recommendations.loc[
            recommendations["resource_id"] == selected_id
        ].iloc[0]

        left, right = st.columns([1, 1.3])

        with left:

            with st.container(border=True):

                st.markdown("**Instance configuration**")

                st.metric(
                    "Current instance",
                    selected["instance_type"],
                )

                st.metric(
                    "Recommended instance",
                    selected["recommended_type"],
                )

                st.caption(
                    f"Status: {selected['status']}"
                )

                st.markdown("**Recommended action**")
                st.write(selected["recommendation"])

                st.metric(
                    "Potential monthly savings",
                    money(selected["monthly_savings"]),
                )

        with right:

            projected = pd.DataFrame({
                "Metric": [
                    "Peak CPU",
                    "Peak memory",
                ],
                "Current": [
                    selected["peak_cpu"],
                    selected["peak_memory"],
                ],
                "Projected": [
                    selected["projected_cpu"],
                    selected["projected_memory"],
                ],
            })

            fig = go.Figure()

            fig.add_bar(
                x=projected["Metric"],
                y=projected["Current"],
                name="Current",
                marker_color=COLORS["primary"],
            )

            fig.add_bar(
                x=projected["Metric"],
                y=projected["Projected"],
                name="Projected",
                marker_color=COLORS["teal"],
            )

            fig.add_hline(
                y=TARGET_UTILIZATION,
                line_dash="dash",
                line_color=COLORS["secondary"],
                annotation_text=(
                    f"{TARGET_UTILIZATION}% downsizing limit"
                ),
                annotation_position="top left",
            )

            fig.update_layout(
                title="Current vs projected peak utilization",
                barmode="group",
            )

            upper_limit = max(
                105,
                projected[["Current", "Projected"]]
                .max().max() * 1.1,
            )

            fig.update_yaxes(
                range=[0, upper_limit],
                ticksuffix="%",
            )

            chart(style(
                fig,
                height=350,
                y_title="Peak utilization",
                x_title="",
            ))

            if selected["monthly_savings"] > 0:

                st.success(
                    "Candidate satisfies the implemented "
                    "downsizing capacity checks."
                )

            else:

                st.info(
                    "No cost-saving downsize is recommended "
                    "for this resource."
                )

        st.caption(
            "Projected utilization is an estimate based on "
            "instance capacity ratios, not a measured result. "
            "CPU credits, network, disk and workload "
            "performance must still be validated."
        )

        st.download_button(
            "Download rightsizing recommendations",
            data=recommendation_display.to_csv(
                index=False
            ).encode("utf-8"),
            file_name="rightsizing_recommendations.csv",
            mime="text/csv",
            icon=":material/download:",
        )


# ---------------- Tab 3: Financial impact ----------------

with financial_tab:

    st.caption(
        "Overall financial results include all resources, "
        "regardless of the selected filters."
    )

    kpi_row([
        (
            "Current monthly cost",
            money(summary["current_monthly_cost"]),
        ),
        (
            "Proposed monthly cost",
            money(summary["recommended_monthly_cost"]),
            f"-{summary['savings_percentage']:.2f}%",
            None,
            "inverse",
        ),
        (
            "Monthly savings",
            money(summary["total_monthly_savings"]),
        ),
        (
            "Annual savings",
            money(summary["total_monthly_savings"] * 12),
        ),
    ])

    left, right = st.columns(2)

    with left:

        comparison = pd.DataFrame({
            "Scenario": [
                "Current",
                "Proposed",
            ],
            "Monthly cost": [
                summary["current_monthly_cost"],
                summary["recommended_monthly_cost"],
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
            title="Overall infrastructure cost",
        )

        fig.update_yaxes(tickprefix="$")

        chart(style(
            fig,
            height=320,
            y_title="Monthly cost (USD)",
            x_title="",
            legend=False,
        ))

    with right:

        savings_resources = filtered[
            filtered["monthly_savings"] > 0
        ].sort_values(
            "monthly_savings",
            ascending=True,
        )

        if savings_resources.empty:

            st.info(
                "No cost-saving candidates match "
                "the selected filters."
            )

        else:

            fig = px.bar(
                savings_resources,
                x="monthly_savings",
                y="resource_name",
                orientation="h",
                text_auto=".2f",
                title="Selected savings by resource",
                color_discrete_sequence=[
                    COLORS["good"]
                ],
            )

            fig.update_xaxes(tickprefix="$")

            chart(style(
                fig,
                height=max(
                    320,
                    len(savings_resources) * 30 + 80,
                ),
                x_title="Monthly savings (USD)",
                y_title="",
                legend=False,
            ))


    # Resource cost and pricing details

    st.subheader("Resource cost breakdown")

    cost_columns = {
        "resource_name": "Resource",
        "region": "Region",
        "monthly_hours": "Monthly hours",
        "current_monthly_cost": "Current cost",
        "recommended_monthly_cost": "Proposed cost",
        "monthly_savings": "Monthly savings",
        "current_price_source": "Current price source",
        "recommended_price_source": "Proposed price source",
    }

    cost_display = filtered[
        list(cost_columns)
    ].rename(columns=cost_columns)

    st.dataframe(
        cost_display,
        hide_index=True,
        width="stretch",
        height=350,
        column_config={
            column: st.column_config.NumberColumn(
                format="$%.2f"
            )
            for column in [
                "Current cost",
                "Proposed cost",
                "Monthly savings",
            ]
        },
    )

    if not filtered.empty:

        with st.expander(
            "Compare individual resource costs"
        ):

            ordered = filtered.sort_values(
                "current_monthly_cost",
                ascending=True,
            )

            fig = go.Figure()

            fig.add_bar(
                y=ordered["resource_name"],
                x=ordered["current_monthly_cost"],
                orientation="h",
                name="Current",
                marker_color=COLORS["primary"],
            )

            fig.add_bar(
                y=ordered["resource_name"],
                x=ordered["recommended_monthly_cost"],
                orientation="h",
                name="Proposed",
                marker_color=COLORS["good"],
            )

            fig.update_layout(
                title="Current vs proposed resource costs",
                barmode="group",
            )

            fig.update_xaxes(tickprefix="$")

            chart(style(
                fig,
                height=max(
                    320,
                    len(filtered) * 35 + 80,
                ),
                x_title="Monthly cost (USD)",
                y_title="",
            ))

    st.download_button(
        "Download resource cost breakdown",
        data=cost_display.to_csv(
            index=False
        ).encode("utf-8"),
        file_name="rightsizing_cost_breakdown.csv",
        mime="text/csv",
        icon=":material/download:",
    )


# ---------------- Tab 4: Methodology ----------------

with methods_tab:

    left, right = st.columns(2)

    with left:

        st.subheader("Resource classification rules")

        classification_rules = pd.DataFrame({
            "Classification": [
                "Overloaded",
                "Capacity constrained",
                "Underutilized",
                "Adequately utilized",
            ],
            "Condition": [
                (
                    f"Peak CPU or memory >= "
                    f"{HIGH_UTILIZATION}%"
                ),
                (
                    f"Peak network or disk >= "
                    f"{TARGET_UTILIZATION}%"
                ),
                (
                    f"Average CPU and memory < "
                    f"{LOW_UTILIZATION}%; both peaks "
                    f"<= {TARGET_UTILIZATION}%"
                ),
                "None of the preceding conditions apply",
            ],
        })

        st.dataframe(
            classification_rules,
            hide_index=True,
            width="stretch",
        )

        st.caption(
            "Classification rules are evaluated "
            "in the order shown."
        )

        st.subheader("Projected utilization formulas")

        st.code(
            "Projected CPU = Peak CPU x "
            "Current vCPU / Proposed vCPU\n\n"
            "Projected memory = Peak memory x "
            "Current RAM / Proposed RAM",
            language="text",
        )

        st.subheader("Cost formulas")

        st.code(
            "Monthly cost = Hourly price x Running hours\n"
            "Monthly savings = Current cost - Proposed cost\n"
            "Annual savings = Monthly savings x 12",
            language="text",
        )

    with right:

        st.subheader("Pricing assumptions")

        st.markdown("""
        - All utilization measurements are simulated.
        - All costs are expressed in USD.
        - EC2 Linux, shared tenancy, On-Demand pricing.
        - Monthly running hours and regions are defined
          in the resource dataset.
        - Floci prices are retrieved from Module 1.
        - Reference pricing is used when matching Floci
          prices are unavailable.
        - Storage, networking, taxes and additional
          service charges are excluded.
        """)

        st.subheader("Downsizing requirements")

        st.markdown(f"""
        - Resource must be classified as underutilized.
        - A smaller supported instance must be available
          within the same instance family.
        - Projected peak CPU and memory must not exceed
          {TARGET_UTILIZATION}%.
        - Peak network and disk utilization must both
          be below 40%.
        - The proposed instance must provide a cost benefit
          to be counted as a savings candidate.
        """)

    with st.expander(
        "Limitations and validation requirements",
        expanded=True,
    ):

        st.markdown("""
        - CPU utilization alone is insufficient for rightsizing.
        - T3 CPU credits and burst behavior require validation.
        - Network and disk capacity must be reviewed.
        - Projected utilization is calculated using
          instance capacity ratios.
        - Overloaded resources are flagged for review,
          not automatically upgraded.
        - Recommendations do not modify infrastructure.
        - Savings are hypothetical until workload performance
          and availability are validated.
        """)
