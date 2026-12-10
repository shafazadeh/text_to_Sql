
import httpx
import streamlit as st

from pathlib import Path
API_URL = "http://127.0.0.1:8000"


st.set_page_config(
    page_title="Database Assistant",
    page_icon="🗄️",
    layout="wide",
)
css_path = Path(__file__).parent / "styles.css"

st.markdown(
    f"<style>{css_path.read_text(encoding='utf-8')}</style>",
    unsafe_allow_html=True,
)

# -----------------------------------
# Session State
# -----------------------------------

if "messages" not in st.session_state:
    st.session_state.messages = []

if "query_id" not in st.session_state:
    st.session_state.query_id = ""

if "role" not in st.session_state:
    st.session_state.role = "Viewer"


def reset_session():
    st.session_state.messages = []
    st.session_state.query_id = ""


# -----------------------------------
# Sidebar
# -----------------------------------

with st.sidebar:

    st.title("⚙️ Settings")

    role = st.selectbox(
        "User role",
        ["Viewer", "Analyst", "Approver"],
        key="role",
        on_change=reset_session,
    )

    token = st.text_input(
        "API Token",
        type="password",
        key="api_token",
        on_change=reset_session,
    )

    st.divider()

    st.caption("Backend")
    st.code(API_URL)

    if st.button(
        "Check connection",
        use_container_width=True
    ):

        try:
            response = httpx.get(
                f"{API_URL}/health",
                timeout=5
            )

            response.raise_for_status()

            st.success("Backend is running")

        except httpx.HTTPError:
            st.error("Backend is unavailable")

    st.divider()

    if st.button(
        "Clear conversation",
        use_container_width=True
    ):
        reset_session()
        st.rerun()


# -----------------------------------
# API Client
# -----------------------------------

def api_request(
    method: str,
    endpoint: str,
    payload: dict | None = None,
):

    try:

        response = httpx.request(
            method=method,
            url=f"{API_URL}{endpoint}",
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/json",
            },
            json=payload,
            timeout=180,
        )

        response.raise_for_status()

        return response.json()

    except httpx.HTTPStatusError as exc:

        status = exc.response.status_code

        error_messages = {
            401: "Token نامعتبر است.",
            403: "شما مجوز انجام این عملیات را ندارید.",
            404: "درخواست موردنظر یافت نشد.",
            409: "این درخواست دیگر قابل تأیید نیست.",
            410: "مهلت تأیید درخواست به پایان رسیده است.",
            429: "تعداد درخواست‌ها بیش از حد مجاز است.",
        }

        st.error(
            error_messages.get(
                status,
                f"API Error: {status}"
            )
        )

    except httpx.TimeoutException:
        st.error("زمان انتظار برای پاسخ سرور به پایان رسید.")

    except httpx.RequestError:
        st.error("ارتباط با Backend برقرار نشد.")

    return None


# -----------------------------------
# Response Renderer
# -----------------------------------

def render_response(data: dict):

    status = data.get("status", "unknown")
    query_id = data.get("query_id", "")
    analysis = data.get("analysis", "")
    results = data.get("results", [])
    sql = data.get("sql_query", "")
    source = data.get("analysis_source", "none")

    if status == "pending_approval":

        st.warning(
            "این درخواست نیازمند تأیید انسانی است."
        )

        st.caption("Query ID")
        st.code(query_id)

        return

    if status in ("processing", "created"):
        st.info("درخواست در حال پردازش است.")
        return

    if status == "rejected":
        st.error("درخواست توسط تأییدکننده رد شد.")
        return

    if status == "expired":
        st.error("مهلت تأیید درخواست به پایان رسیده است.")
        return

    if status == "failed":
        st.error("درخواست با موفقیت انجام نشد.")
        return

    if status != "completed":
        st.info(f"Status: {status}")
        return

    if analysis:
        st.markdown(
            analysis,
            unsafe_allow_html=False,
        )

    if results:

        st.subheader("نتایج دیتابیس")

        st.dataframe(
            results,
            use_container_width=True,
            hide_index=True,
        )

    if sql:

        with st.expander("Generated SQL"):
            st.code(sql, language="sql")

    col1, col2, col3 = st.columns(3)

    col1.metric("Rows", len(results))
    col2.metric("Status", status)
    col3.metric("Analysis", source)

    if query_id:
        with st.expander("Query information"):
            st.code(query_id)


