import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from common.banners import data_source_notice
from common.pricing_panel import (
    ec2_type_select,
    price_book_with_refresh,
    pricing_sources,
    pricing_status,
    source_label,
)
from common.ui import COLORS, SEQUENCE, chart, insights, kpi_row, money, page_header, style
from logic import workload

st.set_page_config(page_title="Workload Simulator", layout="wide")
page_header(
    "Workload Simulator",
    "Module 6",
    "How does monthly traffic drive the infrastructure you need, and what it costs?",
)
data_source_notice("simulated")

PRICE_PREFIXES = ("ec2:", "rds:", "alb:", "transfer:")
book = price_book_with_refresh()
pricing_status(book, PRICE_PREFIXES)

COMPONENTS = ["EC2 cost", "Load balancer cost", "Database cost", "Data transfer cost"]
COMPONENT_COLORS = dict(zip(COMPONENTS, SEQUENCE))

# ---------------- Sidebar: infrastructure assumptions ----------------
with st.sidebar:
    st.header("Infrastructure assumptions")
    instance_type = ec2_type_select(book)
    rps = st.number_input("Requests per second one instance can serve", 1.0, 500.0, 8.0, 1.0)
    peak = st.number_input("Peak traffic vs monthly average (x)", 1.0, 20.0, 5.0, 0.5)
    min_inst = st.number_input("Minimum instances (availability)", 1, 10, 2, 1)
    kb = st.number_input("Average response size (KB)", 1.0, 5000.0, 150.0, 10.0)
    include_rds = st.checkbox("Include database (RDS)", value=True)
    rds_type = st.selectbox(
        "RDS instance type",
        list(book.rds_hourly),
        index=0,
        format_func=lambda t: f"{t} (${book.rds_hourly[t]:.4f}/h, "
        + ("Floci" if book.from_floci(f'rds:{t}') else "documented") + ")",
    )

cfg = workload.WorkloadConfig(
    instance_type=instance_type,
    rps_per_instance=float(rps),
    peak_factor=float(peak),
    min_instances=int(min_inst),
    avg_response_kb=float(kb),
    include_rds=include_rds,
    rds_type=rds_type,
)

# ---------------- Workload input ----------------
with st.expander("Edit the monthly workload", expanded=False, icon=":material/edit:"):
    st.caption("Change request volumes to test your own growth scenario.")
    base = pd.DataFrame(workload.DEFAULT_MONTHLY_REQUESTS, columns=["Period", "Monthly requests"])
    edited = st.data_editor(
        base, num_rows="fixed", width="stretch", key="wl_editor",
        column_config={"Monthly requests": st.column_config.NumberColumn(format="%d", min_value=0)},
    )
edited["Monthly requests"] = pd.to_numeric(edited["Monthly requests"], errors="coerce").fillna(0)
result = workload.simulate(list(zip(edited["Period"], edited["Monthly requests"])), cfg, book)
periods = list(result["Period"])

# ---------------- KPIs ----------------
first, last = result.iloc[0], result.iloc[-1]
total = result["Total monthly cost"].sum()
growth = last["Monthly requests"] / first["Monthly requests"] if first["Monthly requests"] else 0
cost_growth = last["Total monthly cost"] / first["Total monthly cost"] if first["Total monthly cost"] else 0
unit_change = (
    (last["Cost per 1M requests"] - first["Cost per 1M requests"]) / first["Cost per 1M requests"] * 100
    if first["Cost per 1M requests"] else 0
)
kpi_row([
    ("Total for the period", money(total), f"{len(result)} months", None, "off",
     list(result["Total monthly cost"].cumsum())),
    ("Final month cost", money(last["Total monthly cost"]),
     f"{cost_growth:,.1f}x vs {first['Period']}", None, "inverse", list(result["Total monthly cost"])),
    ("Peak EC2 instances", int(result["EC2 instances"].max()),
     f"+{int(result['EC2 instances'].max() - result['EC2 instances'].min())} from the start", None, "off",
     list(result["EC2 instances"])),
    ("Cost per 1M requests", money(last["Cost per 1M requests"]),
     f"{unit_change:,.0f}% vs {first['Period']}", "Lower is better", "inverse",
     list(result["Cost per 1M requests"])),
])

