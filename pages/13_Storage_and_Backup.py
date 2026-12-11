import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from common.banners import data_source_notice
from common.floci_pricing import DOCUMENTED_SOURCE, FLOCI_SOURCE
from common.pricing_panel import (
    price_book_with_refresh,
    pricing_sources,
    pricing_status,
    source_label,
)
from common.ui import COLORS, SEQUENCE, chart, insights, kpi_row, money, page_header, style
from logic import storage

st.set_page_config(page_title="Storage and Backup", layout="wide")
page_header(
    "Storage and Backup",
    "Module 13",
    "Put each dataset in the right S3 class, automate tiering, and right-size backup retention.",
)
data_source_notice("simulated")

PRICE_PREFIXES = ("s3:", "backup:")
book = price_book_with_refresh()
pricing_status(book, PRICE_PREFIXES)
S3_CLASSES = book.s3_classes
CLASS_COLORS = dict(zip(S3_CLASSES, [COLORS["primary"], COLORS["teal"], COLORS["accent"],
                                     COLORS["secondary"], COLORS["muted"]]))
MONEY = st.column_config.NumberColumn(format="$%.2f")

# ---------------- Dataset input ----------------
with st.expander("Edit the storage dataset", expanded=False, icon=":material/edit:"):
    st.caption("Edit sizes, access patterns and the class each category is stored in today.")
    base = pd.DataFrame(
        [(n, gb, p, "Standard") for n, gb, p in storage.DEFAULT_DATASET],
        columns=["Category", "Size (GB)", "Access pattern", "Current class"],
    )
    data = st.data_editor(
        base,
        num_rows="fixed",
        width="stretch",
        key="storage_editor",
        column_config={
            "Access pattern": st.column_config.SelectboxColumn(options=list(storage.RETRIEVED_FRACTION)),
            "Current class": st.column_config.SelectboxColumn(options=list(S3_CLASSES)),
        },
    )
data["Size (GB)"] = pd.to_numeric(data["Size (GB)"], errors="coerce").fillna(0)
analysis = storage.analyze(data, book)

current_total = analysis["Current monthly cost"].sum()
optimized_total = analysis["Recommended monthly cost"].sum()
savings = current_total - optimized_total
reduction = savings / current_total * 100 if current_total else 0

# ---------------- KPIs ----------------
kpi_row([
    ("Total storage", f"{analysis['Size (GB)'].sum():,.0f} GB", f"{len(analysis)} categories", None, "off"),
    ("Current monthly cost", money(current_total), f"{money(current_total * 12)} a year", None, "off"),
    ("Optimized monthly cost", money(optimized_total), f"-{reduction:.1f}%", None, "inverse"),
    ("Annual savings", money(savings * 12), None, "From moving each category to its recommended class"),
])

moves = analysis[analysis["Recommended class"] != analysis["Current class"]]
slow = analysis[analysis["Retrieval time"] != "Immediate"]
bullets = [
    f"Moving **{len(moves)} of {len(analysis)}** categories to cheaper classes cuts storage cost by "
    f"**{reduction:.0f}%** ({money(savings)} a month).",
]
if not moves.empty:
    top = moves.sort_values("Monthly savings", ascending=False).iloc[0]
    bullets.append(
        f"Biggest win: **{top['Category']}** from {top['Current class']} to **{top['Recommended class']}**, "
        f"saving {money(top['Monthly savings'])} a month."
    )
if not slow.empty:
    bullets.append(
        "Check retrieval time first: " + ", ".join(
            f"{r['Category']} ({r['Retrieval time'].lower()})" for _, r in slow.iterrows()
        ) + "."
    )
insights("Key findings", bullets, "success" if savings > 0 else "info")

tab1, tab2, tab3, tab4 = st.tabs(
    [":material/database: Storage analysis", ":material/swap_horiz: Class optimization",
     ":material/timeline: Lifecycle policy", ":material/backup: Backup retention"]
)

