import streamlit as st
import pandas as pd
import datetime
import plotly.express as px
from db_config import get_connection

# Page config
st.set_page_config(page_title="Expense Tracker 🇮🇳", layout="centered")
st.title("💸 Expense Tracker")

# DB connection
conn = get_connection()
cursor = conn.cursor()

# --- Helper Functions ---
def fetch_options(query):
    cursor.execute(query)
    return cursor.fetchall()

def login(phone_no, password):
    cursor.execute("SELECT user_id, user_name, monthly_limit FROM Users WHERE phone_no = :1 AND password = :2", (phone_no, password))
    return cursor.fetchone()

def register(user_name, phone_no, password):
    try:
        cursor.execute("INSERT INTO Users (user_name, phone_no, password) VALUES (:1, :2, :3)", (user_name, phone_no, password))
        conn.commit()
        return True
    except:
        return False

def get_expenses(user_id):
    cursor.execute("""
        SELECT e.expense_id, e.description, c.category_name, e.amount,
               p.payment_type, TO_CHAR(e.expense_date, 'DD-MM-YYYY')
        FROM Expenses e
        JOIN Categories c ON e.category_id = c.category_id
        JOIN Payment_Methods p ON e.payment_id = p.payment_id
        WHERE e.user_id = :1
        ORDER BY e.expense_id DESC
    """, (user_id,))
    return cursor.fetchall()

# --- Login/Register ---
if 'user_id' not in st.session_state:
    tab1, tab2 = st.tabs(["🔐 Login", "📝 Register"])

    with tab1:
        st.subheader("Log In")
        phone_no = st.text_input("Phone Number", key="login_phone")
        password = st.text_input("Password", type="password", key="login_pass")
        if st.button("Log In"):
            user = login(phone_no, password)
            if user:
                st.session_state.user_id = user[0]
                st.session_state.user_name = user[1]
                st.session_state.monthly_limit = user[2] if user[2] else 0.0
                st.success(f"Welcome {user[1]}!")
                st.rerun()
            else:
                st.error("Invalid phone number or password.")

    with tab2:
        st.subheader("Register")
        name = st.text_input("Full Name", key="register_name")
        reg_phone = st.text_input("Phone Number", key="register_phone")
        reg_pass = st.text_input("Password", type="password", key="register_pass")
        if st.button("Register"):
            if register(name, reg_phone, reg_pass):
                st.success("Registered successfully! Please log in.")
            else:
                st.error("Phone number already exists or invalid input.")

