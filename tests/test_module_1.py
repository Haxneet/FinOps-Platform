
"""Automated tests for Module 1 - Pricing Explorer."""

import json
import pytest

from unittest.mock import Mock
from logic import pricing_explorer as pe


@pytest.fixture
def sample_product():
    return {
        "serviceCode": "AmazonEC2",
        "product": {
            "sku": "TEST-EC2",
            "productFamily": "Compute Instance",
            "attributes": {
                "instanceType": "t3.micro",
                "regionCode": "us-east-1",
                "operatingSystem": "Linux",
            },
        },
        "terms": {
            "OnDemand": {
                "term": {
                    "priceDimensions": {
                        "dimension": {
                            "unit": "Hrs",
                            "beginRange": "0",
                            "endRange": "Inf",
                            "pricePerUnit": {"USD": "0.0104"},
                        }
                    }
                }
            }
        },
    }


@pytest.fixture
def temporary_storage(tmp_path, monkeypatch):
    monkeypatch.setattr(
        pe, "PRICING_FILE", tmp_path / "pricing_catalog.json"
    )


# ---- Pricing API ----

def test_available_services(monkeypatch):
    services = [{"ServiceCode": "AmazonEC2"}]
    mock_client = Mock()
    mock_client.get_paginator.return_value.paginate.return_value = [
        {"Services": services}
    ]
    monkeypatch.setattr(pe, "client", lambda service: mock_client)

    assert pe.get_available_services() == services


def test_service_attributes(monkeypatch):
    monkeypatch.setattr(pe, "get_available_services", lambda: [
        {
            "ServiceCode": "AmazonEC2",
            "AttributeNames": ["instanceType", "location"],
        }
    ])

    assert pe.get_service_attributes("AmazonEC2") == [
        "instanceType", "location"
    ]


def test_attribute_values(monkeypatch):
    mock_client = Mock()
    mock_client.get_paginator.return_value.paginate.return_value = [
        {"AttributeValues": [{"Value": "t3.micro"}]}
    ]
    monkeypatch.setattr(pe, "client", lambda service: mock_client)

    assert pe.get_attribute_values("AmazonEC2", "instanceType") == [
        "t3.micro"
    ]


def test_filtered_products(monkeypatch, sample_product):
    mock_client = Mock()
    paginator = mock_client.get_paginator.return_value
    paginator.paginate.return_value = [
        {"PriceList": [json.dumps(sample_product)]}
    ]
    monkeypatch.setattr(pe, "client", lambda service: mock_client)

    assert pe.get_products("AmazonEC2", {
        "instanceType": "t3.micro"
    }) == [sample_product]

    paginator.paginate.assert_called_once_with(
        ServiceCode="AmazonEC2",
        Filters=[
            {"Type": "TERM_MATCH", "Field": "instanceType",
             "Value": "t3.micro"}
        ],
    )


# ---- Price Parsing ----

def test_parse_pricing(sample_product):
    record = pe.parse_pricing([sample_product])[0]

    assert record["service"] == "AmazonEC2"
    assert record["instance_type"] == "t3.micro"
    assert record["region"] == "us-east-1"
    assert record["unit"] == "Hrs"
    assert record["price_usd"] == pytest.approx(0.0104)
    assert record["source"] == "Floci Pricing API"


def test_missing_pricing(sample_product):
    assert pe.parse_pricing([]) == []

    sample_product["terms"] = {}
    assert pe.parse_pricing([sample_product]) == []


@pytest.mark.parametrize("price", [None, "invalid", "-1", "nan", "inf"])
def test_invalid_price(sample_product, price):
    dimension = sample_product["terms"]["OnDemand"]["term"][
        "priceDimensions"
    ]["dimension"]
    dimension["pricePerUnit"]["USD"] = price

    assert pe.parse_pricing([sample_product]) == []


# ---- Cost Calculations ----

@pytest.mark.parametrize("price, usage, expected", [
    (0.0104, 730, 7.592),
    (0.023, 100, 2.30),
    (0.0000002, 1_000_000, 0.20),
    (0.096, 0, 0),
])
def test_estimated_cost(price, usage, expected):
    record = {"price_usd": price, "begin_range": "0", "end_range": "Inf"}
    assert pe.calculate_estimated_cost(record, usage) == pytest.approx(expected)


@pytest.mark.parametrize("usage", [-10, float("nan"), float("inf")])
def test_invalid_usage(usage):
    record = {"price_usd": 0.096, "begin_range": "0", "end_range": "Inf"}

    with pytest.raises(ValueError):
        pe.calculate_estimated_cost(record, usage)


def test_pricing_range():
    record = {"price_usd": 0.023, "begin_range": "0", "end_range": "51200"}

    with pytest.raises(ValueError):
        pe.calculate_estimated_cost(record, 60000)

    record["begin_range"] = "51200"
    record["end_range"] = "Inf"

    with pytest.raises(ValueError):
        pe.calculate_estimated_cost(record, 60000)


# ---- Catalog Storage ----

def test_save_and_load(temporary_storage, sample_product):
    assert pe.load_pricing_data() == []

    records = pe.parse_pricing([sample_product])
    pe.save_pricing_data(records)

    assert pe.load_pricing_data() == records
    assert pe.get_catalog_metadata()["record_count"] == 1
    assert pe.get_catalog_metadata()["currency"] == "USD"


def test_refresh_catalog(temporary_storage, monkeypatch, sample_product):
    monkeypatch.setattr(pe, "get_available_services", lambda: [
        {"ServiceCode": "AmazonEC2"}
    ])
    monkeypatch.setattr(pe, "get_products", lambda service: [sample_product])

    records = pe.refresh_pricing_catalog()

    assert len(records) == 1
    assert pe.load_pricing_data() == records

    monkeypatch.setattr(pe, "get_available_services", lambda: [])

    with pytest.raises(ValueError):
        pe.refresh_pricing_catalog()

    assert pe.load_pricing_data() == records