# ---------------- Insights ----------------
component_totals = result[COMPONENTS].sum()
driver = component_totals.idxmax()
driver_share = component_totals.max() / total * 100 if total else 0
level_changes = [
    f"{r['Period']} ({r['Workload level']})"
    for i, r in result.iterrows()
    if i == 0 or r["Workload level"] != result.iloc[i - 1]["Workload level"]
]
insights("Key findings", [
    f"Traffic grows **{growth:,.1f}x** from {first['Period']} to {last['Period']}, "
    f"but monthly cost grows only **{cost_growth:,.1f}x**.",
    f"**{driver.replace(' cost', '')}** is the largest cost driver at **{driver_share:.0f}%** of spend.",
    f"Cost per million requests falls from {money(first['Cost per 1M requests'])} to "
    f"{money(last['Cost per 1M requests'])}, because fixed costs (database, minimum fleet, "
    "load balancer) are spread over more traffic.",
    "Workload level changes: " + " → ".join(level_changes) + ".",
])

tab1, tab2, tab3, tab4 = st.tabs(
    [":material/trending_up: Growth forecast", ":material/stacked_bar_chart: Cost breakdown",
     ":material/compare_arrows: Scenario comparison", ":material/table: Data"]
)

# ---------------- Tab 1: growth ----------------
with tab1:
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_bar(x=periods, y=result["Monthly requests"], name="Monthly requests",
                marker_color=COLORS["primary"], opacity=0.55,
                customdata=result["Workload level"],
                hovertemplate="%{y:,.0f} requests (%{customdata})<extra></extra>")
    fig.add_scatter(x=periods, y=result["Total monthly cost"], name="Total monthly cost",
                    mode="lines+markers+text", line=dict(color=COLORS["secondary"], width=3),
                    text=[money(v, 0) for v in result["Total monthly cost"]], textposition="top center",
                    secondary_y=True, hovertemplate="$%{y:,.2f}<extra></extra>")
    fig.update_yaxes(title_text="Requests per month", secondary_y=False)
    fig.update_yaxes(title_text="USD per month", secondary_y=True,
                     range=[0, result["Total monthly cost"].max() * 1.18],
                     tickprefix="$", tickformat=",.0f", showgrid=False)
    fig.update_yaxes(secondary_y=False, range=[0, result["Monthly requests"].max() * 1.18])
    fig.update_layout(title="Traffic vs monthly cost")
    chart(style(fig, height=420))

    left, right = st.columns(2)
    with left:
        fig = go.Figure(go.Scatter(
            x=periods, y=result["EC2 instances"], mode="lines+markers", line_shape="hv",
            line=dict(color=COLORS["teal"], width=3), fill="tozeroy", name="EC2 instances",
        ))
        fig.update_layout(title=f"EC2 instances needed ({instance_type})")
        chart(style(fig, height=320, y_title="Instances", legend=False))
    with right:
        fig = go.Figure(go.Scatter(
            x=periods, y=result["Cost per 1M requests"], mode="lines+markers",
            line=dict(color=COLORS["good"], width=3), name="Cost per 1M requests",
        ))
        fig.update_layout(title="Unit cost: USD per million requests")
        chart(style(fig, height=320, y_title="USD", legend=False))

# ---------------- Tab 2: breakdown ----------------
with tab2:
    left, right = st.columns([3, 2])
    with left:
        fig = go.Figure()
        for comp in COMPONENTS:
            fig.add_bar(x=periods, y=result[comp], name=comp.replace(" cost", ""),
                        marker_color=COMPONENT_COLORS[comp],
                        hovertemplate="$%{y:,.2f}<extra>" + comp + "</extra>")
        fig.update_layout(barmode="stack", title="Monthly cost by component")
        chart(style(fig, height=400, y_title="USD per month"))
    with right:
        fig = go.Figure(go.Pie(
            labels=[c.replace(" cost", "") for c in COMPONENTS], values=component_totals.values,
            hole=0.55, marker=dict(colors=SEQUENCE[: len(COMPONENTS)]), sort=False,
            textinfo="percent+label",
        ))
        fig.update_layout(title="Share of total spend", annotations=[dict(
            text=money(total, 0), x=0.5, y=0.5, showarrow=False, font_size=18)])
        chart(style(fig, height=400, legend=False))

    share = result[COMPONENTS].div(result["Total monthly cost"], axis=0) * 100
    fig = go.Figure()
    for comp in COMPONENTS:
        fig.add_scatter(x=periods, y=share[comp], name=comp.replace(" cost", ""), stackgroup="one",
                        line=dict(color=COMPONENT_COLORS[comp]), hovertemplate="%{y:.1f}%")
    fig.update_layout(title="How the cost mix shifts as traffic grows")
    chart(style(fig, height=320, y_title="% of monthly cost"))