# --- Logged-in UI ---
if 'user_id' in st.session_state:
    st.success(f"Logged in as {st.session_state.user_name}")

    # Sidebar for limit
    st.sidebar.header("💼 Monthly Limit")
    st.sidebar.info(f"Your current limit: ₹{st.session_state.monthly_limit:,.2f}")
    new_limit = st.sidebar.number_input("Set Monthly Limit (₹)", value=st.session_state.monthly_limit, min_value=0.00, step=100.00, format="%.2f")
    if st.sidebar.button("Update Limit"):
        cursor.execute("UPDATE Users SET monthly_limit = :1 WHERE user_id = :2", (new_limit, st.session_state.user_id))
        conn.commit()
        st.session_state.monthly_limit = new_limit
        st.success("Monthly limit updated.")

    categories = fetch_options("SELECT category_id, category_name FROM Categories")
    unique_categories = list(dict.fromkeys(categories))
    payments = fetch_options("SELECT payment_id, payment_type FROM Payment_Methods")

    st.subheader("➕ Add Expense")
    col1, col2 = st.columns(2)
    with col1:
        category_id = st.selectbox("Category", unique_categories, format_func=lambda x: x[1])
        amount = st.number_input("Amount (₹)", min_value=0.01, format="%.2f")
    with col2:
        payment_id = st.selectbox("Payment Method", payments, format_func=lambda x: x[1])
        expense_date = st.date_input("Expense Date", value=datetime.date.today())

    description = st.text_input("Description", key="add_desc")

    if st.button("Add Expense"):
        cursor.execute("""
            INSERT INTO Expenses (amount, expense_date, description, user_id, category_id, payment_id)
            VALUES (:1, :2, :3, :4, :5, :6)
        """, (amount, expense_date, description, st.session_state.user_id, category_id[0], payment_id[0]))
        conn.commit()
        st.success("Expense added!")
        st.rerun()

    # View Expenses
    st.subheader("📂 View & Manage Expenses")
    rows = get_expenses(st.session_state.user_id)
    df = pd.DataFrame(rows, columns=["ID", "Description", "Category", "Amount (₹)", "Payment", "Date"])
    df["Date_obj"] = pd.to_datetime(df["Date"], format="%d-%m-%Y")

    with st.expander("🔎 Filter by Date Range"):
        start_date = st.date_input("Start Date", datetime.date.today().replace(day=1))
        end_date = st.date_input("End Date", datetime.date.today())
        filtered_df = df[(df["Date_obj"].dt.date >= start_date) & (df["Date_obj"].dt.date <= end_date)]

    # Display with S.No
    display_df = filtered_df.drop(columns=["ID", "Date_obj"]).reset_index(drop=True)
    display_df.index += 1
    display_df.index.name = "S.No"
    st.dataframe(display_df)

    # Monthly Summary
    this_month = datetime.date.today().month
    this_month_df = filtered_df[filtered_df["Date_obj"].dt.month == this_month]
    monthly_total = this_month_df["Amount (₹)"].sum()
    st.info(f"📅 This Month's Spending: ₹{monthly_total:,.2f}")

    # Check against limit
    if st.session_state.monthly_limit > 0:
        if monthly_total > st.session_state.monthly_limit:
            st.error("⚠️ You've exceeded your monthly limit!")
        else:
            remaining = st.session_state.monthly_limit - monthly_total
            st.success(f"🟢 You are ₹{remaining:,.2f} under your limit.")

    # Edit/Delete Section
    st.subheader("✏️ Edit or 🗑️ Delete an Expense")
    if not filtered_df.empty:
        filtered_df = filtered_df.reset_index(drop=True)
        filtered_df["SelectLabel"] = (filtered_df.index + 1).astype(str) + ". " + filtered_df["Description"]

        selected_desc = st.selectbox("Select Expense", filtered_df["SelectLabel"])
        selected_index = int(selected_desc.split(".")[0]) - 1
        selected_row = filtered_df.iloc[selected_index]

        new_amount = st.number_input("Edit Amount (₹)", value=selected_row["Amount (₹)"], format="%.2f", key="edit_amt")
        new_date = st.date_input("Edit Date", value=selected_row["Date_obj"], key="edit_date")
        new_desc = st.text_input("Edit Description", value=selected_row["Description"], key="edit_desc")
        new_payment = st.selectbox("Edit Payment Method", payments, format_func=lambda x: x[1], key="edit_payment")

        if st.button("Update Expense"):
            cursor.execute("""
                UPDATE Expenses 
                SET amount = :1, expense_date = :2, description = :3, payment_id = :4 
                WHERE expense_id = :5
            """, (new_amount, new_date, new_desc, new_payment[0], int(selected_row["ID"])))
            conn.commit()
            st.success("Expense updated.")
            st.rerun()

        if st.button("Delete Expense"):
            cursor.execute("DELETE FROM Expenses WHERE expense_id = :1", (int(selected_row["ID"]),))
            conn.commit()
            st.success("Expense deleted.")
            st.rerun()

    # Export
    st.subheader("📤 Export Expenses")
    export_df = display_df.reset_index()
    export_df["Date"] = pd.to_datetime(export_df["Date"]).dt.strftime("%d-%m-%Y")
    st.download_button(
        "Download CSV",
        data=export_df.to_csv(index=False),
        file_name="expenses.csv",
        mime="text/csv"
    )

    # Charts
    st.subheader("📊 Monthly Expense Charts")
    if not filtered_df.empty:
        col1, col2 = st.columns(2)
        with col1:
            fig1 = px.pie(this_month_df, names="Category", values="Amount (₹)", title="Spending by Category")
            st.plotly_chart(fig1, use_container_width=True)
        with col2:
            fig2 = px.pie(this_month_df, names="Payment", values="Amount (₹)", title="Spending by Payment")
            st.plotly_chart(fig2, use_container_width=True)
    else:
        st.info("No data for charts in the selected range.")

    if st.button("🚪 Log Out"):
        st.session_state.clear()
        st.success("Logged out.")
        st.rerun()
