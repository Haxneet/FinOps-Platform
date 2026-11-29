
import streamlit as st
import pandas as pd
import plotly.express as px

from botocore.exceptions import BotoCoreError, ClientError

from common.banners import data_source_notice
from logic.budget_management import (
    create_budget,
    list_budgets,
    update_budget,
    delete_budget,
    initialize_department_budgets,
    summarize_budget,
)

st.set_page_config(
    page_title="Budget Management",
    layout="wide",
)

st.title("Cloud Budget Management")
st.caption("Module 9 | Owner: Bhawan")

st.write(
    "Create monthly cloud budgets, monitor spending "
    "and identify potential budget overruns."
)

st.caption("Budget storage: Floci Budgets API | Currency: USD")

# Load budgets
try:
    budgets = list_budgets()
except (BotoCoreError, ClientError) as error:
    st.error(f"Unable to connect to Floci: {error}")
    st.stop()

# Initialize departmental budgets
if st.button("Initialize Default Department Budgets"):
    try:
        created = initialize_department_budgets()
        if created:
            st.success(f"Created {len(created)} departmental budgets.")
        else:
            st.info("All default departmental budgets already exist.")
        budgets = list_budgets()
    except (BotoCoreError, ClientError, ValueError) as error:
        st.error(str(error))

# Budget creation
st.subheader("1. Create Monthly Budget")

with st.form("create_budget_form"):
    col1, col2 = st.columns(2)

    with col1:
        budget_name = st.text_input("Budget or department name")

    with col2:
        budget_amount = st.number_input(
            "Monthly budget (USD)",
            min_value=0.01,
            value=1000.0,
            step=100.0,
        )

    submitted = st.form_submit_button(
        "Create Budget",
        type="primary",
    )

    if submitted:
        try:
            if budget_name.strip() in [
                b["BudgetName"] for b in budgets
            ]:
                raise ValueError("A budget with this name already exists.")

            create_budget(budget_name, budget_amount)
            st.success("Budget created successfully.")
            budgets = list_budgets()

        except (BotoCoreError, ClientError, ValueError) as error:
            st.error(str(error))

if not budgets:
    st.info("Create a budget or initialize the default departments.")
    st.stop()

# Edit and delete budgets
st.divider()
st.subheader("2. Manage Existing Budgets")

budget_map = {
    budget["BudgetName"]: budget
    for budget in budgets
}

selected_name = st.selectbox(
    "Select budget to manage",
    list(budget_map.keys()),
)

selected_budget = budget_map[selected_name]

col1, col2 = st.columns(2)

with col1:
    with st.form(f"update_budget_{selected_name}"):
        new_amount = st.number_input(
            "Updated monthly budget (USD)",
            min_value=0.01,
            value=float(
                selected_budget["BudgetLimit"]["Amount"]
            ),
            step=100.0,
        )

        if st.form_submit_button("Update Budget"):
            try:
                update_budget(selected_name, new_amount)
                st.success("Budget updated successfully.")
                budgets = list_budgets()

            except (BotoCoreError, ClientError, ValueError) as error:
                st.error(str(error))

with col2:
    with st.form(f"delete_budget_{selected_name}"):
        confirmed = st.checkbox(
            f"Confirm deletion of {selected_name}"
        )

        if st.form_submit_button("Delete Budget"):
            if not confirmed:
                st.warning("Please confirm deletion first.")
            else:
                try:
                    delete_budget(selected_name)
                    st.session_state.pop(
                        f"spending_{selected_name}", None
                    )
                    st.rerun()

                except (BotoCoreError, ClientError) as error:
                    st.error(str(error))

# Spending mode
st.divider()
st.subheader("3. Configure Spending")

spending_mode = st.radio(
    "Spending data source",
    ["Simulated spending", "Floci reported spending"],
    horizontal=True,
)

if spending_mode == "Simulated spending":
    data_source_notice("simulated")
else:
    st.info(
        "Spending is retrieved from the Floci emulator. "
        "It does not represent real AWS billing."
    )

# Default simulated spending for demonstration
default_spending = {
    "Development": 500.0,
    "E-commerce": 2400.0,
    "Analytics": 1500.0,
    "Customer Services": 960.0,
    "IT Operations": 210.0,
}

summaries = []

if spending_mode == "Simulated spending":
    with st.expander("Configure Simulated Spending", expanded=True):
        columns = st.columns(2)

        for index, budget in enumerate(budgets):
            name = budget["BudgetName"]

            with columns[index % 2]:
                spending = st.number_input(
                    f"{name} spending (USD)",
                    min_value=0.0,
                    value=default_spending.get(name, 0.0),
                    step=50.0,
                    key=f"spending_{name}",
                )

            summaries.append(
                summarize_budget(budget, spending)
            )
