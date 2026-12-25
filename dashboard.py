import streamlit as st
import pandas as pd
from connector import engine

st.logo('📊')

st.title('Summary stats 📊')
aov = pd.read_sql('SELECT * FROM average_order_value', engine).iloc[0, 0]
orders = pd.read_sql('SELECT * FROM distinct_completed_orders', engine).iloc[0, 0]
returns = pd.read_sql('SELECT SUM(returned_orders) FROM returns_per_day', engine).iloc[0, 0]
col1, col2, col3 = st.columns(3)
col1.metric('Average Order Value', f'{float(aov):.2f}') # type: ignore
col2.metric('Distinct Completed Orders', int(orders)) # type: ignore
col3.metric('Returns Per Day', int(returns)) # type: ignore


st.title('Daily Revenue 💸')
df = pd.read_sql('SELECT * FROM daily_completed_order_revenue', engine)
st.bar_chart(df, x='order_date', y='revenue', x_label='Date', y_label='Revenue')


st.title('Top products 🎁')
df = pd.read_sql('SELECT * FROM top_products_by_sales', engine)
st.bar_chart(df, x='product_id', y='product_revenue', x_label='Product id', y_label='Revenue')
st.bar_chart(df, x='product_id', y='order_count', x_label='Product id', y_label='Count')


st.title('Revenue by store 💸🏘️')
df = pd.read_sql('SELECT * FROM revenue_per_store', engine)
st.bar_chart(df, x='store_name', y='total_revenue', x_label='Store Name', y_label='Revenue')


st.title('Order Volume 🎁📊')
df = pd.read_sql('SELECT * FROM daily_completed_order_revenue', engine)
st.bar_chart(df, x='order_date', y='order_count', x_label='Date', y_label='Order Count')