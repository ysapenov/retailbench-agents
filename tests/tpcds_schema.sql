-- Empty TPC-DS tables (the columns RetailBench uses), so tests can check that every gold_sql
-- binds against the real column names without generating any data. Column names follow the
-- TPC-DS specification and DuckDB's dsdgen output.

CREATE TABLE date_dim (
    d_date_sk INTEGER, d_date_id VARCHAR, d_date DATE, d_month_seq INTEGER, d_week_seq INTEGER,
    d_quarter_seq INTEGER, d_year INTEGER, d_dow INTEGER, d_moy INTEGER, d_dom INTEGER, d_qoy INTEGER,
    d_fy_year INTEGER, d_day_name VARCHAR, d_quarter_name VARCHAR, d_holiday VARCHAR, d_weekend VARCHAR
);

CREATE TABLE store (
    s_store_sk INTEGER, s_store_id VARCHAR, s_rec_start_date DATE, s_rec_end_date DATE,
    s_store_name VARCHAR, s_number_employees INTEGER, s_floor_space INTEGER, s_manager VARCHAR,
    s_city VARCHAR, s_county VARCHAR, s_state VARCHAR, s_country VARCHAR
);

CREATE TABLE item (
    i_item_sk INTEGER, i_item_id VARCHAR, i_rec_start_date DATE, i_rec_end_date DATE,
    i_item_desc VARCHAR, i_current_price DECIMAL(7,2), i_wholesale_cost DECIMAL(7,2),
    i_brand_id INTEGER, i_brand VARCHAR, i_class_id INTEGER, i_class VARCHAR,
    i_category_id INTEGER, i_category VARCHAR, i_manufact VARCHAR, i_product_name VARCHAR
);

CREATE TABLE customer (
    c_customer_sk INTEGER, c_customer_id VARCHAR, c_current_addr_sk INTEGER,
    c_first_name VARCHAR, c_last_name VARCHAR, c_preferred_cust_flag VARCHAR,
    c_birth_year INTEGER, c_birth_country VARCHAR, c_email_address VARCHAR
);

CREATE TABLE customer_address (
    ca_address_sk INTEGER, ca_address_id VARCHAR, ca_city VARCHAR, ca_county VARCHAR,
    ca_state VARCHAR, ca_zip VARCHAR, ca_country VARCHAR
);

CREATE TABLE promotion (
    p_promo_sk INTEGER, p_promo_id VARCHAR, p_promo_name VARCHAR, p_cost DECIMAL(15,2),
    p_channel_email VARCHAR, p_channel_tv VARCHAR, p_channel_radio VARCHAR
);

CREATE TABLE store_sales (
    ss_sold_date_sk INTEGER, ss_sold_time_sk INTEGER, ss_item_sk INTEGER, ss_customer_sk INTEGER,
    ss_cdemo_sk INTEGER, ss_hdemo_sk INTEGER, ss_addr_sk INTEGER, ss_store_sk INTEGER,
    ss_promo_sk INTEGER, ss_ticket_number BIGINT, ss_quantity INTEGER,
    ss_wholesale_cost DECIMAL(7,2), ss_list_price DECIMAL(7,2), ss_sales_price DECIMAL(7,2),
    ss_ext_discount_amt DECIMAL(7,2), ss_ext_sales_price DECIMAL(7,2),
    ss_ext_wholesale_cost DECIMAL(7,2), ss_ext_list_price DECIMAL(7,2), ss_ext_tax DECIMAL(7,2),
    ss_coupon_amt DECIMAL(7,2), ss_net_paid DECIMAL(7,2), ss_net_paid_inc_tax DECIMAL(7,2),
    ss_net_profit DECIMAL(7,2)
);

CREATE TABLE store_returns (
    sr_returned_date_sk INTEGER, sr_return_time_sk INTEGER, sr_item_sk INTEGER, sr_customer_sk INTEGER,
    sr_cdemo_sk INTEGER, sr_hdemo_sk INTEGER, sr_addr_sk INTEGER, sr_store_sk INTEGER,
    sr_reason_sk INTEGER, sr_ticket_number BIGINT, sr_return_quantity INTEGER,
    sr_return_amt DECIMAL(7,2), sr_return_tax DECIMAL(7,2), sr_return_amt_inc_tax DECIMAL(7,2),
    sr_fee DECIMAL(7,2), sr_return_ship_cost DECIMAL(7,2), sr_refunded_cash DECIMAL(7,2),
    sr_reversed_charge DECIMAL(7,2), sr_store_credit DECIMAL(7,2), sr_net_loss DECIMAL(7,2)
);

CREATE TABLE web_sales (
    ws_sold_date_sk INTEGER, ws_sold_time_sk INTEGER, ws_ship_date_sk INTEGER, ws_item_sk INTEGER,
    ws_bill_customer_sk INTEGER, ws_ship_customer_sk INTEGER, ws_web_site_sk INTEGER,
    ws_promo_sk INTEGER, ws_order_number BIGINT, ws_quantity INTEGER,
    ws_ext_discount_amt DECIMAL(7,2), ws_ext_sales_price DECIMAL(7,2),
    ws_ext_wholesale_cost DECIMAL(7,2), ws_ext_list_price DECIMAL(7,2),
    ws_net_paid DECIMAL(7,2), ws_net_profit DECIMAL(7,2)
);

CREATE TABLE catalog_sales (
    cs_sold_date_sk INTEGER, cs_sold_time_sk INTEGER, cs_ship_date_sk INTEGER,
    cs_bill_customer_sk INTEGER, cs_ship_customer_sk INTEGER, cs_call_center_sk INTEGER,
    cs_item_sk INTEGER, cs_promo_sk INTEGER, cs_order_number BIGINT, cs_quantity INTEGER,
    cs_ext_discount_amt DECIMAL(7,2), cs_ext_sales_price DECIMAL(7,2),
    cs_ext_wholesale_cost DECIMAL(7,2), cs_ext_list_price DECIMAL(7,2),
    cs_net_paid DECIMAL(7,2), cs_net_profit DECIMAL(7,2)
);
