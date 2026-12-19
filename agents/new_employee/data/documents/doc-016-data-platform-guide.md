# Data platform and warehouse guide
Document number: DOC-016
Department: Data Platform team
Owner: Karim Adel
Last updated: 2026-11-02

## Warehouse structure

The Data Warehouse has three layers: raw for the raw data, staging for cleaning, and marts for the analysis tables. Analysts read from the marts layer only. The discounts table (discounts_fact) is in the marts layer and is refreshed at night at 2:00 AM.

Read access is granted after the manager approves, and analysts do not have write access.

## Data quality

Data quality checks run daily, and the alerts reach the data-platform channel. If a number in a report looks illogical, first check the state of the table's last refresh before drawing a conclusion. For questions ask Karim Adel or Mahmoud El-Gendy.

## Migration to the cloud

The warehouse is being migrated step by step. The first phase moves the sales tables by the end of 2026-12-31, and the connection addresses change after that, so follow the announcements in the data-platform channel.