# ---------------- Tab 3: scenarios ----------------
with tab3:
    st.caption("Compare representative low, medium and high monthly volumes. Edit them below.")
    scen_base = pd.DataFrame(workload.DEFAULT_SCENARIOS, columns=["Scenario", "Monthly requests"])
    scen_edit = st.data_editor(
        scen_base, num_rows="fixed", width="stretch", key="scen_editor",
        column_config={"Monthly requests": st.column_config.NumberColumn(format="%d", min_value=0)},
    )
    scen_edit["Monthly requests"] = pd.to_numeric(scen_edit["Monthly requests"], errors="coerce").fillna(0)
    scen = workload.simulate(list(zip(scen_edit["Scenario"], scen_edit["Monthly requests"])), cfg, book)

    cols = st.columns(len(scen))
    for col, (_, r) in zip(cols, scen.iterrows()):
        col.metric(f"{r['Period']} ({r['Monthly requests'] / 1e6:,.0f}M req)",
                   money(r["Total monthly cost"]),
                   f"{int(r['EC2 instances'])} instances", delta_color="off", border=True)

    fig = go.Figure()
    for comp in COMPONENTS:
        fig.add_bar(x=scen["Period"], y=scen[comp], name=comp.replace(" cost", ""),
                    marker_color=COMPONENT_COLORS[comp])
    fig.update_layout(barmode="stack", title="Monthly cost by scenario")
    chart(style(fig, height=380, y_title="USD per month"))

# ---------------- Tab 4: data ----------------
money_cols = {c: st.column_config.NumberColumn(format="$%.2f") for c in COMPONENTS + ["Total monthly cost", "Cost per 1M requests"]}
with tab4:
    st.dataframe(
        result, width="stretch", hide_index=True,
        column_config={"Monthly requests": st.column_config.NumberColumn(format="%d"), **money_cols},
    )
    st.download_button(
        "Download workload results (CSV)",
        result.to_csv(index=False).encode("utf-8"),
        file_name="workload_simulation.csv",
        mime="text/csv",
        icon=":material/download:",
    )

# ---------------- Pricing and assumptions ----------------
pricing_sources(book, PRICE_PREFIXES)

with st.expander("Assumptions and exclusions"):
    st.markdown(
        f"""
- **Pricing source:** EC2 {instance_type} at ${book.ec2_hourly[instance_type]}/hour from {source_label(book, f'ec2:{instance_type}')};
  RDS {rds_type} at ${book.rds_hourly[rds_type]}/hour from {source_label(book, f'rds:{rds_type}')};
  load balancer from {source_label(book, 'alb:hour', 'alb:lcu')};
  data transfer from {source_label(book, 'transfer:out')}.
- **Region:** {book.region}
- **Pricing model:** On-Demand, running 730 hours per month.
- **Resource configuration:** {instance_type} application servers behind an Application Load Balancer; {rds_type if include_rds else 'no database'}.
- **Billing period:** one calendar month per row.
- **Sizing rule:** instances = peak requests per second divided by capacity per instance, rounded up, never below the minimum. The fleet is sized for the monthly peak and runs all month, so this is a conservative estimate.
- **Peak requests per second** = monthly requests / 2,628,000 seconds x peak factor.
- **Load balancer:** ${book.alb_hourly}/hour plus ${book.alb_lcu_hourly} per LCU-hour, with LCUs estimated from data processed and request rate (simplified).
- **Data transfer:** response size x requests x ${book.transfer_out_per_gb} per GB, free tier ignored.
- **Excluded:** taxes, discounts, storage, backups, CloudWatch, NAT gateways, cross-AZ traffic, and request-based charges for other services.
- All figures are simulated estimates, not actual AWS spend.
"""
    )
