# Power BI – Sales & Customer Analytics

## Overview
An interactive Power BI dashboard developed using datasets exported from SAP HANA to analyze sales performance, customer distribution, product categories and order trends.

## Key Features
- Data transformation using Power Query.
- Snowflake schema with six interconnected tables.
- DAX calculated columns and measures.
- Five KPI cards and five analytical charts.
- Interactive date, category and region slicers.
- Data validation against SAP HANA analytical results.

## Key Performance Indicators
| KPI | Value |
|---|---:|
| Total Sales Value | ₹35,028,329.65 |
| Total Orders | 5,000 |
| Registered Customers | 500 |
| Average Order Value | ₹7,005.67 |
| Cancellation Rate | 5.26% |

## Technologies Used
- SAP HANA
- Power BI Desktop
- Power Query
- DAX
- SQL

## Project Files
- `SAP_HANA_Sales_Customer_Analytics.pbix` – Interactive Power BI report.
- `DAX_Calculations.txt` – DAX formulas and calculations.
- `Power_BI_Documentation.pdf` – Detailed technical documentation.
- `Screenshots/` – Dashboard and data model screenshots.

## Technical Notes
The dashboard uses CSV-based data integration from SAP HANA. Sales value includes all order statuses. Category filters affect item-level sales values but do not directly filter order-level KPIs under the current data model.

## Conclusion
This project demonstrates an end-to-end analytics workflow, combining SAP HANA database development with Power BI business intelligence and interactive reporting.
