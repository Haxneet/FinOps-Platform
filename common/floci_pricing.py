"""Prices for Modules 6, 12 and 13, retrieved from the Floci Pricing API.

Every price the three modules use is looked up with the Pricing API
(DescribeServices + GetProducts) on the Floci endpoint. When Floci has no
matching product, or is not reachable, the documented assumption from
`common/pricing.py` is used instead and the line is labelled as such, so
each figure on the page states where its price came from.

Floci 2.4.0 publishes EC2 (t3.micro, m5.large, c5.large), S3 Standard storage
and Lambda only. RDS, Elastic Load Balancing, data transfer, the other S3
storage classes and AWS Backup are not in its catalogue, so those lines fall
back to documented assumptions until Floci adds them. No code change is needed
when it does: the lookups below already ask for them by their AWS attributes.
"""
from __future__ import annotations

import json
import logging
import math
from dataclasses import dataclass, field

import pandas as pd
from botocore.exceptions import BotoCoreError, ClientError

from common import pricing as documented
from common.floci import client

logger = logging.getLogger(__name__)

FLOCI_SOURCE = "Floci Pricing API"
DOCUMENTED_SOURCE = "Documented assumption"

REGION_LOCATIONS = {
    "us-east-1": "US East (N. Virginia)",
    "us-west-2": "US West (Oregon)",
    "ca-central-1": "Canada (Central)",
}

# AWS Pricing "volumeType" for each S3 storage class used in Module 13
S3_VOLUME_TYPES = {
    "Standard": "Standard",
    "Standard-IA": "Standard - Infrequent Access",
    "Glacier Instant Retrieval": "Glacier Instant Retrieval",
    "Glacier Flexible Retrieval": "Amazon Glacier",
    "Deep Archive": "Glacier Deep Archive",
}


@dataclass(frozen=True)
class PriceLine:
    """One price and where it came from."""

    key: str
    item: str
    service_code: str
    unit: str
    price: float
    source: str
    detail: str


@dataclass(frozen=True)
class Lookup:
    """What to ask the Pricing API for, and the fallback if it has no match."""

    key: str
    item: str
    service_code: str
    unit: str
    fallback: float
    attributes: dict = field(default_factory=dict)
    product_family: str | None = None


@dataclass
class PriceBook:
    """All prices used by Modules 6, 12 and 13 for one region."""

    region: str
    lines: dict[str, PriceLine]
    floci_reachable: bool
    floci_error: str | None = None
    floci_services: tuple[str, ...] = ()

    # ---- access ----
    def price(self, key: str) -> float:
        return self.lines[key].price

    def from_floci(self, key: str) -> bool:
        return self.lines[key].source == FLOCI_SOURCE

    def _group(self, prefix: str) -> dict[str, float]:
        return {k[len(prefix):]: l.price for k, l in self.lines.items() if k.startswith(prefix)}

    @property
    def ec2_hourly(self) -> dict[str, float]:
        return self._group("ec2:")

    @property
    def rds_hourly(self) -> dict[str, float]:
        return self._group("rds:")

    @property
    def floci_ec2_types(self) -> list[str]:
        """EC2 instance types that Floci returned a price for."""
        return [t for t in self.ec2_hourly if self.from_floci(f"ec2:{t}")]

    @property
    def alb_hourly(self) -> float:
        return self.price("alb:hour")

    @property
    def alb_lcu_hourly(self) -> float:
        return self.price("alb:lcu")

    @property
    def transfer_out_per_gb(self) -> float:
        return self.price("transfer:out")

    @property
    def backup_warm_per_gb(self) -> float:
        return self.price("backup:warm")

    @property
    def backup_cold_per_gb(self) -> float:
        return self.price("backup:cold")

    @property
    def s3_classes(self) -> dict[str, dict]:
        return {
            name: {
                "storage": self.price(f"s3:storage:{name}"),
                "retrieval": self.price(f"s3:retrieval:{name}"),
                "retrieval_time": documented.S3_CLASSES[name]["retrieval_time"],
            }
            for name in documented.S3_CLASSES
        }

    # ---- reporting ----
    def source_of(self, *keys: str) -> str:
        sources = {self.lines[k].source for k in keys}
        return sources.pop() if len(sources) == 1 else "Mixed (see pricing sources)"

    def _shown(self, key: str, prefixes: tuple[str, ...] | None) -> bool:
        """Lines a page reports on. When Floci prices any EC2 type, the pages
        only offer those, so documented-only EC2 types are left out."""
        if prefixes is not None and not key.startswith(prefixes):
            return False
        if key.startswith("ec2:") and self.floci_ec2_types and not self.from_floci(key):
            return False
        return True

    def counts(self, prefixes: tuple[str, ...] | None = None) -> tuple[int, int]:
        """(prices from Floci, prices from documented assumptions)."""
        lines = [l for k, l in self.lines.items() if self._shown(k, prefixes)]
        floci = sum(l.source == FLOCI_SOURCE for l in lines)
        return floci, len(lines) - floci

    def table(self, prefixes: tuple[str, ...] | None = None) -> pd.DataFrame:
        rows = [
            {
                "Item": l.item,
                "Service code": l.service_code,
                "Price (USD)": l.price,
                "Unit": l.unit,
                "Source": l.source,
                "Detail": l.detail,
            }
            for k, l in self.lines.items()
            if self._shown(k, prefixes)
        ]
        return pd.DataFrame(rows)


