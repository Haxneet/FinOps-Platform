
import streamlit as st
import pandas as pd
import plotly.express as px

from common.ui import COLORS, kpi_row, chart, style, money

from logic.pricing_explorer import (
    get_available_services,
    get_service_attributes,
    get_attribute_values,
    get_products,
    parse_pricing,
    load_pricing_data,
    calculate_estimated_cost,
    refresh_pricing_catalog,
    get_catalog_metadata,
)


# ---------------- Page configuration ----------------

st.set_page_config(
    page_title="Pricing Explorer",
    layout="wide",
)

st.title("Cloud Service Pricing Explorer")
st.caption("Module 1 | Owner: Areeba")

st.info(
    "Pricing source: Floci Pricing API. "
    "The local emulator may not contain the complete AWS pricing catalog."
)


# ---------------- Refresh pricing catalog ----------------

with st.sidebar:
    st.header("Pricing configuration")

    if st.button(
        "Refresh pricing catalog",
        type="primary",
        width="stretch",
    ):
        try:
            with st.spinner("Retrieving pricing from Floci..."):
                updated_records = refresh_pricing_catalog()

            st.success(
                f"{len(updated_records)} records retrieved."
            )

        except Exception:
            st.error(
                "Unable to refresh pricing. "
                "Check that Docker and Floci are running."
            )


# ---------------- Stored catalog ----------------

try:
    pricing_records = load_pricing_data()
    catalog_metadata = get_catalog_metadata()

except (OSError, ValueError):
    pricing_records = []
    catalog_metadata = {}

    st.warning(
        "Unable to load the stored catalog. "
        "Try refreshing pricing."
    )


# ---------------- Available services ----------------

try:
    services = get_available_services()

except Exception as error:
    st.error(f"Unable to retrieve services: {error}")
    st.stop()

if not services:
    st.warning("No AWS services were retrieved.")
    st.stop()

service_codes = [
    service["ServiceCode"]
    for service in services
]

service_names = {
    "AmazonEC2": "Amazon EC2",
    "AmazonS3": "Amazon S3",
    "AWSLambda": "AWS Lambda",
}


# ---------------- Sidebar filters ----------------

with st.sidebar:

    selected_service = st.selectbox(
        "AWS service",
        options=service_codes,
        format_func=lambda code: service_names.get(
            code, code
        ),
    )

    try:
        attributes = get_service_attributes(
            selected_service
        )

    except Exception:
        st.error("Unable to retrieve service attributes.")
        st.stop()

    selected_filters = {}

    if "location" in attributes:

        try:
            locations = get_attribute_values(
                selected_service,
                "location",
            )

        except Exception:
            st.error("Unable to retrieve regions.")
            st.stop()

        selected_location = st.selectbox(
            "Region",
            options=["Any"] + locations,
            key=f"{selected_service}_location",
        )

        if selected_location != "Any":
            selected_filters["location"] = selected_location

    st.divider()
    st.subheader("Resource configuration")

    attribute_labels = {
        "instanceType": "Instance type",
        "operatingSystem": "Operating system",
        "tenancy": "Tenancy",
        "storageClass": "Storage class",
        "volumeType": "Volume type",
        "group": "Pricing group",
        "productFamily": "Product family",
    }

    for attribute, label in attribute_labels.items():

        if attribute not in attributes:
            continue

        try:
            values = get_attribute_values(
                selected_service,
                attribute,
            )

        except Exception:
            st.error(f"Unable to retrieve {label}.")
            st.stop()

        if not values:
            continue

        selected_value = st.selectbox(
            label,
            options=["Any"] + values,
            key=f"{selected_service}_{attribute}",
        )

        if selected_value != "Any":
            selected_filters[attribute] = selected_value

    st.divider()

    if catalog_metadata.get("retrieved_at"):
        st.caption(
            "Last catalog refresh (UTC): "
            f"{catalog_metadata['retrieved_at']}"
        )
    else:
        st.caption("No stored catalog available.")


# ---------------- Retrieve matching prices ----------------

try:
    products = get_products(
        selected_service,
        selected_filters,
    )

    results = parse_pricing(products)