# ======================= Tab 1: current storage =======================
with tab1:
    left, right = st.columns(2)
    with left:
        fig = go.Figure(go.Pie(
            labels=analysis["Category"], values=analysis["Size (GB)"], hole=0.55,
            marker=dict(colors=SEQUENCE), textinfo="label+percent", sort=False,
        ))
        fig.update_layout(title="Data stored by category", annotations=[dict(
            text=f"{analysis['Size (GB)'].sum():,.0f} GB", x=0.5, y=0.5, showarrow=False, font_size=18)])
        chart(style(fig, height=380, legend=False))
    with right:
        pattern_order = {"Frequent": 0, "Periodic": 1, "Infrequent": 2, "Rare": 3}
        by_pattern = analysis.assign(o=analysis["Access pattern"].map(pattern_order)).sort_values("o")
        fig = go.Figure(go.Bar(
            x=by_pattern["Current monthly cost"], y=by_pattern["Category"], orientation="h",
            marker_color=COLORS["primary"], text=[money(v) for v in by_pattern["Current monthly cost"]],
            customdata=by_pattern["Access pattern"],
            hovertemplate="%{y} (%{customdata}): $%{x:,.2f}<extra></extra>",
        ))
        fig.update_layout(title="Current monthly cost by category", hovermode="y")
        fig.update_yaxes(autorange="reversed")
        chart(style(fig, height=380, x_title="USD per month", legend=False))

    ladder = pd.DataFrame([
        {
            "Class": name,
            "Storage (USD/GB-month)": p["storage"],
            "Retrieval (USD/GB)": p["retrieval"],
            "Retrieval time": p["retrieval_time"],
            "Source": book.lines[f"s3:storage:{name}"].source,
        }
        for name, p in S3_CLASSES.items()
    ])
    fig = go.Figure(go.Bar(
        x=ladder["Class"], y=ladder["Storage (USD/GB-month)"],
        marker_color=[COLORS["good"] if s == FLOCI_SOURCE else COLORS["muted"] for s in ladder["Source"]],
        text=[f"${v:.5f}".rstrip("0") for v in ladder["Storage (USD/GB-month)"]], textposition="outside",
        customdata=ladder[["Retrieval (USD/GB)", "Retrieval time", "Source"]],
        hovertemplate="%{x}<br>Storage $%{y}/GB-month<br>Retrieval $%{customdata[0]}/GB"
                      "<br>%{customdata[1]}<br>%{customdata[2]}<extra></extra>",
    ))
    fig.update_layout(title="Storage price per GB-month (green = Floci Pricing API, grey = documented)",
                      hovermode="x")
    chart(style(fig, height=340, y_title="USD per GB-month", legend=False))
    st.dataframe(ladder, width="stretch", hide_index=True)

# ======================= Tab 2: class optimization =======================
with tab2:
    st.caption(
        "For each category the cheapest class is chosen from the classes that suit its access "
        "pattern. Frequently used data stays in Standard."
    )
    fig = go.Figure()
    fig.add_bar(x=analysis["Category"], y=analysis["Current monthly cost"], name="Current",
                marker_color=COLORS["bad"], text=[money(v) for v in analysis["Current monthly cost"]])
    fig.add_bar(x=analysis["Category"], y=analysis["Recommended monthly cost"], name="Recommended",
                marker_color=COLORS["good"], text=analysis["Recommended class"],
                customdata=analysis["Recommended monthly cost"],
                hovertemplate="%{text}: $%{customdata:,.2f}<extra></extra>")
    fig.update_layout(barmode="group", title="Current vs recommended monthly cost")
    chart(style(fig, height=400, y_title="USD per month"))

    st.dataframe(analysis, width="stretch", hide_index=True, column_config={
        "Current monthly cost": MONEY, "Recommended monthly cost": MONEY, "Monthly savings": MONEY,
    })
    st.download_button(
        "Download storage analysis (CSV)",
        analysis.to_csv(index=False).encode("utf-8"),
        file_name="storage_analysis.csv",
        mime="text/csv",
        icon=":material/download:",
    )

