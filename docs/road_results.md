# Road preset evaluation

Read-only evaluation using the existing local checkpoint. Five episodes per mode used seeds 73–77 and a 100-decision limit. Three more per mode used seeds 120–122 and a 300-decision limit. All runs use 15 other vehicles. Different seeds and horizons limit direct comparison. These small samples describe simulator behaviour only.

| Pace | Limit | Completed without collision | Mean steps | Mean reward |
|---|---:|---:|---:|---:|
| City | 100 | 5/5 | 100.0 | 85.9 |
| Highway | 100 | 5/5 | 100.0 | 84.8 |
| Express | 100 | 5/5 | 100.0 | 83.0 |
| City | 300 | 3/3 | 300.0 | 257.2 |
| Highway | 300 | 2/3 | 222.3 | 187.6 |
| Express | 300 | 2/3 | 215.0 | 176.6 |