except Exception as error:
    st.error(f"Unable to retrieve pricing: {error}")
    st.stop()

regions = {
    record["region"]
    for record in pricing_records
    if record.get("region")
}


# ---------------- Dashboard KPIs ----------------

kpi_row([
    ("Available services", len(services)),
    ("Catalog records", len(pricing_records)),
    ("Priced regions", len(regions)),
    ("Matching records", len(results)),
])


# ---------------- Pricing table configuration ----------------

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

common_columns = [
    "region",
    "pricing_model",
    "unit",
    "price_usd",
    "source",
]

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


# ---------------- Dashboard tabs ----------------

overview_tab, estimator_tab, catalog_tab, assumptions_tab = st.tabs([
    ":material/bar_chart: Pricing overview",
    ":material/calculate: Cost estimator",
    ":material/database: Stored catalog",
    ":material/info: Assumptions",
])


# ---------------- Tab 1: Pricing overview ----------------

with overview_tab:

    if not results:

        st.warning(
            "No pricing records are available for "
            "the selected configuration."
        )

    else:

        pricing_df = pd.DataFrame(results)

        display_columns = (
            service_columns.get(selected_service, [])
            + common_columns
        )

        display_df = pricing_df[
            display_columns
        ].rename(columns=column_names)

        st.caption(
            f"{len(results)} matching pricing records "
            f"for {service_names.get(selected_service, selected_service)}."
        )

        # Only compare prices with the same billing unit.
        available_units = sorted(
            pricing_df["unit"].dropna().unique()
        )

        if len(available_units) == 1:
            comparison_unit = available_units[0]
        else:
            comparison_unit = st.selectbox(
                "Comparison billing unit",
                options=available_units,
            )

        comparison_df = pricing_df[
            pricing_df["unit"] == comparison_unit
        ].copy()

        label_column = {
            "AmazonEC2": "instance_type",
            "AmazonS3": "storage_class",
            "AWSLambda": "group",
        }.get(selected_service, "sku")

        comparison_df["Resource"] = (
            comparison_df[label_column]
            .fillna("")
            .astype(str)
        )

        comparison_df["Resource"] = (
            comparison_df["Resource"].where(
                comparison_df["Resource"] != "",
                comparison_df["sku"],
            )
        )

        # Distinguish configurations with repeated labels.
        duplicate_labels = comparison_df[
            "Resource"
        ].duplicated(keep=False)

        comparison_df.loc[
            duplicate_labels, "Resource"
        ] = (
            comparison_df.loc[
                duplicate_labels, "Resource"
            ]
            + " | "
            + comparison_df.loc[
                duplicate_labels, "sku"
            ].astype(str)
        )

        default_usage = {
            "Hrs": 730,
            "GB-Mo": 100,
            "Requests": 1000000,
        }.get(comparison_unit, 1)

        monthly_costs = []

        for record in comparison_df.to_dict("records"):

            try:
                cost = calculate_estimated_cost(
                    record,
                    default_usage,
                )

            except ValueError:
                cost = None

            monthly_costs.append(cost)

        comparison_df["Monthly Cost"] = monthly_costs

        left, right = st.columns(2)

        with left:

            fig = px.bar(
                comparison_df.sort_values("price_usd"),
                x="price_usd",
                y="Resource",
                orientation="h",
                title="Unit price comparison",
                color_discrete_sequence=[
                    COLORS["primary"]
                ],
                hover_data=["region", "unit", "sku"],
            )

            fig.update_xaxes(
                tickprefix="$",
                tickformat=".7~f",
            )

            chart(style(
                fig,
                height=280,
                x_title=f"USD per {comparison_unit}",
                y_title="",
                legend=False,
            ))

        with right:

            valid_costs = comparison_df.dropna(
                subset=["Monthly Cost"]
            )

            if valid_costs.empty:

                st.info(
                    "No monthly estimates are available "
                    "for the comparison usage."
                )

            else:

                fig = px.bar(
                    valid_costs,
                    x="Resource",
                    y="Monthly Cost",
                    title="Estimated monthly cost",
                    text_auto=".2f",
                    color_discrete_sequence=[
                        COLORS["teal"]
                    ],
                )

                fig.update_yaxes(tickprefix="$")

                chart(style(
                    fig,
                    height=280,
                    x_title="",
                    y_title="USD per month",
                    legend=False,
                ))

            st.caption(
                f"Comparison usage: {default_usage:,} "
                f"{comparison_unit} per month."
            )

        st.subheader("Matching pricing records")

        st.dataframe(
            display_df,
            width="stretch",
            hide_index=True,
            column_config={
                "Unit Price (USD)":
                    st.column_config.NumberColumn(
                        format="%.7f"
                    )
            },
        )

        st.download_button(
            "Download pricing results",
            data=display_df.to_csv(
                index=False
            ).encode("utf-8"),
            file_name="pricing_results.csv",
            mime="text/csv",
            icon=":material/download:",
        )


