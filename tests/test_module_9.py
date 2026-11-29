
import pytest

from unittest.mock import Mock
from logic import budget_management as bm


@pytest.mark.parametrize(
    "spending, expected_status",
    [
        (0, "Within Budget"),
        (300, "Within Budget"),
        (499, "Within Budget"),
        (500, "Normal"),
        (799, "Normal"),
        (800, "Warning"),
        (999, "Warning"),
        (1000, "Reached"),
        (1200, "Exceeded"),
    ],
)
def test_budget_thresholds(spending, expected_status):
    result = bm.calculate_budget_status(1000, spending)
    assert result["status"] == expected_status


def test_budget_calculations():
    result = bm.calculate_budget_status(1000, 800)

    assert result["utilization_percent"] == 80
    assert result["remaining_budget"] == 200
    assert result["overspending"] == 0


def test_overspending():
    result = bm.calculate_budget_status(1000, 1200)

    assert result["remaining_budget"] == -200
    assert result["overspending"] == 200


@pytest.mark.parametrize("amount", [0, -100, float("inf"), float("nan")])
def test_invalid_budget(amount):
    with pytest.raises(ValueError):
        bm.calculate_budget_status(amount, 100)


@pytest.mark.parametrize("spending", [-100, float("inf"), float("nan")])
def test_invalid_spending(spending):
    with pytest.raises(ValueError):
        bm.calculate_budget_status(1000, spending)


@pytest.fixture
def sample_budget():
    return {
        "BudgetName": "Development",
        "BudgetLimit": {
            "Amount": "1000",
            "Unit": "USD",
        },
        "TimeUnit": "MONTHLY",
        "CalculatedSpend": {
            "ActualSpend": {
                "Amount": "200",
                "Unit": "USD",
            }
        },
    }


def test_simulated_spending(sample_budget):
    result = bm.summarize_budget(sample_budget, 800)

    assert result["spending"] == 800
    assert result["status"] == "Warning"
    assert result["spending_source"] == "Simulated spending"


def test_floci_spending(sample_budget):
    result = bm.summarize_budget(sample_budget)

    assert result["spending"] == 200
    assert result["spending_source"] == "Floci reported spending"


def test_missing_spending(sample_budget):
    del sample_budget["CalculatedSpend"]

    with pytest.raises(ValueError):
        bm.summarize_budget(sample_budget)


def test_create_budget(monkeypatch):
    mock_client = Mock()
    monkeypatch.setattr(bm, "client", lambda service: mock_client)

    bm.create_budget("Development", 1000)

    mock_client.create_budget.assert_called_once()

    args = mock_client.create_budget.call_args.kwargs

    assert args["Budget"]["BudgetName"] == "Development"
    assert args["Budget"]["BudgetLimit"]["Amount"] == "1000"


def test_list_budgets(monkeypatch, sample_budget):
    mock_client = Mock()
    mock_client.describe_budgets.return_value = {
        "Budgets": [sample_budget]
    }

    monkeypatch.setattr(bm, "client", lambda service: mock_client)

    assert bm.list_budgets() == [sample_budget]


def test_update_budget(monkeypatch):
    mock_client = Mock()
    monkeypatch.setattr(bm, "client", lambda service: mock_client)

    bm.update_budget("Development", 1500)

    args = mock_client.update_budget.call_args.kwargs

    assert args["NewBudget"]["BudgetLimit"]["Amount"] == "1500"


def test_delete_budget(monkeypatch):
    mock_client = Mock()
    monkeypatch.setattr(bm, "client", lambda service: mock_client)

    bm.delete_budget("Development")

    mock_client.delete_budget.assert_called_once_with(
        AccountId=bm.ACCOUNT_ID,
        BudgetName="Development",
    )


def test_default_department_budgets(monkeypatch):
    monkeypatch.setattr(bm, "list_budgets", lambda: [])

    mock_create = Mock()
    monkeypatch.setattr(bm, "create_budget", mock_create)

    created = bm.initialize_department_budgets()

    assert len(created) == 5
    assert mock_create.call_count == 5


def test_existing_departments_not_duplicated(monkeypatch):
    existing = [
        {"BudgetName": name}
        for name in bm.DEPARTMENT_BUDGETS
    ]

    monkeypatch.setattr(bm, "list_budgets", lambda: existing)

    mock_create = Mock()
    monkeypatch.setattr(bm, "create_budget", mock_create)

    assert bm.initialize_department_budgets() == []
    mock_create.assert_not_called()
