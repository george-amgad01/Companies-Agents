# Procedure for preparing the monthly sales report
Document number: DOC-029
Department: Analytics
Owner: Mona El-Sherif
Last updated: 2026-11-05

## Timing and responsibilities

The monthly sales report is due on the fifth day of every month. The data analyst prepares it, Mona El-Sherif approves it, and it is then sent to Tarek Nabil, the Sales manager. Because sending it to Sales is a formal communication, the analyst sends it personally after approval and no automated agent sends it.

## Steps

On the first and second day of the month, confirm that the month's data is complete in the warehouse (the sales_fact table and the discounts_fact table). On the third day run the report queries from the GitLab repository and refresh the Power BI dashboard. On the fourth day review the numbers with Aya Mostafa and compare them with the previous month, and record any difference above 10 percent. On the fifth day send the report after approval.

## Known problems

The discounts table refresh sometimes fails, so if the discounts look like zero do not send the report and check with Karim Adel. It is currently unknown who owns the scheduling of the automated report, and that is an open point with Mona El-Sherif.
