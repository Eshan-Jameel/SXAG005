"""Utility module for Streamlit UI styling."""
import streamlit as st

def apply_custom_design() -> None:
    """Injects custom CSS into the Streamlit app for a premium UI."""
    st.markdown("""
    <style>
    .stApp {
        background: radial-gradient(circle at 10% 20%, rgb(14, 14, 14) 0%, rgb(24, 24, 24) 90%);
        color: #E2E8F0;
    }
    .stChatMessage {
        background: rgba(255, 255, 255, 0.03);
        border-radius: 12px;
        border: 1px solid rgba(255, 255, 255, 0.08);
        backdrop-filter: blur(12px);
        margin-bottom: 10px;
        padding: 12px;
    }
    .stButton>button {
        background: linear-gradient(90deg, #3b82f6 0%, #8b5cf6 100%);
        border: none;
        color: white;
        transition: 0.3s ease;
        border-radius: 8px;
        font-weight: 600;
    }
    .stButton>button:hover {
        transform: scale(1.02);
        box-shadow: 0px 0px 15px rgba(139, 92, 246, 0.5);
    }
    [data-testid="stSidebar"] {
        background-color: rgba(10, 10, 10, 0.8) !important;
        border-right: 1px solid rgba(255, 255, 255, 0.1);
    }
    .conflict-alert {
        padding: 12px;
        background-color: rgba(239, 68, 68, 0.1);
        border-left: 4px solid #ef4444;
        border-radius: 4px;
        margin-bottom: 10px;
    }
    </style>
    """, unsafe_allow_html=True)