# ======================= Tab 3: lifecycle =======================
with tab3:
    st.caption("A growing bucket: keep everything in Standard, or move older data to cheaper classes?")
    c1, c2, c3 = st.columns(3)
    with c1:
        ingest = st.number_input("New data per month (GB)", 1.0, 100000.0, 100.0, 10.0)
        months = st.slider("Months to simulate", 3, 36, 12)
    with c2:
        ia_days = st.number_input("Move to Standard-IA after (days)", 0, 365, 30, 30)
        archive_days = st.number_input("Move to archive class after (days)", 30, 730, 90, 30)
    with c3:
        archive_class = st.selectbox(
            "Archive class",
            ["Glacier Instant Retrieval", "Glacier Flexible Retrieval", "Deep Archive"],
            index=1,
        )
        use_expiry = st.checkbox("Delete data after a set age", value=False)
        expire_days = st.number_input("Delete after (days)", 30, 3650, 365, 30) if use_expiry else None
    read_pct = st.slider("Share of archived data read back each month (%)", 0.0, 20.0, 2.0, 0.5)

    if archive_days < ia_days:
        st.error("The archive transition must come after the Standard-IA transition.")
    else:
        life = storage.lifecycle_simulation(
            float(ingest), int(months), int(ia_days), int(archive_days),
            archive_class, int(expire_days) if expire_days else None, float(read_pct),
            prices=book,
        )
        cum_no = life["No policy cost"].cumsum()
        cum_with = life["With policy cost"].cumsum()
        last = life.iloc[-1]
        kpi_row([
            (f"Month {months}: no policy", money(last["No policy cost"])),
            (f"Month {months}: with policy", money(last["With policy cost"]),
             f"-{last['Monthly savings'] / last['No policy cost'] * 100 if last['No policy cost'] else 0:.0f}%",
             None, "inverse"),
            (f"Total saved over {months} months", money(cum_no.iloc[-1] - cum_with.iloc[-1])),
        ])

        left, right = st.columns(2)
        with left:
            fig = go.Figure()
            for col, color in [("Standard (GB)", CLASS_COLORS["Standard"]),
                               ("Standard-IA (GB)", CLASS_COLORS["Standard-IA"]),
                               ("Archive (GB)", CLASS_COLORS[archive_class])]:
                fig.add_scatter(x=life["Month"], y=life[col], name=col.replace(" (GB)", "").replace(
                    "Archive", archive_class), stackgroup="tiers", line=dict(color=color, width=0.5))
            fig.add_scatter(x=life["Month"], y=life["No policy (GB)"], name="Without policy (all Standard)",
                            line=dict(color=COLORS["bad"], dash="dash", width=2))
            fig.update_layout(title="Data by storage tier with the policy")
            chart(style(fig, height=380, y_title="GB", x_title="Month"))
        with right:
            fig = go.Figure()
            fig.add_scatter(x=life["Month"], y=cum_no, name="No policy", line=dict(color=COLORS["bad"], width=3))
            fig.add_scatter(x=life["Month"], y=cum_with, name="With policy", fill="tonexty",
                            fillcolor="rgba(84,162,75,0.18)", line=dict(color=COLORS["good"], width=3))
            fig.update_layout(title="Cumulative storage spend (green area = savings)")
            chart(style(fig, height=380, y_title="USD", x_title="Month"))

        with st.expander("Monthly detail"):
            st.dataframe(life, width="stretch", hide_index=True, column_config={
                "No policy cost": MONEY, "With policy cost": MONEY, "Monthly savings": MONEY,
            })
        st.download_button(
            "Download lifecycle simulation (CSV)",
            life.to_csv(index=False).encode("utf-8"),
            file_name="lifecycle_simulation.csv",
            mime="text/csv",
            icon=":material/download:",
        )