def lookups(region: str = documented.REGION) -> list[Lookup]:
    """Every price Modules 6, 12 and 13 need, with AWS Pricing attributes."""
    location = REGION_LOCATIONS[region]
    out: list[Lookup] = []

    for itype, fallback in documented.EC2_HOURLY.items():
        out.append(Lookup(
            f"ec2:{itype}", f"EC2 {itype} (Linux, shared tenancy)", "AmazonEC2", "Hrs", fallback,
            {"instanceType": itype, "location": location,
             "operatingSystem": "Linux", "tenancy": "Shared"},
            "Compute Instance",
        ))
    for itype, fallback in documented.RDS_HOURLY.items():
        out.append(Lookup(
            f"rds:{itype}", f"RDS {itype} (MySQL, Single-AZ)", "AmazonRDS", "Hrs", fallback,
            {"instanceType": itype, "location": location,
             "databaseEngine": "MySQL", "deploymentOption": "Single-AZ"},
            "Database Instance",
        ))

    out.append(Lookup(
        "alb:hour", "Application Load Balancer hour", "AWSELB", "Hrs",
        documented.ALB_HOURLY, {"location": location}, "Load Balancer-Application",
    ))
    out.append(Lookup(
        "alb:lcu", "Application Load Balancer LCU-hour", "AWSELB", "LCU-Hrs",
        documented.ALB_LCU_HOURLY, {"location": location}, "Load Balancer-Application",
    ))
    out.append(Lookup(
        "transfer:out", "Data transfer out to the internet", "AWSDataTransfer", "GB",
        documented.DATA_TRANSFER_OUT_PER_GB,
        {"fromLocation": location, "toLocation": "External", "transferType": "AWS Outbound"},
        "Data Transfer",
    ))

    for name, p in documented.S3_CLASSES.items():
        volume = S3_VOLUME_TYPES[name]
        out.append(Lookup(
            f"s3:storage:{name}", f"S3 {name} storage", "AmazonS3", "GB-Mo", p["storage"],
            {"location": location, "volumeType": volume}, "Storage",
        ))
        out.append(Lookup(
            f"s3:retrieval:{name}", f"S3 {name} retrieval", "AmazonS3", "GB", p["retrieval"],
            {"location": location, "volumeType": volume}, "Fee",
        ))

    out.append(Lookup(
        "backup:warm", "AWS Backup warm storage", "AWSBackup", "GB-Mo",
        documented.BACKUP_WARM_PER_GB, {"location": location, "storageClass": "Warm"},
    ))
    out.append(Lookup(
        "backup:cold", "AWS Backup cold storage", "AWSBackup", "GB-Mo",
        documented.BACKUP_COLD_PER_GB, {"location": location, "storageClass": "Cold"},
    ))
    return out


def _products(pricing, service_code: str, location: str) -> list[dict]:
    """All products for a service in one location, parsed from JSON."""
    out = []
    paginator = pricing.get_paginator("get_products")
    for page in paginator.paginate(
        ServiceCode=service_code,
        Filters=[{"Type": "TERM_MATCH", "Field": "location", "Value": location}],
    ):
        for item in page.get("PriceList", []):
            out.append(json.loads(item) if isinstance(item, str) else item)
    return out