# ---------------- Tab 2: Cost estimator ----------------

with estimator_tab:

    if not results:

        st.warning(
            "Select a configuration with available pricing."
        )

    else:

        left, right = st.columns([1, 1])

        with left:

            with st.container(border=True):

                st.subheader("Resource configuration")

                selected_index = st.selectbox(
                    "Select a resource",
                    options=range(len(results)),
                    format_func=lambda index: (
                        results[index].get("description")
                        or results[index]["sku"]
                    ),
                )

                selected_record = results[selected_index]
                unit = selected_record["unit"]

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

                st.caption(
                    f"Billing unit: {unit} | "
                    f"Region: {selected_record.get('region')}"
                )

        with right:

            with st.container(border=True):

                st.subheader("Estimated cost")

                st.metric(
                    "Unit price",
                    f"${selected_record['price_usd']:.7f}",
                )

                try:

                    estimated_cost = calculate_estimated_cost(
                        selected_record,
                        quantity,
                    )

                    st.metric(
                        "Monthly cost",
                        money(estimated_cost),
                    )

                    st.metric(
                        "Annual projection",
                        money(estimated_cost * 12),
                    )

                    st.caption(
                        f"{quantity:,} {unit} x "
                        f"${selected_record['price_usd']:.7f}"
                    )

                except ValueError as error:

                    st.warning(str(error))


# ---------------- Tab 3: Stored catalog ----------------

with catalog_tab:

    st.subheader("Reusable pricing catalog")

    st.caption(
        "Stored pricing records are available "
        "for use by other platform modules."
    )

    if pricing_records:

        catalog_df = pd.DataFrame(pricing_records)

        catalog_columns = [
            "service",
            "sku",
            "region",
            "pricing_model",
            "unit",
            "price_usd",
            "source",
        ]

        st.dataframe(
            catalog_df[catalog_columns].rename(
                columns=column_names
            ),
            width="stretch",
            hide_index=True,
        )

        st.download_button(
            "Download stored catalog",
            data=catalog_df.to_csv(
                index=False
            ).encode("utf-8"),
            file_name="pricing_catalog.csv",
            mime="text/csv",
            icon=":material/download:",
        )

        with st.expander("Catalog metadata"):

            st.json(catalog_metadata)

    else:

        st.info(
            "Refresh the pricing catalog to store records."
        )


# ---------------- Tab 4: Assumptions ----------------

with assumptions_tab:

    st.subheader("Pricing methodology")

    st.markdown("""
    - **Pricing source:** Local Floci Pricing API.
    - **Currency:** USD.
    - **Pricing model:** On-Demand.
    - **Region:** Determined by the selected pricing record.
    - **Billing period:** One month.
    - **EC2 comparison:** 730 operating hours.
    - **S3 comparison:** 100 GB-months.
    - **Lambda comparison:** 1,000,000 requests.
    - **Annual projection:** Monthly estimate multiplied by 12.
    - **Excluded:** Taxes, discounts, free tiers and
      additional service charges.
    - **Catalog limitations:** Some advertised configurations
      may not have corresponding pricing records.
    """)

    st.code(
        "Estimated cost = Unit price x Usage quantity",
        language="text",
    )

    st.caption(
        "Comparisons use matching billing units only. "
        "Estimates do not represent actual AWS invoices."
    )