# ======================= Tab 4: backup retention =======================
with tab4:
    st.caption("How the retention period changes backup storage and cost.")
    c1, c2 = st.columns(2)
    with c1:
        backup_gb = st.number_input("Protected data (GB)", 1.0, 100000.0, 400.0, 50.0)
        change_pct = st.slider("Daily data change (%)", 0.1, 20.0, 3.0, 0.1)
    with c2:
        current_ret = st.selectbox("Current retention (days)", [7, 14, 30, 60, 90, 180, 365], index=4)
        use_cold = st.checkbox("Move older backups to cold storage", value=False)
        cold_days = st.number_input("Move to cold storage after (days)", 1, 365, 30, 1) if use_cold else None

    options = [7, 14, 30, 60, 90, 180, 365]
    ret = storage.backup_retention(
        float(backup_gb), float(change_pct), options, int(current_ret),
        int(cold_days) if cold_days else None,
        prices=book,
    )
    current_row = ret[ret["Retention (days)"] == current_ret].iloc[0]
    row30 = ret[ret["Retention (days)"] == 30].iloc[0]
    kpi_row([
        ("Current backup cost (monthly)", money(current_row["Monthly cost"]), f"{current_ret}-day retention",
         None, "off"),
        ("Stored backup data", f"{current_row['Warm storage (GB)'] + current_row['Cold storage (GB)']:,.0f} GB"),
        ("If retention were 30 days", money(row30["Monthly cost"]),
         f"{money(row30['Savings vs current'])} a month saved" if row30["Savings vs current"] > 0 else None),
    ])

    x = [f"{d} days" for d in ret["Retention (days)"]]
    fig = go.Figure()
    fig.add_bar(x=x, y=ret["Warm storage (GB)"], name="Warm storage (GB)", marker_color=COLORS["secondary"],
                opacity=0.8)
    fig.add_bar(x=x, y=ret["Cold storage (GB)"], name="Cold storage (GB)", marker_color=COLORS["teal"],
                opacity=0.8)
    fig.add_scatter(x=x, y=ret["Monthly cost"], name="Monthly cost (USD)", yaxis="y2",
                    mode="lines+markers+text", line=dict(color=COLORS["primary"], width=3),
                    text=[money(v, 0) for v in ret["Monthly cost"]], textposition="top center")
    fig.add_annotation(x=f"{current_ret} days", y=current_row["Monthly cost"], yref="y2", text="current",
                       showarrow=True, arrowhead=2, ay=-45)
    fig.update_layout(
        barmode="stack", title="Backup storage and cost by retention period",
        xaxis=dict(type="category", title="Retention period"),
        yaxis=dict(title="GB stored"),
        yaxis2=dict(overlaying="y", side="right", title="USD per month", tickprefix="$", tickformat=",.0f",
                    showgrid=False, rangemode="tozero"),
    )
    chart(style(fig, height=420))
    st.dataframe(ret, width="stretch", hide_index=True, column_config={
        "Monthly cost": MONEY, "Savings vs current": MONEY,
    })
    st.warning(
        "Retention periods are often set by compliance or recovery requirements. "
        "Shorter retention lowers cost but reduces how far back you can restore.",
        icon=":material/policy:",
    )
    st.download_button(
        "Download backup retention analysis (CSV)",
        ret.to_csv(index=False).encode("utf-8"),
        file_name="backup_retention.csv",
        mime="text/csv",
        icon=":material/download:",
    )

# ======================= Pricing and assumptions =======================
pricing_sources(book, PRICE_PREFIXES)

s3_from_floci = [n for n in S3_CLASSES if book.from_floci(f"s3:storage:{n}")]
with st.expander("Assumptions and exclusions"):
    st.markdown(
        f"""
- **Pricing source:** S3 storage prices from {FLOCI_SOURCE} for {', '.join(s3_from_floci) or 'no classes'}; other S3 classes, retrieval fees and AWS Backup use {DOCUMENTED_SOURCE.lower()}s where Floci has no matching product (see 'Pricing sources').
- **Region:** {book.region}
- **Pricing model:** S3 On-Demand storage and retrieval prices; AWS Backup warm storage ${book.backup_warm_per_gb}/GB-month and cold storage ${book.backup_cold_per_gb}/GB-month ({source_label(book, 'backup:warm', 'backup:cold')}).
- **Billing period:** one month.
- **Usage:** the dataset is the assignment example and is simulated, not read from S3. The share of data read back each month is assumed: Frequent 100%, Periodic 20%, Infrequent 5%, Rare 1%.
- **Allowed classes:** Frequent data stays in Standard; Periodic can use Standard-IA; Infrequent can also use Glacier Instant Retrieval; Rare data can use all classes.
- **Lifecycle:** each month's batch of data is treated as 30 days older than the next batch.
- **Backups:** incremental-forever model, one full copy plus the changed data for each retained day.
- **Excluded:** lifecycle transition request fees, minimum storage duration charges, early deletion fees, request charges, data transfer, cross-region copies, taxes and discounts.
- Savings are estimates and must be checked against retrieval time and compliance needs before any change.
"""
    )
