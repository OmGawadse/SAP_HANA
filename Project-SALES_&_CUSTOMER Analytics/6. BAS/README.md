# SAP HANA Sales & Customer Analytics

This BAS project rebuilds the [five calculation views in the project README](https://github.com/OmGawadse/SAP_HANA/blob/main/Project-SALES_%26_CUSTOMER%20Analytics/README.md). The source tables stay in `MAIN_PROJECT`. The HDI container uses six local names defined in [Synonym_Connection.hdbsynonym](db/src/Synonym_Connection.hdbsynonym).

**Validation** — All five models passed offline checks against the project CSVs. Live HDI activation is pending. The diagrams below illustrate the reconstructed models.

## Open the models in BAS

Start with the revenue model. Follow its two projections into the join, then inspect Aggregation and Semantics. The other four models consume this view, so the discount formula is maintained in one place.

| Model | How it works |
|---|---|
| [CV_SALES_REVENUE](db/src/CV_SALES_REVENUE.hdbcalculationview) | Join `SALES_EXT` to `SALES_ITEMS_EXT` on `SALES_ID`. Keep `SALES_ITEM_ID` for individual lines. |
| [CV_PRODUCT_CATEGORY_ANALYTICS](db/src/CV_PRODUCT_CATEGORY_ANALYTICS.hdbcalculationview) | Join products to categories on `CATEGORY_ID`. Join revenue to that result on `PRODUCT_ID`. |
| [CV_CUSTOMER_REGION_ANALYTICS](db/src/CV_CUSTOMER_REGION_ANALYTICS.hdbcalculationview) | Join customers to regions on `REGION_ID`. Join revenue to that result on `CUSTOMER_ID`. Group by ID to distinguish customers with the same name. |
| [CV_TIME_BASED_ANALYTICS](db/src/CV_TIME_BASED_ANALYTICS.hdbcalculationview) | Extract `SALES_YEAR` and `SALES_MONTH` from `PURCHASE_DATE`. Group by both to separate years. |
| [CV_PAYMENT_ORDER_ANALYTICS](db/src/CV_PAYMENT_ORDER_ANALYTICS.hdbcalculationview) | Group by payment method and order status. Use `COUNT(DISTINCT SALES_ID)` to count orders. |

The revenue and product/category node structures follow the recovered screenshots. The revenue join uses the 1-to-many relationship in the full canvas and table keys. An earlier join panel showed many-to-many. The other three layouts and the detailed column mappings are reconstructed.

## Model snapshots

<details>
<summary>Sales revenue</summary>

![Sales revenue model](db/Snapshots_of_CV/CV_SALES_REVENUE.png)

</details>

<details>
<summary>Product and category</summary>

![Product and category model](db/Snapshots_of_CV/CV_PRODUCT_CATEGORY.png)

</details>

<details>
<summary>Customer and region</summary>

![Customer and region model](db/Snapshots_of_CV/CV_CUSTOMER_REGION.png)

</details>

<details>
<summary>Time-based sales</summary>

![Time-based sales model](db/Snapshots_of_CV/CV_Time-based%20analytics.png)

</details>

<details>
<summary>Payment and order status</summary>

![Payment and order status model](db/Snapshots_of_CV/CV_PAYMENT_ORDER_ANALYTICS.png)

</details>

## Read the numbers

`Projection_2` in the revenue model calculates each line as `QUANTITY * UNIT_PRICE * (1 - COALESCE(DISCOUNT_PERCENT, 0) / 100.0)`. The price comes from the sales item. Sum the lines before rounding the report to two places. All five views use the same two SUM measures, `QUANTITY` and `NET_REVENUE`.

The original CSVs contain **5,000 orders**, **8,495 lines**, **14,098 units** and **₹3,50,28,329.65** across **988 purchase dates**. This discounted value includes cancelled and returned orders, matching the scope of File 3. For delivered sales, filter on `ORDER_STATUS = 'Delivered'`. Never add totals from different views together.

The category and region models use inner joins as in File 3. If future data has missing category or region IDs, check those mappings before comparing totals.

## Test without BAS

Run [check.py](check.py) from this folder with Python 3.9 or newer. The second command assumes `6. BAS` and `Main_Datasets` are side by side.

```sh
python check.py
python check.py ../Main_Datasets
```

The first run uses a small example with a multi-line order, a cancellation and a null discount. The second reads the four CSVs. The checker translates this project's XML projections, joins and SUM measures into in-memory SQLite queries and compares each output group with independent decimal calculations. It uses the region and category IDs from File 1. It does not compile SAP artifacts.

## Prepare a local deployment copy

Keep the GitHub folders as they are. In a separate local copy of `6. BAS`, prepare the following paths before building.

| Repository file | Local build path |
|---|---|
| [mta_.yaml](Generated%20files/mta_.yaml) | `mta.yaml` |
| [package.json](Generated%20files/package.json) | `db/package.json` |
| [package-lock.json](Generated%20files/package-lock.json) | `db/package-lock.json` |

1. Keep `db/src/.hdiconfig`, the synonym file and the five views together. Confirm the target space and verify the existing HDI service name in your local `mta.yaml` against `cf services`.
2. Bind `db` to the HDI service on the same database as `MAIN_PROJECT`. Check the actual object owner before running [01_access.sql](Permission%20%26%20verification/01_access.sql). Replace any historical user names with the verified ones.
3. Open the views in BAS, validate them and deploy the database module. For an MTA build, run `mbt build` from the local folder containing `mta.yaml`.
4. In the HDI SQL console, run [02_verify.sql](Permission%20%26%20verification/02_verify.sql). Use [Testing_Sales_Revenue_CV.sql](Permission%20%26%20verification/Testing_Sales_Revenue_CV.sql) to check daily values. The comparison query needs read access to both the source tables and the view. Expect zero differences.
