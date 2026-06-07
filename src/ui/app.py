"""Streamlit Web UI for Global Scholarship Scout."""

import json
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

try:
    import streamlit as st
except ImportError:
    print("Streamlit not installed. Install with: uv pip install streamlit")
    sys.exit(1)

from src.config import settings
from src.storage.database import init_db
from src.storage.manager import StorageManager
from src.search.filter_engine import FilterEngine

# Page config
st.set_page_config(
    page_title="Scholarship Scout",
    page_icon="??",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Initialize
@st.cache_resource
def get_storage_manager():
    init_db(settings.db_path_resolved)
    return StorageManager(settings.db_path_resolved)

@st.cache_resource
def get_filter_engine():
    init_db(settings.db_path_resolved)
    return FilterEngine(settings.db_path_resolved)


def main():
    sm = get_storage_manager()
    engine = get_filter_engine()

    st.title("?? Global Scholarship Scout")
    st.caption("AI-powered scholarship discovery engine")

    # ---- Sidebar ----
    with st.sidebar:
        st.header("?? Filters")

        level = st.multiselect(
            "Academic Level",
            ["bachelor", "master", "phd", "postdoc", "short_course"],
            default=[],
        )

        funding_type = st.selectbox(
            "Funding Type",
            ["Any", "full", "partial", "tuition_only", "stipend_only", "travel"],
            index=0,
        )

        country = st.text_input("Country (ISO code)", placeholder="e.g. DE, US, JP")

        deadline_days = st.number_input(
            "Deadline within (days)",
            min_value=0, max_value=365, value=0,
            help="0 = no deadline filter",
        )

        min_funding = st.number_input(
            "Min Funding (USD)",
            min_value=0, max_value=500000, value=0, step=1000,
        )

        st.divider()
        st.header("?? Profile")

        # Profile selector
        profiles = sm.list_profiles()
        profile_names = {p["id"]: p["name"] for p in profiles}
        profile_names[0] = "None"

        selected_profile = st.selectbox(
            "Active Profile",
            options=list(profile_names.keys()),
            format_func=lambda x: profile_names.get(x, "None"),
        )

        if selected_profile and selected_profile != 0:
            profile = sm.get_profile(selected_profile)
            if profile:
                st.caption(f"**{profile['name']}** | {profile['current_level']} | {profile['nationality']}")

        st.divider()
        st.header("?? Database")
        status = sm.get_status()
        st.metric("Scholarships", status["total_scholarships"])
        st.metric("Sources", len(status["by_source"]))
        st.metric("Quarantined", status["quarantined"])

    # ---- Main Content ----
    tab1, tab2, tab3 = st.tabs(["?? Search", "?? Saved", "?? Settings"])

    with tab1:
        query = st.text_input(
            "Search scholarships",
            placeholder="e.g. fully funded master computer science Germany",
        )

        if st.button("Search", type="primary") or query:
            results, total = engine.search(
                query=query,
                levels=level if level else None,
                funding_type=funding_type if funding_type != "Any" else None,
                countries_of_study=[country.upper()] if country else None,
                deadline_within_days=deadline_days if deadline_days > 0 else None,
                min_funding_usd=min_funding if min_funding > 0 else None,
                limit=50,
            )

            st.subheader(f"Results ({total} found, showing {len(results)})")

            if not results:
                st.info("No scholarships found. Try adjusting your filters.")
            else:
                for i, r in enumerate(results):
                    with st.expander(
                        f"**{r.get('title', 'Untitled')}** ? {r.get('funding_type', 'unknown').title()}",
                        expanded=(i < 3),
                    ):
                        col1, col2, col3 = st.columns(3)
                        with col1:
                            st.write(f"**Source:** {r.get('source_domain', 'N/A')}")
                            levels = r.get("levels", "[]")
                            if isinstance(levels, str):
                                try:
                                    levels = json.loads(levels)
                                except:
                                    pass
                            st.write(f"**Level:** {', '.join(levels) if isinstance(levels, list) else levels}")
                            st.write(f"**Funding:** {r.get('funding_type', 'N/A')}")
                        with col2:
                            countries = r.get("countries_of_study", "[]")
                            if isinstance(countries, str):
                                try:
                                    countries = json.loads(countries)
                                except:
                                    pass
                            st.write(f"**Country:** {', '.join(countries) if isinstance(countries, list) else countries}")
                            st.write(f"**Deadline:** {r.get('deadline', 'N/A') or 'N/A'}")
                            st.write(f"**GPA Req:** {r.get('gpa_requirement', 'N/A') or 'N/A'}")
                        with col3:
                            if r.get("ielts_min"):
                                st.write(f"**IELTS:** {r['ielts_min']}")
                            if r.get("toefl_min"):
                                st.write(f"**TOEFL:** {r['toefl_min']}")
                            if r.get("funding_amount_usd"):
                                st.write(f"**Amount:** ${r['funding_amount_usd']:,}")
                            st.write(f"[Apply]({r.get('application_url', r.get('source_url', '#'))})")

                        desc = r.get("description", "")
                        if desc and len(desc) > 10:
                            st.text(desc[:500] + ("..." if len(desc) > 500 else ""))

    with tab2:
        st.subheader("Saved Scholarships")
        if selected_profile and selected_profile != 0:
            saved = sm.list_saved(selected_profile)
            if not saved:
                st.info("No saved scholarships yet. Use the Search tab to find and save scholarships.")
            else:
                for s in saved:
                    st.write(f"- **{s.get('title', 'Untitled')}** ? Deadline: {s.get('deadline', 'N/A')}")
        else:
            st.info("Select a profile in the sidebar to view saved scholarships.")

    with tab3:
        st.subheader("Settings")
        st.write(f"**LLM Provider:** {settings.llm_provider}")
        st.write(f"**Database:** {settings.db_path}")
        st.write(f"**Semantic Search:** {'Enabled' if settings.enable_semantic_search else 'Disabled'}")

        st.divider()
        st.write("**Configure LLM API Key**")
        provider = st.selectbox("Provider", ["claude", "openai", "gemini"])
        api_key = st.text_input("API Key", type="password")
        if st.button("Save API Key") and api_key:
            env_path = Path(".env")
            content = env_path.read_text() if env_path.exists() else Path(".env.example").read_text()
            key_map = {"claude": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY", "gemini": "GOOGLE_API_KEY"}
            env_key = key_map.get(provider, "")
            if env_key:
                import re
                pattern = rf"^{env_key}=.*$"
                if re.search(pattern, content, re.MULTILINE):
                    content = re.sub(pattern, f"{env_key}={api_key}", content, flags=re.MULTILINE)
                else:
                    content += f"\n{env_key}={api_key}"
                env_path.write_text(content, encoding="utf-8")
                st.success(f"{env_key} saved to .env")


if __name__ == "__main__":
    main()
