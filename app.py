import streamlit as st

chef_page = st.Page(
    "food_chef/streamlit_app.py",
    title="The Chef's Table",
    icon="🍽️",
    url_path="food-chef",
    default=True,
)
wellness_page = st.Page(
    "wellness_chat/streamlit_app.py",
    title="A Softer Moment",
    icon="🌿",
    url_path="wellness-chat",
)

navigation = st.navigation([chef_page, wellness_page], position="top")
navigation.run()
