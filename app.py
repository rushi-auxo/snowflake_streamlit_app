import streamlit as st
import requests
import json
import logging
from snowflake.snowpark import Session
from typing import Optional

# ---------------------------
# 🔹 Streamlit Config
# ---------------------------
st.set_page_config(page_title="❄️ Snowflake + AuxoAI Explorer", layout="wide")
logging.basicConfig(level=logging.INFO)

# ---------------------------
# 🔹 Load Secrets
# ---------------------------
if "snowflake" not in st.secrets or "auxoai" not in st.secrets:
    st.error("❌ Secrets not configured. Please add them in `.streamlit/secrets.toml` or Streamlit Cloud Secrets.")
    st.stop()

sf_cfg = st.secrets["snowflake"]
auxo_cfg = st.secrets["auxoai"]

# ---------------------------
# 🔹 Snowflake Session Builder
# ---------------------------
def build_sf_session() -> Optional[Session]:
    try:
        session = Session.builder.configs(dict(sf_cfg)).create()
        return session
    except Exception as e:
        st.warning(f"⚠️ Running in demo mode (Snowflake not connected): {e}")
        return None

SESSION = build_sf_session()

# ---------------------------
# 🔹 AuxoAI API Caller
# ---------------------------
def call_auxoai_api(query: str) -> dict:
    url = f"https://ai.auxoai.com/v1/projects/{auxo_cfg['project_id']}/solutions/{auxo_cfg['solution_id']}/query"

    headers = {
        "Authorization": f"Bearer {auxo_cfg['auth_token']}",
        "Content-Type": "application/json"
    }

    payload = {
        "input": query,
        "session_id": auxo_cfg["session_id"],
        "user_id": auxo_cfg["user_id"]
    }

    try:
        resp = requests.post(url, headers=headers, data=json.dumps(payload), timeout=30)
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        logging.error(f"AuxoAI API error: {e}")
        return {"error": str(e)}

# ---------------------------
# 🔹 Layout: Sidebar + Two Columns
# ---------------------------
with st.sidebar:
    st.header("⚙️ Controls")
    st.markdown("Use this panel to run queries and explore.")
    aux_query = st.text_area("💬 Ask AuxoAI:", "Show me last 10 rows")
    run_btn = st.button("▶️ Run Query")

# Create two columns: left = AuxoAI, right = Snowflake
col1, col2 = st.columns([2, 2])

# ---------------------------
# 🔹 Left Pane: AuxoAI Responses
# ---------------------------
with col1:
    st.subheader("🤖 AuxoAI Response")

    if run_btn and aux_query.strip():
        with st.spinner("Querying AuxoAI..."):
            response = call_auxoai_api(aux_query)

        if "error" in response:
            st.error(response["error"])
        else:
            # Show raw JSON
            with st.expander("📦 Raw Response", expanded=False):
                st.json(response)

            # Pretty results if available
            if "result" in response:
                result = response["result"]
                if isinstance(result, dict) and "rows" in result:
                    st.dataframe(result["rows"], use_container_width=True)
                else:
                    st.write(result)
    else:
        st.info("Enter a query in the sidebar and click ▶️ Run Query.")

# ---------------------------
# 🔹 Right Pane: Snowflake Explorer
# ---------------------------
with col2:
    st.subheader("❄️ Snowflake Explorer & Executor")

    if SESSION is None:
        st.info("Not connected to Snowflake. Running in demo mode.")
    else:
        try:
            meta = SESSION.sql(
                "select current_account() as acct, current_region() as region, "
                "current_warehouse() as wh, current_database() as db, current_schema() as sch"
            ).to_pandas()
            st.write("🔑 Connection Info", meta)

            query_input = st.text_area("Run SQL on Snowflake:", "SELECT CURRENT_DATE, CURRENT_VERSION();")
            if st.button("▶️ Execute SQL"):
                with st.spinner("Running query..."):
                    df = SESSION.sql(query_input).to_pandas()
                    st.dataframe(df, use_container_width=True)

        except Exception as e:
            st.error(f"❌ Snowflake query failed: {e}")