def _match(products: list[dict], lk: Lookup) -> tuple[float, str] | None:
    """Return (USD price, sku) for the first On-Demand rate matching the lookup."""
    for product in products:
        info = product.get("product", {})
        attrs = info.get("attributes", {})
        if lk.product_family and info.get("productFamily") != lk.product_family:
            continue
        if any(attrs.get(k) != v for k, v in lk.attributes.items()):
            continue
        for term in product.get("terms", {}).get("OnDemand", {}).values():
            for dim in term.get("priceDimensions", {}).values():
                if dim.get("unit") != lk.unit:
                    continue
                # Use the first tier only (beginRange 0).
                if float(dim.get("beginRange", "0")) != 0:
                    continue
                usd = dim.get("pricePerUnit", {}).get("USD")
                if usd is None:
                    continue
                price = float(usd)
                if math.isfinite(price) and price >= 0:
                    return price, info.get("sku", "")
    return None


def _documented(lk: Lookup, reason: str) -> PriceLine:
    return PriceLine(lk.key, lk.item, lk.service_code, lk.unit, lk.fallback, DOCUMENTED_SOURCE, reason)


def load_price_book(region: str = documented.REGION, pricing=None) -> PriceBook:
    """Query Floci for every price; fall back per line when it has no match.

    `pricing` is a boto3 Pricing client; by default one is created with
    `common.floci.client`. Tests pass a fake.
    """
    location = REGION_LOCATIONS[region]
    wanted = lookups(region)

    try:
        pricing = pricing or client("pricing", region="us-east-1")
        services = tuple(s["ServiceCode"] for s in pricing.describe_services()["Services"])
    except (BotoCoreError, ClientError, KeyError, TypeError) as error:
        logger.warning("Floci Pricing API unreachable: %s", error)
        reason = "Floci Pricing API unreachable"
        lines = {lk.key: _documented(lk, reason) for lk in wanted}
        return PriceBook(region, lines, floci_reachable=False, floci_error=str(error))

    products: dict[str, list[dict] | Exception] = {}
    lines: dict[str, PriceLine] = {}
    for lk in wanted:
        if lk.service_code not in services:
            lines[lk.key] = _documented(lk, f"{lk.service_code} is not offered by the Floci Pricing API")
            continue
        if lk.service_code not in products:
            try:
                products[lk.service_code] = _products(pricing, lk.service_code, location)
            except (BotoCoreError, ClientError, ValueError, TypeError) as error:
                logger.warning("GetProducts failed for %s: %s", lk.service_code, error)
                products[lk.service_code] = error
        found = products[lk.service_code]
        if isinstance(found, Exception):
            lines[lk.key] = _documented(lk, f"GetProducts failed: {found}")
            continue
        hit = _match(found, lk)
        if hit is None:
            lines[lk.key] = _documented(lk, f"No matching {lk.service_code} product in Floci")
        else:
            price, sku = hit
            lines[lk.key] = PriceLine(
                lk.key, lk.item, lk.service_code, lk.unit, price, FLOCI_SOURCE, f"GetProducts, SKU {sku}"
            )

    # Add EC2 instance types Floci prices that are not in the documented list.
    ec2_products = products.get("AmazonEC2")
    if isinstance(ec2_products, list):
        for product in ec2_products:
            itype = product.get("product", {}).get("attributes", {}).get("instanceType")
            if not itype or f"ec2:{itype}" in lines:
                continue
            lk = Lookup(
                f"ec2:{itype}", f"EC2 {itype} (Linux, shared tenancy)", "AmazonEC2", "Hrs", math.nan,
                {"instanceType": itype, "location": location,
                 "operatingSystem": "Linux", "tenancy": "Shared"},
                "Compute Instance",
            )
            hit = _match([product], lk)
            if hit is not None:
                lines[lk.key] = PriceLine(
                    lk.key, lk.item, lk.service_code, lk.unit, hit[0], FLOCI_SOURCE, f"GetProducts, SKU {hit[1]}"
                )

    return PriceBook(region, lines, floci_reachable=True, floci_services=services)


def documented_price_book(region: str = documented.REGION) -> PriceBook:
    """Price book built only from documented assumptions (no Floci call)."""
    lines = {lk.key: _documented(lk, "Documented assumption only") for lk in lookups(region)}
    return PriceBook(region, lines, floci_reachable=False)
