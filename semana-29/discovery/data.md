# The data

> Public data of another organization, used for a **simulated client**. The State of Iowa has no part in this project and does not endorse it. **Not legal advice.**

## What it is

| Fact | Value |
|---|---|
| Name | [Iowa Liquor Sales, 2025](https://data.iowa.gov/catalog/dataset/1262), dataset 1262 of the Iowa Data Hub |
| Publisher | Iowa Department of Revenue, Alcohol Operations Bureau |
| License | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): it can be used and changed, with credit. Read on 2027-01-01 on the page of the dataset |
| What one row is | One item in an order that a store placed with the state, which is the wholesaler |
| Size | 2,490,620 rows and 23 columns, about 536 MB |
| The sample | The stores of Linn County: 211,317 rows |
| Changes made here | Only counting and adding. No row was corrected or removed |

**Credit:** Iowa Department of Revenue, *Iowa Liquor Sales, 2025*, Iowa Data Hub, CC BY 4.0. The totals in this folder are ours.

## Why this one

- It is the order book of a real U.S. wholesaler: customers, items, suppliers, cases, prices and dates. Those are the tables of LegacyBridge.
- It is recent and large enough to be a real test. One county has the size of a distributor with 146 customers.
- The second choice, [Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii), is from a UK gift shop, ends in 2011 and has no suppliers.

## What was found in it

| Finding | What it means for the project |
|---|---|
| The cost and the price of a bottle are empty in every sampled row from January to June, and full from July to December: 103,354 of 211,317 rows have none | No margin for the first half of the year. Nobody fills it in |
| `invoice_id` repeats, although the site calls it the unique identifier. In the sample, 2,528 numbers appear in more than one row, all from September to December. Until August, each row has its own number | The numbering changed in September. Before it, nobody can tell which rows belong to the same order, so orders are not counted |
| There are 185 rows with negative bottles | Probably returns or corrections. They are subtracted |
| 40 items have more than one name, and 91 have more than one supplier number | The catalog needs a review before the pilot answers questions by name |
| The site builds the package again for each download, so its checksum changes | The program compares a fingerprint of the rows. Two downloads on the same day gave the same one |

## What it does not have

- **Stock on hand, purchase orders to suppliers and delivery times.** Without them, nobody can say when an item ran out or how much to buy.
- **The time of the buyers.** It is the main assumption of the [ROI](../results/roi.md).
- **A private company.** A state wholesaler sets its prices by rule and has no competitor for these goods. Volumes and order patterns carry over to the simulated client; margins do not.

The pilot needs stock and delivery times, so week 31 has to generate them. They will be synthetic, and marked as such.

## Privacy

The file has the names and addresses of stores, which can carry the name of a person. They stay in the downloaded file. The repository keeps only totals, and a test
checks that no store name comes out.

## Do it again

```bash
mkdir -p ~/iowa-2025
curl -L -o ~/iowa-2025/orders.zip https://idh-be.iowa.gov/api/v1/datasets/1262/rows.csv
uv run --no-sync python semana-29/baseline/orders.py ~/iowa-2025/orders.zip
```

It takes a few seconds, prints the totals, and compares them with [baseline.json](../results/baseline.json). If they differ, it says so and fails: a different fingerprint means that
the state corrected the year. The findings in the table above, except the rows without cost, were counted apart and then confirmed by the [review](../results/review.md).
