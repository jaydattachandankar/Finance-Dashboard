import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(
    page_title="FinPulse Pro | Applied Finance Dashboard",
    page_icon="📊",
    layout="wide"
)

# Remove extra top/side padding
st.markdown(
    """
    <style>
        .block-container { padding-top: 0.5rem; padding-bottom: 0rem; padding-left: 0.5rem; padding-right: 0.5rem; }
        header { visibility: hidden; }
    </style>
    """,
    unsafe_allow_html=True
)

with open("templates/index.html", "r", encoding="utf-8") as f:
    html_content = f.read()

components.html(html_content, height=1100, scrolling=True)