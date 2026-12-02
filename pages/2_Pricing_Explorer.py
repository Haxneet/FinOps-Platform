
from logic.pricing_explorer import (
    get_available_services,
    get_service_attributes,
    get_attribute_values,
    get_products,
    parse_pricing,
    load_pricing_data,
)
import streamlit as st # type: ignore
import pandas as pd

from common.banners import data_source_notice

st.title("Cloud Service Pricing Explorer")
st.write(
    "Explore AWS cloud service pricing and compare "
    "resource configurations using the Floci Pricing API."
)

# identify the source of the pricing information
st.info(
    "Pricing information is retrieved from the local "
    "Floci AWS emulator and may not represent the "
    "complete AWS pricing catalog."
)

# retrieve previously stored pricing records
pricing_records = load_pricing_data()

# retrieve the available AWS services
try:
    services = get_available_services()

except Exception as error:
    st.error(f"Unable to retrieve services: {error}")
    st.stop()

if not services:
    st.warning("No AWS services were retrieved.")
    st.stop()

# display a summary of the pricing catalog
st.subheader("Pricing Catalog Overview")

regions = {
    record["region"]
    for record in pricing_records
    if record.get("region")
}

col1, col2, col3 = st.columns(3)

col1.metric(
    "Available Services",
    len(services),
)

col2.metric(
    "Pricing Records",
    len(pricing_records),
)

col3.metric(
    "Priced Regions",
    len(regions),
)

st.divider()

# display the available service selection
st.subheader("Service Configuration")

service_codes = [
    service["ServiceCode"]
    for service in services
]

service_names = {
    "AmazonEC2": "Amazon EC2",
    "AmazonS3": "Amazon S3",
    "AWSLambda": "AWS Lambda",
}

selected_service = st.selectbox(
    "Select an AWS service",
    options=service_codes,
    format_func=lambda code: service_names.get(code, code),
)


# retrieve attributes supported by the selected service
attributes = get_service_attributes(selected_service)

# stores the user's selected pricing filters
selected_filters = {}

# retrieve and display available regions
if "location" in attributes:

    locations = get_attribute_values(
        selected_service,
        "location",
    )

    selected_location = st.selectbox(
        "Select a region",
        options=["Any"] + locations,
        key=f"{selected_service}_location",
    )

    if selected_location != "Any":
        selected_filters["location"] = selected_location


st.subheader("Resource Configuration")

# define user-friendly labels for pricing attributes
attribute_labels = {
    "instanceType": "Instance type",
    "operatingSystem": "Operating system",
    "tenancy": "Tenancy",
    "storageClass": "Storage class",
    "volumeType": "Volume type",
    "group": "Pricing group",
    "productFamily": "Product family",
}

# dynamically generate configuration dropdowns
for attribute, label in attribute_labels.items():

    # only display attributes supported by the selected service
    if attribute not in attributes:
        continue

    # retrieve the available values from Floci
    values = get_attribute_values(
        selected_service,
        attribute,
    )

    if not values:
        continue

    selected_value = st.selectbox(
        label,
        options=["Any"] + values,
        key=f"{selected_service}_{attribute}",
    )

    # only include explicitly selected configurations
    if selected_value != "Any":
        selected_filters[attribute] = selected_value


# temporarily display the selected filters for testing
st.subheader("Selected Filters")
st.json(selected_filters)


