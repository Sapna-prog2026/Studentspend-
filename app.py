import streamlit as st
import pandas as pd
from datetime import date
from supabase import create_client
from supabase.lib.client_options import ClientOptions

# ---------------- CONFIG ----------------

st.set_page_config(
    page_title="StudentSpend",
    page_icon="💚",
    layout="wide"
)

CATEGORIES = [
    "Food", "Travel", "Education", "Hostel/Rent",
    "Shopping", "Entertainment", "Health",
    "Bills", "Personal", "Other"
]

INCOME_SOURCES = [
    "Pocket Money", "Parents", "Scholarship",
    "Part-time Work", "Gift", "Freelancing", "Other"
]

# ---------------- SUPABASE ----------------

def get_supabase():
    # Keep an authenticated Supabase client per Streamlit browser session.
    # Do not share one cached authenticated client across different users.
    if "supabase_client" not in st.session_state:
        url = st.secrets["SUPABASE_URL"]
        key = st.secrets["SUPABASE_ANON_KEY"]
        st.session_state.supabase_client = create_client(
            url,
            key,
            options=ClientOptions(
                postgrest_client_timeout=20,
                storage_client_timeout=20
            )
        )
    return st.session_state.supabase_client

try:
    supabase = get_supabase()
except Exception:
    st.error(
        "Supabase is not configured yet. Add SUPABASE_URL and "
        "SUPABASE_ANON_KEY in Streamlit secrets. See README.md."
    )
    st.stop()

# ---------------- AUTH ----------------

if "user" not in st.session_state:
    st.session_state.user = None

if "auth_client" not in st.session_state:
    st.session_state.auth_client = None

def show_auth():
    st.title("💚 StudentSpend")
    st.subheader("Your Money, Your Control")
    st.write("Sign in or create an account to manage your money securely.")

    login_tab, signup_tab = st.tabs(["Login", "Create account"])

    with login_tab:
        with st.form("login_form"):
            email = st.text_input("Email address", key="login_email")
            password = st.text_input("Password", type="password", key="login_password")
            submitted = st.form_submit_button("Login", use_container_width=True)
        if submitted:
            if not email.strip() or not password:
                st.error("Enter your email and password.")
            else:
                try:
                    response = supabase.auth.sign_in_with_password(
                        {"email": email.strip(), "password": password}
                    )
                    st.session_state.user = response.user
                    st.session_state.auth_client = supabase
                    st.success("Login successful!")
                    st.rerun()
                except Exception:
                    st.error("Login failed. Check your email and password.")

    with signup_tab:
        with st.form("signup_form"):
            name = st.text_input("Your name")
            email = st.text_input("Email address", key="signup_email")
            password = st.text_input("Create password", type="password", key="signup_password")
            confirm = st.text_input("Confirm password", type="password")
            submitted = st.form_submit_button("Create account", use_container_width=True)
        if submitted:
            if not name.strip() or not email.strip() or not password:
                st.error("Please fill in all fields.")
            elif password != confirm:
                st.error("Passwords do not match.")
            elif len(password) < 8:
                st.error("Use a password with at least 8 characters.")
            else:
                try:
                    response = supabase.auth.sign_up({
                        "email": email.strip(),
                        "password": password,
                        "options": {"data": {"full_name": name.strip()}}
                    })
                    if response.session:
                        st.session_state.user = response.user
                        st.session_state.auth_client = supabase
                        st.success("Account created!")
                        st.rerun()
                    else:
                        st.success(
                            "Account created. Check your email for a confirmation link, "
                            "then return here and log in."
                        )
                except Exception:
                    st.error("Signup failed. This email may already be registered.")

if st.session_state.user is None:
    show_auth()
    st.stop()

user = st.session_state.user
user_id = user.id

# ---------------- DATABASE HELPERS ----------------

def get_transactions():
    result = (
        supabase.table("transactions")
        .select("*")
        .eq("user_id", user_id)
        .order("trans_date", desc=True)
        .order("id", desc=True)
        .execute()
    )
    return pd.DataFrame(result.data or [])

def add_transaction(amount, category, description, trans_date, trans_type):
    supabase.table("transactions").insert({
        "user_id": user_id,
        "amount": float(amount),
        "category": category,
        "description": description,
        "trans_date": trans_date.isoformat(),
        "trans_type": trans_type
    }).execute()

def delete_transaction(transaction_id):
    (
        supabase.table("transactions")
        .delete()
        .eq("id", int(transaction_id))
        .eq("user_id", user_id)
        .execute()
    )

def get_goals():
    result = (
        supabase.table("goals")
        .select("*")
        .eq("user_id", user_id)
        .order("id")
        .execute()
    )
    return pd.DataFrame(result.data or [])

