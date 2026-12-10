# Cash Ladder

A Java 17 command-line project that tracks projected cash by currency and value date. It reports the first confirmed funding gap for each currency and shows how forecasts affect the projected balance.

```sh
javac -d build CashLadder.java CashLadderTest.java
java -cp build CashLadder 2026-12-10 opening.csv flows.csv
java -cp build CashLadderTest
```

- Opening balances are measured at the start of the as-of date. Settled rows from before that date are already reflected in opening balances and are excluded. Overdue unsettled rows and unexpected settled rows are logged for review.
- Confirmed settlements from the as-of date affect both balances. Forecast flows affect only the projected balance. The sample has a USD 3,000 confirmed gap even though projected cash remains positive.
- Inflows are positive and outflows negative. Inputs use whole minor units. Results are end-of-day by currency, with no FX conversion or intraday netting model.
- Identical rows are counted once. All rows for a conflicting ID are quarantined before aggregation. Any currency without an opening balance is excluded and reported.

All positions and flows are fictional. The sample uses unquoted CSV.
