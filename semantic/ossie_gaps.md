# Ossie conversion gap log

One row per thing that did not survive a conversion or a round trip. This log feeds two things:
F11 labels in the failure taxonomy, and issues or pull requests to
[apache/ossie-converters](https://github.com/apache/ossie-converters) (search existing issues first).

| Date | Direction | Metric or object | What happened | Expected | Workaround | Upstream link |
|---|---|---|---|---|---|---|
| | Ossie -> Power BI | average_selling_price | | `DIVIDE(SUM(...), SUM(...))` | hand-written DAX | |

Directions: Ossie -> Power BI, Power BI -> Ossie, Ossie -> Snowflake, Snowflake -> Ossie.

## Good first contributions

A gap becomes a contribution when it has a minimal repro: a 20-line Ossie YAML, the command, what
came out, and the DAX you expected. Post it in GitHub Discussions or on dev@ first, then open the issue,
then offer the fix or a test case.
