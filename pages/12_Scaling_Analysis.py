import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from common.banners import data_source_notice
from common.pricing_panel import (
    ec2_type_select,
    price_book_with_refresh,
    pricing_sources,
    pricing_status,
    source_label,
)
from common.ui import COLORS, chart, insights, kpi_row, money, page_header, style
from logic import scaling

st.set_page_config(page_title="Scaling Analysis", layout="wide")
page_header(
    "Scaling Analysis",
    "Module 12",
    "Fixed fleet or Auto Scaling: which one costs less for the same workload?",
)
data_source_notice("simulated")

PRICE_PREFIXES = ("ec2:", "alb:")
book = price_book_with_refresh()
pricing_status(book, PRICE_PREFIXES)

# ---------------- Sidebar inputs ----------------
with st.sidebar:
    st.header("Infrastructure")
    instance_type = ec2_type_select(book)
    fixed_count = st.number_input("Fixed fleet size (instances)", 1, 50, 8, 1)
    min_inst = st.number_input("Auto Scaling minimum", 1, 50, 2, 1)
    max_inst = st.number_input("Auto Scaling maximum", 1, 100, 8, 1)
    overhead = st.slider("Scaling overhead (%)", 0, 50, 10,
                         help="Extra instance-hours from warm-up, cooldown and scale-out lag.")
    lcu = st.number_input("Average load balancer LCUs", 0.0, 100.0, 5.0, 0.5)

if min_inst > max_inst:
    st.error("The Auto Scaling minimum cannot be higher than the maximum.")
    st.stop()

# ---------------- Workload profile ----------------
with st.expander("Edit the workload profile", expanded=False, icon=":material/edit:"):
    st.caption("How many instances each level needs, and how much of the month is spent at each level.")
    profile = pd.DataFrame(
        {
            "Workload level": scaling.LEVELS,
            "Instances required": [scaling.DEFAULT_REQUIRED[l] for l in scaling.LEVELS],
            "Share of month (%)": [scaling.DEFAULT_SHARE_PCT[l] for l in scaling.LEVELS],
        }
    )
    profile = st.data_editor(profile, num_rows="fixed", width="stretch", key="profile_editor",
                             disabled=["Workload level"])
required = {r["Workload level"]: int(r["Instances required"]) for _, r in profile.iterrows()}
share = {r["Workload level"]: float(r["Share of month (%)"]) for _, r in profile.iterrows()}

total_share = sum(share.values())
if abs(total_share - 100) > 0.01:
    if total_share <= 0:
        st.error("Shares must add up to more than zero.")
        st.stop()
    st.warning(f"Shares add up to {total_share:.1f}%, not 100%. They have been scaled to 100%.")
    share = {k: v * 100 / total_share for k, v in share.items()}

# ---------------- Calculations ----------------
args = (instance_type, int(fixed_count), int(min_inst), int(max_inst), required, share, float(overhead), float(lcu))
res = scaling.compare(*args, prices=book)
table = res["table"]
strategies = scaling.strategy_table(
    instance_type, int(min_inst), int(max_inst), required, share, float(overhead), float(lcu), prices=book,
)
shares_to_test = [0, 2.5, 5, 7.5, 10, 15, 20, 25, 30, 40, 50]
sweep = scaling.peak_share_sweep(*args, shares_to_test, prices=book)
breakeven = scaling.breakeven_peak_share(sweep)
week = scaling.demand_profile(required, share, int(fixed_count), int(min_inst), int(max_inst))

fixed_hours = table["Fixed running"].mul(table["Hours"]).sum()
auto_hours = table["Auto scaling running"].mul(table["Hours"]).sum() * (1 + overhead / 100)
idle_fixed = (table["Fixed running"] - table["Instances required"]).clip(lower=0).mul(table["Hours"]).sum()
idle_cost = idle_fixed * book.ec2_hourly[instance_type]

# ---------------- KPIs ----------------
kpi_row([
    ("Fixed fleet (monthly)", money(res["fixed_monthly"]), f"{int(fixed_count)} × {instance_type}", None, "off"),
    ("Auto Scaling (monthly)", money(res["auto_monthly"]),
     f"{-res['savings_pct']:.1f}% vs fixed", None, "inverse"),
    ("Monthly savings", money(res["savings_monthly"]), f"{res['savings_pct']:.1f}% of fixed cost",
     "Fixed monthly cost minus Auto Scaling monthly cost", "off"),
    ("Annual savings", money(res["savings_annual"]), None, "Monthly savings × 12"),
])