def add_goal(name, target):
    supabase.table("goals").insert({
        "user_id": user_id,
        "goal_name": name,
        "target": float(target),
        "saved": 0
    }).execute()

def update_goal(goal_id, saved):
    (
        supabase.table("goals")
        .update({"saved": float(saved)})
        .eq("id", int(goal_id))
        .eq("user_id", user_id)
        .execute()
    )

def get_setting(key, default=""):
    result = (
        supabase.table("settings")
        .select("value")
        .eq("user_id", user_id)
        .eq("setting", key)
        .limit(1)
        .execute()
    )
    return result.data[0]["value"] if result.data else default

def save_setting(key, value):
    supabase.table("settings").upsert({
        "user_id": user_id,
        "setting": key,
        "value": str(value)
    }, on_conflict="user_id,setting").execute()

# ---------------- DESIGN ----------------

st.markdown("""
<style>
.stApp { background-color: #F5F8F5; }
h1, h2, h3 { color: #183D32; }
div[data-testid="stMetric"] {
    background: white;
    padding: 18px;
    border-radius: 14px;
    border: 1px solid #DDE8DF;
}
.stButton button, .stFormSubmitButton button { border-radius: 10px; }
</style>
""", unsafe_allow_html=True)

# ---------------- SIDEBAR ----------------

st.sidebar.title("💚 StudentSpend")
st.sidebar.caption("Your Money, Your Control")
st.sidebar.caption(f"Signed in: {user.email}")

page = st.sidebar.radio(
    "Navigate",
    [
        "Dashboard",
        "Add Transaction",
        "Transaction History",
        "Budget Planner",
        "Savings Goals",
        "Reports"
    ]
)

if st.sidebar.button("Log out", use_container_width=True):
    try:
        supabase.auth.sign_out()
    finally:
        st.session_state.user = None
        st.session_state.auth_client = None
        st.rerun()

st.sidebar.divider()
st.sidebar.caption("Made for students 🎓")

# ---------------- DATA ----------------

df = get_transactions()
today = date.today()
current_month = today.strftime("%Y-%m")

if not df.empty:
    df["trans_date"] = pd.to_datetime(df["trans_date"])
    month_df = df[df["trans_date"].dt.strftime("%Y-%m") == current_month]
    income = month_df.loc[month_df["trans_type"] == "Income", "amount"].sum()
    expenses = month_df.loc[month_df["trans_type"] == "Expense", "amount"].sum()
else:
    month_df = pd.DataFrame()
    income = 0.0
    expenses = 0.0

balance = income - expenses

# ---------------- DASHBOARD ----------------

if page == "Dashboard":
    st.title("Welcome to StudentSpend 👋")
    st.write("Your student-friendly money management dashboard.")

    col1, col2, col3 = st.columns(3)
    col1.metric("Money Received", f"₹{income:,.2f}")
    col2.metric("Money Spent", f"₹{expenses:,.2f}")
    col3.metric("Net Balance", f"₹{balance:,.2f}")

    st.divider()
    st.subheader("📊 Your Spending Overview")

    if not month_df.empty:
        expense_data = month_df[month_df["trans_type"] == "Expense"]
        if not expense_data.empty:
            category_data = expense_data.groupby("category")["amount"].sum()
            st.bar_chart(category_data)
        else:
            st.info("No expenses recorded this month.")
    else:
        st.info("Start by adding your first transaction!")

    st.subheader("🕒 Recent Transactions")
    if not df.empty:
        st.dataframe(
            df[["trans_date", "trans_type", "category", "amount", "description"]].head(5),
            use_container_width=True,
            hide_index=True
        )
    else:
        st.info("Your transactions will appear here.")

# ---------------- ADD TRANSACTION ----------------

elif page == "Add Transaction":
    st.title("➕ Add Transaction")
    st.write("Record money received or money spent.")

    transaction_type = st.radio(
        "Transaction Type", ["Expense", "Income"], horizontal=True
    )
    category_options = INCOME_SOURCES if transaction_type == "Income" else CATEGORIES

    with st.form("transaction_form"):
        amount = st.number_input("Amount (₹)", min_value=0.01, step=10.0, format="%.2f")
        category = st.selectbox("Category", category_options)
        description = st.text_input("Description", placeholder="Example: Lunch at college")
        trans_date = st.date_input("Transaction Date", value=today, max_value=today)
        submitted = st.form_submit_button("Save Transaction", use_container_width=True)

    if submitted:
        try:
            add_transaction(amount, category, description.strip(), trans_date, transaction_type)
            st.success("Transaction saved successfully! 💚")
            st.rerun()
        except Exception as error:
            st.error(f"Could not save transaction: {error}")