# -----------------------------------
# Application Header
# -----------------------------------

st.title("🗄️ Database Assistant")

st.caption(
    "Secure Text-to-SQL with LangChain, "
    "LangGraph and Human-in-the-Loop"
)


if not token:

    st.info("ابتدا API Token را در بخش Settings وارد کنید.")

    st.stop()


# -----------------------------------
# Approver Dashboard
# -----------------------------------

if role == "Approver":

    st.header("Human Approval")

    st.write(
        "درخواست‌های حساس منتظر تأیید انسانی"
    )

    st.button("Refresh approvals")

    approvals = api_request(
        "GET",
        "/approvals",
    )

    if approvals is not None:

        if not approvals:
            st.info("درخواستی برای تأیید وجود ندارد.")

        for approval in approvals:

            query_id = approval["query_id"]

            with st.container(border=True):

                st.caption(
                    f"Requester: {approval['requester_id']}"
                )

                st.write(approval["question"])

                st.code(
                    approval["sql_query"],
                    language="sql",
                )

                st.caption(f"Query ID: {query_id}")

                col1, col2 = st.columns(2)

                with col1:

                    if st.button(
                        "✅ Approve",
                        key=f"approve-{query_id}",
                        use_container_width=True,
                    ):

                        result = api_request(
                            "POST",
                            f"/approvals/{query_id}/approve",
                        )

                        if result is not None:

                            st.session_state.approval_notice = (
                                result.get("status", "unknown")
                            )

                            st.rerun()

                with col2:

                    if st.button(
                        "❌ Reject",
                        key=f"reject-{query_id}",
                        use_container_width=True,
                    ):

                        result = api_request(
                            "POST",
                            f"/approvals/{query_id}/reject",
                        )

                        if result is not None:

                            st.session_state.approval_notice = (
                                result.get("status", "unknown")
                            )

                            st.rerun()

    if "approval_notice" in st.session_state:

        st.info(
            "Approval result: "
            + st.session_state.pop("approval_notice")
        )

    st.stop()


# -----------------------------------
# Query Status
# -----------------------------------

with st.expander("پیگیری درخواست قبلی"):

    query_id = st.text_input(
        "Query ID",
        key="query_id",
    )

    if st.button("Get result"):

        if query_id.strip():

            result = api_request(
                "GET",
                f"/queries/{query_id.strip()}",
            )

            if result is not None:

                # Update the existing response
                # instead of duplicating it.

                updated = False

                for message in st.session_state.messages:

                    if message["role"] != "assistant":
                        continue

                    previous = message["content"]

                    if previous.get("query_id") == query_id:

                        message["content"] = result
                        updated = True
                        break

                if not updated:

                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": result,
                    })


# -----------------------------------
# Conversation History
# -----------------------------------

for message in st.session_state.messages:

    with st.chat_message(message["role"]):

        if message["role"] == "user":

            st.text(message["content"])

        else:

            render_response(message["content"])


# -----------------------------------
# Chat Input
# -----------------------------------

question = st.chat_input(
    "سؤال خود را درباره دیتابیس وارد کنید..."
)

if question:

    st.session_state.messages.append({
        "role": "user",
        "content": question,
    })

    with st.chat_message("user"):
        st.text(question)

    with st.chat_message("assistant"):

        with st.spinner("در حال پردازش سؤال..."):

            result = api_request(
                method="POST",
                endpoint="/queries",
                payload={
                    "question": question
                },
            )

        if result is not None:

            st.session_state.messages.append({
                "role": "assistant",
                "content": result,
            })

            render_response(result)
