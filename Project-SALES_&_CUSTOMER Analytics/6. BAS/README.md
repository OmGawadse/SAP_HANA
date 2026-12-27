# SAP HANA Sales & Customer Analytics

This BAS project rebuilds the [five calculation views in the project README](https://github.com/OmGawadse/SAP_HANA/blob/main/Project-SALES_%26_CUSTOMER%20Analytics/README.md). The source tables stay in `MAIN_PROJECT`. The HDI container uses six local names defined in [PROJECT_TABLES.hdbsynonym](db/src/PROJECT_TABLES.hdbsynonym).

**Validation** — The MTA build and offline comparisons against the four project CSVs passed. Activation in an HDI container and the BAS editor layout still need a live check. These files reconstruct the models from the available evidence.

## Open the models in BAS

Start with the revenue model. Follow its two projections into the join, then inspect Aggregation and Semantics. The other four models consume this view, so the discount formula is maintained in one place.

| Model | How it works |
|---|---|
| [CV_SALES_REVENUE](db/src/CV_SALES_REVENUE.hdbcalculationview) | Join `SALES_EXT` to `SALES_ITEMS_EXT` on `SALES_ID`. Keep `SALES_ITEM_ID` for individual lines. |
| [CV_PRODUCT_CATEGORY_ANALYTICS](db/src/CV_PRODUCT_CATEGORY_ANALYTICS.hdbcalculationview) | Join products to categories on `CATEGORY_ID`. Join revenue to that result on `PRODUCT_ID`. |
| [CV_CUSTOMER_REGION_ANALYTICS](db/src/CV_CUSTOMER_REGION_ANALYTICS.hdbcalculationview) | Join customers to regions on `REGION_ID`. Join revenue to that result on `CUSTOMER_ID`. Group by ID to distinguish customers with the same name. |
| [CV_TIME_BASED_ANALYTICS](db/src/CV_TIME_BASED_ANALYTICS.hdbcalculationview) | Extract `SALES_YEAR` and `SALES_MONTH` from `PURCHASE_DATE`. Group by both to separate years. |
| [CV_PAYMENT_ORDER_ANALYTICS](db/src/CV_PAYMENT_ORDER_ANALYTICS.hdbcalculationview) | Group by payment method and order status. Use `COUNT(DISTINCT SALES_ID)` to count orders. |

The revenue and product/category node structures follow the recovered screenshots. The revenue join uses the 1-to-many relationship in the full canvas and table keys. An earlier join panel showed many-to-many. The other three layouts and the detailed column mappings are reconstructed. The earlier [CV_SALES_OVERVIEW](examples/CV_SALES_OVERVIEW.hdbcalculationview) customer and order exercise stays outside the deployment in `examples/`.

## Read the numbers

`Projection_2` in the revenue model calculates each line as `QUANTITY * UNIT_PRICE * (1 - COALESCE(DISCOUNT_PERCENT, 0) / 100.0)`. The price comes from the sales item. Sum the lines before rounding the report to two places. All five views use the same two SUM measures, `QUANTITY` and `NET_REVENUE`.

The original CSVs contain **5,000 orders**, **8,495 lines**, **14,098 units** and **₹3,50,28,329.65** across **988 purchase dates**. This discounted value includes cancelled and returned orders, matching the scope of File 3. For delivered sales, filter on `ORDER_STATUS = 'Delivered'`. Never add totals from different views together.

The category and region models use inner joins as in File 3. If future data has missing category or region IDs, check those mappings before comparing totals.

## Test without BAS

Run these commands from this folder with Python 3.9 or newer. The second command assumes `BAS` and `Main_Datasets` are side by side.

```sh
python check.py
python check.py ../Main_Datasets
```

The first run uses a small example with a multi-line order, a cancellation and a null discount. The second reads the four CSVs. The checker translates this project's XML projections, joins and SUM measures into in-memory SQLite queries and compares each output group with independent decimal calculations. It uses the region and category IDs from File 1. It does not compile SAP artifacts.

## Deploy when BAS is available

1. Open the extracted `BAS` folder. Confirm your Cloud Foundry org and space. Check `cf services` for an existing HDI container on the database hosting `MAIN_PROJECT`. The `service-name` in [mta.yaml](mta.yaml) is the historical trial name. Change it if your current service differs.
2. Bind `db` to that service in SAP HANA Projects. Follow [01_access.sql](sql/01_access.sql) section by section. Replace the schema placeholder with the verified physical schema. Have the source owner grant the six table privileges to the verified HDI object owner. Optional direct runtime grants are commented out. Limit access to authorized users because these models expose customer names and do not apply row filters.
3. Open the calculation views in the graphical editor. Validate and deploy `db` from SAP HANA Projects. For a command-line deployment instead, run `mbt build` followed by `cf deploy mta_archives/sales-customer-analytics_1.1.0.mtar` with the Cloud Foundry MultiApps plugin. The regenerated npm lockfile pins the deployer and client dependencies.
4. Run [02_verify.sql](sql/02_verify.sql) in the container console. Compare each model's totals with the source data. [Testing_Sales_Revenue_CV.sql](sql/Testing_Sales_Revenue_CV.sql) reproduces File 5's daily query. Its second query requires read access to both schemas and should return zero differences.
5. If an older draft was deployed, review obsolete objects separately before removing anything. This package does not automatically undeploy old artifacts. Keep credentials, service bindings, installed modules and build archives out of Git.
