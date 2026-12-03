
from logic.pricing_explorer import (
    get_available_services,
    get_service_attributes,
    get_attribute_values,
    get_products,
    parse_pricing,
    load_pricing_data,
    calculate_estimated_cost,
    refresh_pricing_catalog,
    get_catalog_metadata
)
import streamlit as st # type: ignore
import pandas as pd # type: ignore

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

# allow users to refresh the stored pricing catalog
if st.button(
    "Refresh Pricing Catalog",
    type="primary",
):

    try:

        with st.spinner("Retrieving pricing from Floci..."):

            updated_records = refresh_pricing_catalog()

        st.success(
            f"Pricing catalog successfully refreshed. "
            f"{len(updated_records)} records retrieved."
        )

    except Exception:

        st.error(
            "Unable to refresh the pricing catalog. "
            "Check that Docker and Floci are running."
        )


# retrieve the stored pricing records and metadata
try:
    pricing_records = load_pricing_data()
    catalog_metadata = get_catalog_metadata()

except (OSError, ValueError):

    pricing_records = []
    catalog_metadata = {}

    st.warning(
        "The stored pricing catalog could not be loaded. "
        "Try refreshing the pricing catalog."
    )


# display the catalog retrieval timestamp
if catalog_metadata.get("retrieved_at"):
    st.caption(
        "Last catalog refresh (UTC): "
        f"{catalog_metadata['retrieved_at']}"
    )
else:

    st.caption("No stored pricing catalog is available.")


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
try:
    attributes = get_service_attributes(selected_service)

except Exception:
    st.error(
        "Unable to retrieve service attributes. "
        "Please verify that Floci is running."
    )
    st.stop()
    
# stores the user's selected pricing filters
selected_filters = {}

# retrieve and display available regions
if "location" in attributes:

    try:
        locations = get_attribute_values(
            selected_service,
            "location",
        )

    except Exception:
        st.error("Unable to retrieve available regions.")
        st.stop()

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
    try:
        values = get_attribute_values(
            selected_service,
            attribute,
        )

    except Exception:
        st.error(
            f"Unable to retrieve options for {label}."
        )
        st.stop()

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


# filter section
st.divider()
st.subheader("Pricing Results")


# retrieve pricing based on the selected configurations
try:
    products = get_products(
        selected_service,
        selected_filters,
    )

    results = parse_pricing(products)

except Exception as error:
    st.error(f"Unable to retrieve pricing: {error}")
    st.stop()

# handle configurations without available pricing
if not results:
    st.warning(
        "No pricing records are available for the "
        "selected configuration in the Floci catalog."
    )
    st.stop()

st.success(
    f"Found {len(results)} matching pricing record(s)."
)

# convert pricing records into a dataframe
pricing_df = pd.DataFrame(results)



# define columns relevant to each AWS service
service_columns = {
    "AmazonEC2": [
        "instance_type",
        "operating_system",
        "tenancy",
    ],
    "AmazonS3": [
        "storage_class",
        "volume_type",
    ],
    "AWSLambda": [
        "group",
        "group_description",
    ],
}

# columns shared by all AWS services
common_columns = [
    "region",
    "pricing_model",
    "unit",
    "price_usd",
    "source",
]

# combine service-specific and shared columns
display_columns = (
    service_columns.get(selected_service, [])
    + common_columns
)

# define user-friendly column names
column_names = {
    "instance_type": "Instance Type",
    "operating_system": "Operating System",
    "tenancy": "Tenancy",
    "storage_class": "Storage Class",
    "volume_type": "Volume Type",
    "group": "Pricing Group",
    "group_description": "Description",
    "region": "Region",
    "pricing_model": "Pricing Model",
    "unit": "Billing Unit",
    "price_usd": "Unit Price (USD)",
    "source": "Pricing Source",
}

# prepare the pricing table
display_df = pricing_df[display_columns].rename(
    columns=column_names
)

# display the pricing table
st.dataframe(
    display_df,
    use_container_width=True,
    hide_index=True,
    column_config={
        "Unit Price (USD)": st.column_config.NumberColumn(
            format="%.7f"
        )
    },
)



st.divider()

st.subheader("Monthly Cost Estimator")

# allow the user to select a pricing record
selected_index = st.selectbox(
    "Select a resource to estimate",
    options=range(len(results)),
    format_func=lambda index: (
        results[index].get("description")
        or results[index]["sku"]
    ),
)

selected_record = results[selected_index]

unit = selected_record["unit"]

# display usage inputs based on the billing unit
if unit == "Hrs":

    quantity = st.number_input(
        "Monthly operating hours (one instance)",
        min_value=0,
        max_value=744,
        value=730,
        step=1,
    )

elif unit == "GB-Mo":

    quantity = st.number_input(
        "Monthly storage usage (GB-months)",
        min_value=0.0,
        value=100.0,
        step=10.0,
    )

elif unit == "Requests":

    quantity = st.number_input(
        "Monthly requests",
        min_value=0,
        value=1000000,
        step=100000,
    )

else:

    quantity = st.number_input(
        f"Monthly usage ({unit})",
        min_value=0.0,
        value=1.0,
    )

# calculate and display the estimated monthly cost
try:

    estimated_cost = calculate_estimated_cost(
        selected_record,
        quantity,
    )

    col1, col2 = st.columns(2)

    col1.metric(
        "Unit Price (USD)",
        f"${selected_record['price_usd']:.7f}",
    )

    col2.metric(
        "Estimated Monthly Cost",
        f"${estimated_cost:,.2f}",
    )

except ValueError as error:
    st.warning(str(error))

# display pricing assumptions
st.caption(
    "Estimate based on Floci On-Demand pricing in USD. "
    "Additional service charges, discounts, free tiers "
    "and taxes are excluded."
)