else:
    for budget in budgets:
        try:
            summaries.append(summarize_budget(budget))
        except (ValueError, KeyError) as error:
            st.warning(
                f"{budget['BudgetName']}: {error}"
            )

if not summaries:
    st.warning("No spending data is available.")
    st.stop()

# Organization summary
total_budget = sum(
    item["budget_amount"] for item in summaries
)

total_spending = sum(
    item["spending"] for item in summaries
)

total_remaining = total_budget - total_spending

utilization = (
    total_spending / total_budget * 100
    if total_budget > 0 else 0
)

st.divider()
st.subheader("4. Organization Budget Overview")

col1, col2, col3, col4 = st.columns(4)

col1.metric("Total Budget", f"${total_budget:,.2f}")
col2.metric("Total Spending", f"${total_spending:,.2f}")
col3.metric("Remaining Budget", f"${total_remaining:,.2f}")
col4.metric("Budget Utilization", f"{utilization:.1f}%")

st.progress(min(utilization / 100, 1.0))

st.caption(
    "Organization totals represent the sum of "
    "the displayed budgets."
)

# Budget breakdown
st.divider()
st.subheader("5. Department Budget Breakdown")

rows = []

for item in summaries:
    rows.append({
        "Department": item["budget_name"],
        "Budget ($)": item["budget_amount"],
        "Spending ($)": item["spending"],
        "Remaining ($)": item["remaining_budget"],
        "Utilization (%)": item["utilization_percent"],
        "Overspending ($)": item["overspending"],
        "Status": item["status"],
        "Spending Source": item["spending_source"],
    })

df = pd.DataFrame(rows)

st.dataframe(
    df.round(2),
    hide_index=True,
    use_container_width=True,
)

# Threshold alerts
st.subheader("6. Budget Threshold Alerts")

for item in summaries:
    name = item["budget_name"]
    percent = item["utilization_percent"]
    status = item["status"]

    message = (
        f"{name}: {percent:.1f}% utilized — {status}"
    )

    if status == "Exceeded":
        st.error(
            f"{message}. Overspending: "
            f"${item['overspending']:,.2f}"
        )

    elif status == "Reached":
        st.warning(f"{message}. No remaining budget.")

    elif status == "Warning":
        st.warning(message)

    else:
        st.success(message)

# Visualizations
st.divider()
st.subheader("7. Budget Visualization")

col1, col2 = st.columns(2)

with col1:
    comparison_chart = px.bar(
        df,
        x="Department",
        y=["Budget ($)", "Spending ($)"],
        barmode="group",
        title="Allocated Budget vs Spending",
        color_discrete_sequence=["#0068C9", "#FF8C00"],
    )

    comparison_chart.update_layout(
        yaxis_title="Amount (USD)",
        legend_title="",
    )

    st.plotly_chart(
        comparison_chart,
        use_container_width=True,
    )

with col2:
    utilization_chart = px.bar(
        df,
        x="Department",
        y="Utilization (%)",
        color="Status",
        title="Budget Utilization by Department",
        color_discrete_map={
            "Within Budget": "#22C55E",
            "Normal": "#16A34A",
            "Warning": "#F59E0B",
            "Reached": "#EA580C",
            "Exceeded": "#DC2626",
        },
    )

    utilization_chart.add_hline(
        y=50,
        line_dash="dot",
        annotation_text="50% Normal",
    )

    utilization_chart.add_hline(
        y=80,
        line_dash="dash",
        annotation_text="80% Warning",
    )

    utilization_chart.add_hline(
        y=100,
        line_dash="dash",
        line_color="red",
        annotation_text="100% Limit",
    )

    st.plotly_chart(
        utilization_chart,
        use_container_width=True,
    )

# Assumptions
st.divider()
st.subheader("8. Budget Assumptions")

st.markdown("""
- All budgets are monthly cost budgets in USD.
- Budget definitions are stored using the Floci Budgets API.
- Simulated spending is configurable and is not actual AWS billing.
- Below 50%: Within Budget.
- 50% to below 80%: Normal.
- 80% to below 100%: Warning.
- Exactly 100%: Reached.
- Above 100%: Exceeded.
- Alerts are displayed in the dashboard, not sent externally.
""")

# Export
st.download_button(
    "Download Budget Report",
    data=df.to_csv(index=False),
    file_name="budget_management_report.csv",
    mime="text/csv",
)
