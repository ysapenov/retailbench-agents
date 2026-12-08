-- Week 5: semantic view built from glossary/glossary.yaml. Starter covering store sales only.
-- Check clause syntax against the reference before running:
--   https://docs.snowflake.com/en/sql-reference/sql/create-semantic-view
--   https://docs.snowflake.com/en/user-guide/views-semantic/example
-- Then add the remaining glossary metrics, web/catalog sales and returns.
USE ROLE RETAILBENCH_ROLE;
USE WAREHOUSE RETAILBENCH_WH;
USE SCHEMA RETAILBENCH.AGENTS;

CREATE OR REPLACE SEMANTIC VIEW RETAIL_SV
  TABLES (
    ss AS RETAILBENCH.TPCDS.STORE_SALES
      COMMENT = 'Store sales fact: one row per item on a receipt',
    dd AS RETAILBENCH.TPCDS.DATE_DIM PRIMARY KEY (D_DATE_SK)
      COMMENT = 'Calendar',
    st AS RETAILBENCH.TPCDS.STORE PRIMARY KEY (S_STORE_SK)
      COMMENT = 'Stores (several versions per store id)',
    it AS RETAILBENCH.TPCDS.ITEM PRIMARY KEY (I_ITEM_SK)
      COMMENT = 'Products'
  )
  RELATIONSHIPS (
    sales_to_date  AS ss (SS_SOLD_DATE_SK) REFERENCES dd,
    sales_to_store AS ss (SS_STORE_SK)     REFERENCES st,
    sales_to_item  AS ss (SS_ITEM_SK)      REFERENCES it
  )
  FACTS (
    ss.net_paid_amt        AS SS_NET_PAID,
    ss.ext_sales_price_amt AS SS_EXT_SALES_PRICE,
    ss.net_profit_amt      AS SS_NET_PROFIT,
    ss.quantity            AS SS_QUANTITY,
    ss.ticket_number       AS SS_TICKET_NUMBER
  )
  DIMENSIONS (
    dd.year     AS D_YEAR  WITH SYNONYMS = ('calendar year') COMMENT = 'Calendar year of the sale',
    dd.quarter  AS D_QOY   COMMENT = 'Quarter 1-4',
    dd.month    AS D_MOY   COMMENT = 'Month 1-12',
    st.store_id AS S_STORE_ID COMMENT = 'Business key of the store; group by this, not the name',
    st.store_name AS S_STORE_NAME,
    st.state    AS S_STATE,
    it.category AS I_CATEGORY WITH SYNONYMS = ('product category', 'department'),
    it.brand    AS I_BRAND
  )
  METRICS (
    ss.net_sales    AS SUM(ss.net_paid_amt)        WITH SYNONYMS = ('revenue', 'sales') COMMENT = 'Glossary: net_sales',
    ss.gross_sales  AS SUM(ss.ext_sales_price_amt) COMMENT = 'Glossary: gross_sales',
    ss.net_profit   AS SUM(ss.net_profit_amt)      WITH SYNONYMS = ('profit') COMMENT = 'Glossary: net_profit',
    ss.units_sold   AS SUM(ss.quantity)            COMMENT = 'Glossary: units_sold',
    ss.transactions AS COUNT(DISTINCT ss.ticket_number) WITH SYNONYMS = ('orders', 'baskets') COMMENT = 'Glossary: transactions',
    ss.average_basket_value AS SUM(ss.net_paid_amt) / COUNT(DISTINCT ss.ticket_number) COMMENT = 'Glossary: average_basket_value'
  )
  COMMENT = 'RetailBench: TPC-DS retail metrics, same definitions as the Fabric semantic model';

-- Smoke test (should equal q001's gold answer):
SELECT * FROM SEMANTIC_VIEW(RETAIL_SV METRICS ss.net_sales DIMENSIONS dd.year) WHERE year = 2001;
