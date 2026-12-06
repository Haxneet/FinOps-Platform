"""Floci price retrieval for Modules 6, 12 and 13, using a fake Pricing client."""
import json

from botocore.exceptions import EndpointConnectionError

from common import pricing as documented
from common.floci_pricing import DOCUMENTED_SOURCE, FLOCI_SOURCE, load_price_book
from logic import workload

LOCATION = "US East (N. Virginia)"


def _product(sku, family, attributes, unit, usd, service="AmazonEC2"):
    return json.dumps({
        "product": {"productFamily": family, "sku": sku,
                    "attributes": {"location": LOCATION, **attributes}},
        "serviceCode": service,
        "terms": {"OnDemand": {f"{sku}.OD": {"priceDimensions": {f"{sku}.OD.D1": {
            "unit": unit, "beginRange": "0", "endRange": "Inf",
            "pricePerUnit": {"USD": str(usd)},
        }}}}},
    })


# Same shape as Floci 2.4.0's catalogue: EC2 and S3 Standard only.
FLOCI_CATALOGUE = {
    "AmazonEC2": [
        _product("EC2-M5L", "Compute Instance",
                 {"instanceType": "m5.large", "operatingSystem": "Linux", "tenancy": "Shared"},
                 "Hrs", "0.0960000000"),
        _product("EC2-C5L", "Compute Instance",
                 {"instanceType": "c5.large", "operatingSystem": "Linux", "tenancy": "Shared"},
                 "Hrs", "0.0850000000"),
        _product("EC2-WIN", "Compute Instance",
                 {"instanceType": "t3.small", "operatingSystem": "Windows", "tenancy": "Shared"},
                 "Hrs", "0.9999"),
    ],
    "AmazonS3": [
        _product("S3-STD", "Storage", {"volumeType": "Standard", "storageClass": "General Purpose"},
                 "GB-Mo", "0.0230000000", service="AmazonS3"),
    ],
    "AWSLambda": [],
}


class FakePricing:
    def __init__(self, catalogue):
        self.catalogue = catalogue
        self.calls = []

    def describe_services(self):
        return {"Services": [{"ServiceCode": c} for c in self.catalogue]}

    def get_paginator(self, name):
        assert name == "get_products"
        fake = self

        class _Pager:
            def paginate(self, ServiceCode, Filters):
                fake.calls.append((ServiceCode, Filters))
                loc = next(f["Value"] for f in Filters if f["Field"] == "location")
                items = [p for p in fake.catalogue[ServiceCode]
                         if json.loads(p)["product"]["attributes"]["location"] == loc]
                yield {"PriceList": items}

        return _Pager()


class DownPricing:
    def describe_services(self):
        raise EndpointConnectionError(endpoint_url="http://localhost:4566")


def test_ec2_and_s3_standard_prices_come_from_floci():
    book = load_price_book(pricing=FakePricing(FLOCI_CATALOGUE))
    assert book.floci_reachable
    assert book.ec2_hourly["m5.large"] == 0.096
    assert book.lines["ec2:m5.large"].source == FLOCI_SOURCE
    assert "EC2-M5L" in book.lines["ec2:m5.large"].detail
    assert book.s3_classes["Standard"]["storage"] == 0.023
    assert book.from_floci("s3:storage:Standard")


def test_instance_types_only_in_floci_are_added():
    book = load_price_book(pricing=FakePricing(FLOCI_CATALOGUE))
    assert "c5.large" not in documented.EC2_HOURLY
    assert book.ec2_hourly["c5.large"] == 0.085
    assert sorted(book.floci_ec2_types) == ["c5.large", "m5.large"]


def test_non_matching_attributes_are_not_used():
    # Floci's t3.small product here is Windows, so the Linux price falls back.
    book = load_price_book(pricing=FakePricing(FLOCI_CATALOGUE))
    assert book.lines["ec2:t3.small"].source == DOCUMENTED_SOURCE
    assert book.ec2_hourly["t3.small"] == documented.EC2_HOURLY["t3.small"]


def test_services_missing_from_floci_fall_back_and_say_why():
    fake = FakePricing(FLOCI_CATALOGUE)
    book = load_price_book(pricing=fake)
    for key in ("rds:db.t3.medium", "alb:hour", "alb:lcu", "transfer:out", "backup:warm"):
        line = book.lines[key]
        assert line.source == DOCUMENTED_SOURCE
        assert "not offered by the Floci Pricing API" in line.detail
    assert book.alb_hourly == documented.ALB_HOURLY
    # Unknown services are not queried at all.
    assert {c[0] for c in fake.calls} == {"AmazonEC2", "AmazonS3"}
    assert book.lines["s3:storage:Standard-IA"].detail == "No matching AmazonS3 product in Floci"


def test_unreachable_floci_uses_documented_prices():
    book = load_price_book(pricing=DownPricing())
    assert not book.floci_reachable
    assert book.floci_ec2_types == []
    assert book.counts() == (0, len(book.lines))
    assert book.ec2_hourly == documented.EC2_HOURLY


def test_workload_cost_uses_floci_ec2_price():
    book = load_price_book(pricing=FakePricing(FLOCI_CATALOGUE))
    cfg = workload.WorkloadConfig(instance_type="c5.large", include_rds=False)
    c = workload.monthly_cost(1_000_000, cfg, book)
    assert round(c["ec2"], 2) == round(c["instances"] * 0.085 * 730, 2)


def test_each_page_has_a_source_for_every_price():
    book = load_price_book(pricing=FakePricing(FLOCI_CATALOGUE))
    table = book.table()
    assert set(table["Source"]) <= {FLOCI_SOURCE, DOCUMENTED_SOURCE}
    assert table["Price (USD)"].notna().all()
