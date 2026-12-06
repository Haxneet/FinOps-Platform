"""Streamlit helpers that load and display Floci prices for Modules 6, 12 and 13."""
from __future__ import annotations

import streamlit as st

from common.floci_pricing import FLOCI_SOURCE, PriceBook, load_price_book


@st.cache_data(ttl=300, show_spinner="Retrieving prices from the Floci Pricing API...")
def get_price_book() -> PriceBook:
    return load_price_book()


def price_book_with_refresh() -> PriceBook:
    """Load the cached price book; the sidebar button forces a new Floci query."""
    with st.sidebar:
        if st.button("Refresh prices from Floci", width="stretch"):
            get_price_book.clear()
    return get_price_book()


def pricing_status(book: PriceBook, prefixes: tuple[str, ...]) -> None:
    """Banner saying how many of this page's prices came from Floci."""
    floci, documented = book.counts(prefixes)
    if not book.floci_reachable:
        st.error(
            "Pricing: the Floci Pricing API could not be reached, so every price on this page "
            f"is a documented assumption. Check that Floci is running. ({book.floci_error})"
        )
    elif documented == 0:
        st.markdown(
            f":green-badge[:material/cloud_done: Floci Pricing API] all {floci} prices on this page "
            "were retrieved live from Floci."
        )
    else:
        st.markdown(
            f":green-badge[:material/cloud_done: {floci} from Floci Pricing API] "
            f":orange-badge[:material/description: {documented} documented assumptions] "
            "Items missing from Floci's pricing catalogue use documented values. "
            "See *Pricing sources* at the bottom of the page."
        )


def pricing_sources(book: PriceBook, prefixes: tuple[str, ...]) -> None:
    with st.expander("Pricing sources (Floci Pricing API vs documented assumption)"):
        st.dataframe(book.table(prefixes), width="stretch", hide_index=True)
        if book.floci_reachable:
            st.caption(
                "Services offered by the Floci Pricing API: " + ", ".join(book.floci_services)
                + f". Region: {book.region}."
            )


def ec2_type_select(book: PriceBook, label: str = "EC2 instance type", default: str = "m5.large") -> str:
    """Instance types priced by Floci; documented types only if Floci has none."""
    options = book.floci_ec2_types
    if not options:
        options = list(book.ec2_hourly)
        st.caption("Floci returned no EC2 prices, so documented instance prices are used.")
    index = options.index(default) if default in options else 0

    def fmt(t: str) -> str:
        tag = "Floci" if book.from_floci(f"ec2:{t}") else "documented"
        return f"{t} (${book.ec2_hourly[t]:.4f}/h, {tag})"

    return st.selectbox(label, options, index=index, format_func=fmt)


def source_label(book: PriceBook, *keys: str) -> str:
    src = book.source_of(*keys)
    return src if src != FLOCI_SOURCE else f"{FLOCI_SOURCE} (GetProducts)"
