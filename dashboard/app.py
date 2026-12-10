import streamlit as st
from components.simulation import render_simulation

from components.network_map import render_network_overview
from components.clustering import render_spatial_clustering
from components.supply_demand import render_supply_demand
from components.forecasting import render_forecasting
from components.network_analysis import render_network_analysis


st.set_page_config(
    page_title="Paris Metro Digital Twin",
    page_icon="🚇",
    layout="wide",
    initial_sidebar_state="expanded"
)


def main():
    st.title("Paris Metro Digital Twin")

    st.caption(
        "Interactive transport network simulation "
        "and passenger demand analytics"
    )

    st.sidebar.title("Navigation")

    page = st.sidebar.radio(
        "Select a module",
        [
            "Network Overview",
            "Digital Twin",
            "Supply & Demand",
            "Demand Forecasting",
            "Spatial Clustering",
            "Network Analysis"
        ]
    )

    st.header(page)

    if page == "Network Overview":
        render_network_overview()

    elif page == "Digital Twin":
        render_simulation()

    elif page == "Spatial Clustering":
        render_spatial_clustering()

    elif page == "Supply & Demand":
        render_supply_demand()

    elif page == "Demand Forecasting":
        render_forecasting()

    elif page == "Network Analysis":
        render_network_analysis()


if __name__ == "__main__":
    main()
