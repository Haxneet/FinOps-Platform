
"""Budget management and utilization calculations for Module 9."""

import math

from common.floci import client
from common.data import DEPARTMENT_BUDGETS

ACCOUNT_ID = "000000000000"


def create_budget(name: str, amount: float) -> dict:
    """Create a monthly cost budget in Floci."""

    name = name.strip()

    if not name:
        raise ValueError("Budget name is required.")

    if not math.isfinite(amount) or amount <= 0:
        raise ValueError("Budget amount must be positive.")

    return client("budgets").create_budget(
        AccountId=ACCOUNT_ID,
        Budget={
            "BudgetName": name,
            "BudgetLimit": {
                "Amount": str(amount),
                "Unit": "USD",
            },
            "TimeUnit": "MONTHLY",
            "BudgetType": "COST",
        },
    )


def list_budgets() -> list:
    """Retrieve all budgets stored in Floci."""

    budgets = []
    params = {"AccountId": ACCOUNT_ID}
    budgets_client = client("budgets")

    while True:
        response = budgets_client.describe_budgets(**params)

        budgets.extend(response.get("Budgets", []))

        token = response.get("NextToken")

        if not token:
            break

        params["NextToken"] = token

    return budgets


def get_budget(name: str) -> dict:
    """Retrieve an individual budget."""

    response = client("budgets").describe_budget(
        AccountId=ACCOUNT_ID,
        BudgetName=name,
    )

    return response["Budget"]


def delete_budget(name: str) -> dict:
    """Delete a budget from Floci."""

    return client("budgets").delete_budget(
        AccountId=ACCOUNT_ID,
        BudgetName=name,
    )


def update_budget(name: str, amount: float) -> dict:
    """Update an existing monthly budget limit."""

    if not math.isfinite(amount) or amount <= 0:
        raise ValueError("Budget amount must be positive.")

    return client("budgets").update_budget(
        AccountId=ACCOUNT_ID,
        NewBudget={
            "BudgetName": name,
            "BudgetLimit": {
                "Amount": str(amount),
                "Unit": "USD",
            },
            "TimeUnit": "MONTHLY",
            "BudgetType": "COST",
        },
    )


def initialize_department_budgets() -> list:
    """Create default departmental budgets if missing."""

    existing_names = {
        budget["BudgetName"]
        for budget in list_budgets()
    }

    created = []

    for department, amount in DEPARTMENT_BUDGETS.items():
        if department not in existing_names:
            create_budget(department, amount)
            created.append(department)

    return created


def calculate_budget_status(
    budget_amount: float,
    spending: float,
) -> dict:
    """Calculate budget utilization and threshold status."""

    if not math.isfinite(budget_amount) or budget_amount <= 0:
        raise ValueError("Budget must be positive.")

    if not math.isfinite(spending) or spending < 0:
        raise ValueError("Spending cannot be negative or invalid.")

    utilization = spending / budget_amount * 100
    remaining = budget_amount - spending

    if utilization > 100:
        status = "Exceeded"
    elif utilization >= 100:
        status = "Reached"
    elif utilization >= 80:
        status = "Warning"
    elif utilization >= 50:
        status = "Normal"
    else:
        status = "Within Budget"

    return {
        "budget_amount": budget_amount,
        "spending": spending,
        "remaining_budget": remaining,
        "utilization_percent": utilization,
        "overspending": max(0, spending - budget_amount),
        "status": status,
    }


def summarize_budget(
    budget: dict,
    simulated_spending: float | None = None,
) -> dict:
    """Summarize a Floci budget using reported or simulated spend."""

    amount = float(budget["BudgetLimit"]["Amount"])

    if simulated_spending is not None:
        spending = simulated_spending
        source = "Simulated spending"
    else:
        actual_spend = budget.get(
            "CalculatedSpend", {}
        ).get("ActualSpend", {})

        if "Amount" not in actual_spend:
            raise ValueError("Floci spending data is unavailable.")

        spending = float(actual_spend["Amount"])
        source = "Floci reported spending"

    result = calculate_budget_status(amount, spending)

    result.update({
        "budget_name": budget["BudgetName"],
        "currency": budget["BudgetLimit"]["Unit"],
        "time_unit": budget["TimeUnit"],
        "budget_source": "Floci Budgets API",
        "spending_source": source,
    })

    return result