# ---------------- Verdict ----------------
bullets = [
    f"Auto Scaling runs **{auto_hours:,.0f}** instance-hours a month vs **{fixed_hours:,.0f}** for the "
    f"fixed fleet ({(1 - auto_hours / fixed_hours) * 100 if fixed_hours else 0:.0f}% fewer, including the "
    f"{overhead}% scaling overhead).",
    f"The fixed fleet pays for **{idle_fixed:,.0f} idle instance-hours** a month, about **{money(idle_cost)}** "
    "of capacity nobody uses.",
]
if breakeven is None:
    bullets.append(
        f"Auto Scaling stays cheaper even if Very high demand takes up to {shares_to_test[-1]:.0f}% of the month."
    )
else:
    bullets.append(
        f"Auto Scaling stops being cheaper once Very high demand reaches about **{breakeven:.1f}%** of the month."
    )

if res["fixed_under_capacity_pct"] > 0:
    bullets.insert(0,
        f"The fixed fleet of {int(fixed_count)} is **under capacity for {res['fixed_under_capacity_pct']:.1f}%** "
        "of the month. It only looks cheap because it cannot serve peak demand.")
    insights("Recommendation: resize the fixed fleet before comparing", bullets, "warning")
elif res["savings_monthly"] > 0:
    insights(f"Recommendation: use Auto Scaling, saving {money(res['savings_annual'])} a year", bullets, "success")
else:
    insights("Recommendation: keep the fixed fleet", bullets, "info")

if (table["Auto scaling status"] == "Capped at max").any():
    st.warning("The Auto Scaling maximum is lower than the instances required at some levels.",
               icon=":material/warning:")

tab1, tab2, tab3, tab4 = st.tabs(
    [":material/show_chart: A week of demand", ":material/bar_chart: Cost by workload level",
     ":material/tune: Sizing strategies", ":material/campaign: Promotion sensitivity"]
)

# ---------------- Tab 1: week ----------------
with tab1:
    st.caption(
        "An illustrative week that matches the share of time at each workload level. "
        "The gap between the fixed line and the Auto Scaling steps is capacity you pay for but do not use."
    )
    fig = go.Figure()
    fig.add_scatter(x=week["Hour"], y=week["Auto scaling running"], name="Auto Scaling running",
                    line=dict(color=COLORS["good"], width=2.5, shape="hv"), fill="tozeroy",
                    fillcolor="rgba(84,162,75,0.22)")
    fig.add_scatter(x=week["Hour"], y=week["Fixed running"], name="Fixed fleet (red area = idle capacity)",
                    line=dict(color=COLORS["bad"], width=2, dash="dash", shape="hv"),
                    fill="tonexty", fillcolor="rgba(228,87,86,0.18)")
    fig.add_scatter(x=week["Hour"], y=week["Instances required"], name="Instances required",
                    line=dict(color=COLORS["primary"], width=1.5, shape="hv"),
                    customdata=week[["Time", "Workload level"]],
                    hovertemplate="%{customdata[0]}: %{y} required (%{customdata[1]})<extra></extra>")
    fig.update_xaxes(tickvals=list(range(0, 168, 24)),
                     ticktext=["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"])
    fig.update_layout(title="Instances running hour by hour", hovermode="x")
    chart(style(fig, height=420, y_title="Instances"))

# ---------------- Tab 2: levels ----------------
with tab2:
    left, right = st.columns(2)
    with left:
        fig = go.Figure()
        fig.add_bar(x=table["Workload level"], y=table["Fixed EC2 cost"], name="Fixed",
                    marker_color=COLORS["bad"], text=[money(v, 0) for v in table["Fixed EC2 cost"]])
        fig.add_bar(x=table["Workload level"], y=table["Auto scaling EC2 cost"], name="Auto Scaling",
                    marker_color=COLORS["good"], text=[money(v, 0) for v in table["Auto scaling EC2 cost"]])
        fig.update_layout(barmode="group", title="Monthly EC2 cost by workload level")
        chart(style(fig, height=380, y_title="USD per month"))
    with right:
        fig = go.Figure(go.Pie(
            labels=table["Workload level"], values=table["Share of month (%)"], hole=0.55, sort=False,
            marker=dict(colors=[COLORS["teal"], COLORS["primary"], COLORS["secondary"], COLORS["bad"]]),
            textinfo="label+percent",
        ))
        fig.update_layout(title="Share of the month at each level")
        chart(style(fig, height=380, legend=False))

    fig = go.Figure(go.Waterfall(
        x=["Fixed EC2", "Low", "Medium", "High", "Very high", "Auto Scaling EC2"],
        measure=["absolute", "relative", "relative", "relative", "relative", "total"],
        y=[table["Fixed EC2 cost"].sum()]
          + list(table["Auto scaling EC2 cost"] - table["Fixed EC2 cost"])
          + [0],
        decreasing=dict(marker_color=COLORS["good"]),
        increasing=dict(marker_color=COLORS["bad"]),
        totals=dict(marker_color=COLORS["primary"]),
        texttemplate="$%{y:,.0f}", textposition="outside",
    ))
    fig.update_layout(title="Where the savings come from (EC2 only, per workload level)")
    chart(style(fig, height=380, y_title="USD per month", legend=False))
    st.caption(
        f"Load balancer cost is the same for both approaches: **{money(res['alb_monthly'])}** per month "
        f"(${book.alb_hourly}/hour plus {lcu} average LCUs at ${book.alb_lcu_hourly}/LCU-hour; "
        f"{source_label(book, 'alb:hour', 'alb:lcu')})."
    )
    st.dataframe(table, width="stretch", hide_index=True, column_config={
        "Fixed EC2 cost": st.column_config.NumberColumn(format="$%.2f"),
        "Auto scaling EC2 cost": st.column_config.NumberColumn(format="$%.2f"),
    })

