# Highway and Express validation

## Unassisted SARSA

The starting point was the local Q-table in use before this refinement. Both candidates began from that same checkpoint. No proximity overrides were used in the tests below. Each run used 15 other vehicles, 15 Hz physics, five decisions per second and a 300-decision limit. Results count episodes that reached the limit without a crash.

| Set | Pace | Original | First candidate | Refined |
|---|---|---:|---:|---:|
| Comparison, seeds 120–127 | Highway | 7/8 | 1/8 | 8/8 |
| Comparison, seeds 120–127 | Express | 6/8 | 4/8 | 8/8 |
| Fresh, seeds 8100–8105 | Highway | 5/6 | — | 6/6 |
| Fresh, seeds 8100–8105 | Express | 5/6 | — | 6/6 |

The 48-episode first candidate reduced performance and was rejected. The selected candidate trained for 24 episodes with learning rate 0.018, discount 0.99 and exploration decaying from 0.07 toward 0.012. Training used a five Hz simulator, alternating paces, traffic density 1.0 to 1.2 and seeds 5400–5423. A training-only penalty discourages collisions, tailgating and needless lane changes. The practice log tracks the original environment return. Adjusted rewards drive the on-policy updates. Training changed 43 of 864 table rows.

## Earlier assisted playback on straight roads

Before the curved-route update, two additional tests per mode used the playback traffic logic, 30 Hz physics and 15 decisions per second. All four reached 1,800 decisions (120 seconds). These are headless simulator tests using playback settings. Separate short Pygame checks exercised rendering and controls.

| Pace | Seed | Actions changed by guard |
|---|---:|---:|
| Highway | 8100 | 13 |
| Highway | 8101 | 175 |
| Express | 8100 | 0 |
| Express | 8101 | 1,323 |

The guard uses simulator positions to reject unsafe merges, repeated lane changes and acceleration toward slower vehicles. It can act repeatedly on consecutive decisions. The high intervention count in one Express drive shows that playback can rely heavily on this layer. A collision is still possible. Do not generalize these results to all seeds, road settings or real vehicles.

## Reproduce from the project root

~~~powershell
$py = '.\.venv\Scripts\python.exe'
& $py scripts/refine_policy.py artifacts/pre-refinement artifacts/reproduction --conservative --episodes 24
& $py scripts/compare_drives.py artifacts/pre-refinement highway --seed 8100 --episodes 6
& $py scripts/compare_drives.py artifacts/refined highway --seed 8100 --episodes 6
& $py scripts/compare_drives.py artifacts/refined express --seed 8100 --episodes 6
& $py scripts/compare_drives.py artifacts/refined express --viewer --assist --steps 1800 --seed 8100 --episodes 2
~~~

See [per-episode measurements](../artifacts/refined/evaluation.csv). The backup and refined snapshots are independent of subsequent dashboard training.