# ---------------- HISTORY ----------------

elif page == "Transaction History":
    st.title("📚 Transaction History")

    if not df.empty:
        display_df = df.copy()
        display_df["trans_date"] = pd.to_datetime(display_df["trans_date"])

        selected_month = st.selectbox(
            "Select Month",
            ["All"] + sorted(
                display_df["trans_date"].dt.strftime("%Y-%m").unique().tolist(),
                reverse=True
            )
        )

        filtered = display_df.copy()
        if selected_month != "All":
            filtered = filtered[
                filtered["trans_date"].dt.strftime("%Y-%m") == selected_month
            ]

        visible_columns = [
            col for col in ["id", "trans_date", "trans_type", "category", "amount", "description"]
            if col in filtered.columns
        ]
        st.dataframe(filtered[visible_columns], use_container_width=True, hide_index=True)

        st.subheader("Delete Transaction")
        if not filtered.empty:
            selected_id = st.selectbox("Select transaction ID", filtered["id"].tolist())
            if st.button("Delete Selected Transaction"):
                delete_transaction(selected_id)
                st.success("Transaction deleted.")
                st.rerun()
        else:
            st.info("No transactions for this month.")
    else:
        st.info("No transactions available.")

# ---------------- BUDGET ----------------

elif page == "Budget Planner":
    st.title("🎯 Budget Planner")
    default_budget = float(get_setting("monthly_budget", "3000"))

    budget = st.number_input(
        "Monthly Spending Budget (₹)",
        min_value=0.0,
        value=default_budget,
        step=100.0
    )

    if st.button("Save Budget"):
        save_setting("monthly_budget", budget)
        st.success("Budget saved!")

    remaining = budget - expenses
    col1, col2 = st.columns(2)
    col1.metric("Budget", f"₹{budget:,.2f}")
    col2.metric("Remaining", f"₹{remaining:,.2f}")

    if budget > 0:
        st.progress(min(expenses / budget, 1.0))
        if expenses > budget:
            st.warning("You have exceeded your monthly budget!")
        else:
            st.success("You are within your budget.")

# ---------------- SAVINGS GOALS ----------------

elif page == "Savings Goals":
    st.title("🌱 Savings Goals")

    with st.form("goal_form"):
        goal_name = st.text_input("Goal Name", placeholder="Example: Buy a laptop")
        target = st.number_input("Target Amount (₹)", min_value=1.0, step=100.0)
        goal_submitted = st.form_submit_button("Create Goal")

    if goal_submitted:
        if goal_name.strip():
            try:
                add_goal(goal_name.strip(), target)
                st.success("Savings goal created!")
                st.rerun()
            except Exception as error:
                st.error(f"Could not create goal: {error}")
        else:
            st.error("Please enter a goal name.")

    goals = get_goals()
    if not goals.empty:
        st.subheader("My Goals")
        for _, goal in goals.iterrows():
            st.markdown(f"### 🎯 {goal['goal_name']}")
            saved = float(goal["saved"])
            target_amount = float(goal["target"])
            st.write(f"Saved ₹{saved:,.2f} of ₹{target_amount:,.2f}")
            st.progress(min(saved / target_amount, 1.0))

            new_saved = st.number_input(
                "Update total savings (₹)",
                min_value=0.0,
                value=saved,
                key=f"goal_{int(goal['id'])}"
            )
            if st.button("Update Goal", key=f"update_{int(goal['id'])}"):
                update_goal(int(goal["id"]), new_saved)
                st.success("Goal updated!")
                st.rerun()
    else:
        st.info("Create your first savings goal above.")

# ---------------- REPORTS ----------------

elif page == "Reports":
    st.title("📈 Monthly Reports")

    if not df.empty:
        report_df = df.copy()
        report_df["trans_date"] = pd.to_datetime(report_df["trans_date"])
        report_df["Month"] = report_df["trans_date"].dt.strftime("%Y-%m")

        report = report_df.pivot_table(
            index="Month",
            columns="trans_type",
            values="amount",
            aggfunc="sum",
            fill_value=0
        )

        st.subheader("Income vs Expenses")
        st.bar_chart(report)

        expenses_df = report_df[report_df["trans_type"] == "Expense"]
        if not expenses_df.empty:
            st.subheader("Expense Categories")
            category_report = expenses_df.groupby("category")["amount"].sum()
            st.bar_chart(category_report)

        csv = report_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            "Download Transaction Report (CSV)",
            data=csv,
            file_name="studentspend_report.csv",
            mime="text/csv"
        )
    else:
        st.info("Add transactions to generate reports.")

# ---------------- FOOTER ----------------

st.divider()
st.caption("StudentSpend 💚 | Track wisely. Save steadily. Built for students.")