# ---------------- Tab 3: strategies ----------------
with tab3:
    st.caption(
        "Common ways to size a fixed fleet. A fleet sized below peak is cheaper but is under capacity "
        "for part of the month. Only the peak-sized fleet is a fair comparison for availability."
    )
    fig = go.Figure()
    fig.add_bar(y=strategies["Fixed strategy"], x=strategies["Fixed monthly cost"], name="Fixed",
                orientation="h", marker_color=COLORS["bad"],
                text=[f"{money(c, 0)} · {u:.0f}% under capacity" for c, u in
                      zip(strategies["Fixed monthly cost"], strategies["Time under capacity (%)"])],
                textposition="auto")
    fig.add_bar(y=strategies["Fixed strategy"], x=strategies["Auto scaling monthly cost"], name="Auto Scaling",
                orientation="h", marker_color=COLORS["good"],
                text=[money(c, 0) for c in strategies["Auto scaling monthly cost"]], textposition="auto")
    fig.update_layout(barmode="group", title="Fixed sizing strategies vs Auto Scaling", hovermode="y unified")
    chart(style(fig, height=340, x_title="USD per month"))
    st.dataframe(strategies, width="stretch", hide_index=True, column_config={
        c: st.column_config.NumberColumn(format="$%.2f")
        for c in ["Fixed monthly cost", "Auto scaling monthly cost", "Savings with auto scaling"]
    })

# ---------------- Tab 4: sensitivity ----------------
with tab4:
    st.caption("What if promotions make Very high demand more common? Other levels shrink proportionally.")
    fig = go.Figure()
    fig.add_scatter(x=sweep["Very high share (%)"], y=sweep["Fixed"], name="Fixed",
                    line=dict(color=COLORS["bad"], width=3))
    fig.add_scatter(x=sweep["Very high share (%)"], y=sweep["Auto scaling"], name="Auto Scaling",
                    line=dict(color=COLORS["good"], width=3), fill="tonexty",
                    fillcolor="rgba(84,162,75,0.15)")
    fig.add_vline(x=share["Very high"], line_dash="dot", line_color=COLORS["muted"],
                  annotation_text="current", annotation_position="top left")
    if breakeven is not None:
        fig.add_vline(x=breakeven, line_dash="dash", line_color=COLORS["secondary"],
                      annotation_text=f"break-even ≈ {breakeven:.1f}%", annotation_position="top right")
    fig.update_layout(title="Monthly cost as Very high demand grows")
    chart(style(fig, height=400, y_title="USD per month", x_title="Share of month at Very high (%)"))

# ---------------- Export, pricing and assumptions ----------------
st.download_button(
    "Download scaling analysis (CSV)",
    table.to_csv(index=False).encode("utf-8"),
    file_name="scaling_analysis.csv",
    mime="text/csv",
    icon=":material/download:",
)

pricing_sources(book, PRICE_PREFIXES)

with st.expander("Assumptions and exclusions"):
    st.markdown(
        f"""
- **Pricing source:** EC2 from {source_label(book, f'ec2:{instance_type}')}; load balancer from {source_label(book, 'alb:hour', 'alb:lcu')}.
- **Region:** {book.region}
- **Pricing model:** On-Demand for both approaches ({instance_type} at ${book.ec2_hourly[instance_type]}/hour).
- **Billing period:** one month of 730 hours.
- **Fixed infrastructure:** {int(fixed_count)} instances running all month.
- **Auto Scaling:** instances follow demand between {int(min_inst)} and {int(max_inst)}; a {overhead}% overhead is added for warm-up and cooldown.
- **Workload profile:** the share of the month at each level is an assumption you can change above. Instances required per level come from the assignment example.
- **Weekly chart:** illustrative only. Hours are assigned to levels by a fixed daily and weekly pattern so the time at each level matches the profile; costs use the monthly shares, not this chart.
- **Load balancer:** same cost in both cases, so it does not change the savings.
- **Excluded:** taxes, data transfer, storage, database, Spot or Reserved pricing, launch template costs, and any application performance impact.
- Savings are hypothetical until performance and availability are tested.
"""
    )
