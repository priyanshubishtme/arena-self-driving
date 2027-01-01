# Arena Self-Driving

An interactive highway navigation lab for the BCA AI & DS machine learning PBL at Graphic Era Hill University, Haldwani. Presented by Priyanshu Bisht, Saurav Singh Mehta and Aman Singh under the supervision of Ms. Vaishali Gupta.

**Quick view**

[Open the browser illustration](https://arena-self-driving.onrender.com/). The native window runs the simulator; the browser animation is illustrative.

Stack: Python, Pygame, HighwayEnv/Gymnasium, FastAPI and a web client.

In 12 held-out Highway and Express simulations of 300 decisions each, the original SARSA checkpoint completed 10 without collision and the refined checkpoint completed 12, with no assist. This is limited simulation testing, not a real-world safety guarantee; the evaluation protocol and results are below.

**Where to start**

Compare DQN and SARSA using the same demonstration set. Record the seed, number of episodes and evaluation settings before comparing results. This simulator is for study only.

**Research question** — Can a car learn highway decisions through trial and error while keeping every action value visible to students?

## Run the installed Windows copy

Double-click **Drive.cmd** for manual driving or **Watch.cmd** for autonomous playback. For the dashboard, run **Arena.cmd** and open [localhost on port 8765](http://127.0.0.1:8765). Only one dashboard server needs to run. Press Ctrl+C in its terminal to stop it.

From PowerShell, choose one command after changing directory.

~~~powershell
Set-Location (Join-Path ([Environment]::GetFolderPath('Desktop')) 'Arena-Codex')
.\Drive.cmd
.\Watch.cmd
.\Arena.cmd
~~~

## Set up another machine

Use 64-bit Python 3.12. From the repository root run the following. The web client needs no Node installation or external assets.

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
.\Arena.cmd
~~~

## Present a complete experiment

1. **Drive** opens a native Pygame session. On the setup screen use up/down for traffic, left/right for density, +/- for speed, square brackets for duration and M or / for a road preset. Press Enter or click Start. The gold car is yours. Use the radar to check traffic behind you.
2. **Record** by tapping left/right once per lane and holding up/down for speed. Human recording uses the selected native route geometry: Highway is straight, while City and Express use curved lanes. The scenario is recorded in the shared state index. N switches night and sunset, P pauses, H toggles telemetry, Escape discards. At a collision or timeout, S saves the demonstration and X discards it.
3. **Train** with a short seeded run, for example 10 episodes, 100 steps and seed 7. Mixed scenarios are the default: episodes rotate through City, Highway and Express while updating one shared, scenario-aware Q-table and checkpoint. Enable Learn from demos after saving a drive. Resume starts from the local checkpoint. The bundled baseline remains in published/checkpoints.
4. **Open Insights** to monitor reward, steps, exploration, TD error and mean Q. Select a saved run or export CSV. Select a metric card and choose all episodes or the last 10, 25 or 50. Hover, tap or use the arrow keys for exact values. Toggle the rolling mean for up to ten consecutive episodes. The dashed line is the selected average. The signed value compares the focused episode with that average. CSV includes the entire run. Insights opens the latest training run. Reward over the run compares the first and latest 10 episodes, using smaller equal groups for short runs. It measures the selected run only.
5. **Inspect** the Q-table by state ID or eight feature selectors, including scenario. Compare all five actions. A greedy policy chooses a maximum and breaks ties randomly.
6. **Watch agent** runs a new episode on the selected native route geometry with the current shared checkpoint. Highway is straight; City and Express use curved lanes. The scenario context selects the matching Q-table block. With proximity checks enabled, the playback controller can also request a pass behind slower traffic. It checks gaps ahead and behind, blocks occupied merges and waits four seconds between lane requests. These decisions are separate from the SARSA weights. Add --raw to scripts/play_agent.py to disable this for comparison. The browser animation is an interactive illustration. The native window runs the simulator. For controlled comparisons use the evaluation command below.

## Native session controls

Open **Settings** or press **Tab** in either mode to pause simulation and edit a session. Click a route or use the − and + buttons. Apply resumes with those changes. Cancel keeps the previous settings. Changing traffic count or density repopulates the road around the player. Changing only sky or radar leaves traffic in place.

| Control | Function |
|---|---|
| Enter | Start or apply |
| Tab | Open settings |
| M or / | Cycle City, Highway and Express |
| Up / Down or W / S in manual driving | Accelerate or brake to a stop |
| Left / Right or A / D in manual driving | Request one lane change |
| + / − | Change pace by one metre per second |
| [ / ] | Change session length by ten simulated seconds |
| N / R / H | Toggle sky, radar or instruments |
| P or Space | Pause or resume |
| Escape | Cancel settings or exit a drive |

Playback speed is a separate time multiplier from 0.25× to 2×. The target pace controls vehicle speeds. Agent Play supports route, vehicle count, density, duration, playback rate, car appearance, lighting, radar and proximity checks through Tab or Settings. Only the agent controls acceleration, braking and steering. Press Esc to leave. The mint markers behind the gold radar marker are approaching faster cars. Keep an eye on adjacent lanes before changing direction.

## Road modes and display

Native human recording and agent playback use four HighwayEnv lanes and a default of 22 traffic vehicles. `traffic.py` changes the lane geometry for City's winding boulevard and Express's gentle bridge bends; Highway remains straight. The camera, simulator and radar use the same centreline. Lane following is automatic. The city has no intersection routing or pedestrian simulation. Traffic speeds vary so vehicles can catch up from behind. Changing pace does not automatically switch scenery.

Mixed headless training assigns City, Highway and Express pace contexts to episodes in balanced, shuffled groups. Every episode updates the same runtime checkpoint; its scenario is encoded into the state index, so Q-values are visible in separate scenario ranges inside one matrix. `--road city`, `--road highway`, `--road express` and `--road standard` select one context instead. The CLI and dashboard default to `mixed`; the dashboard resumes the shared checkpoint by default. Headless training uses straight HighwayEnv lanes and changes the pace and speed-reward range; it does not train on the curved City/Express geometry used by native human recording and agent playback, or on intersections or pedestrians. Evaluation reports episode results by scenario. For a read-only mixed evaluation use

~~~powershell
.\.venv\Scripts\python.exe scripts/train.py --evaluation-only --resume --road mixed --seed 73 --episodes 6 --duration 100 --history-dir artifacts/runs/mixed-check
~~~

Use the sun or moon in the header to switch themes. The Q-table supports a direct state number, scenario and seven driving-feature selectors, a nonzero filter and a paginated matrix. Click a row to compare its five action values. The day and night coastal car artwork is AI-generated for this project. Dark mode is the default on first visit.

The three metric cards compare the last half of the selected episodes with the first half, excluding the middle episode for odd counts. Collision-free changes are in percentage points. The peak reward and longest collision-free streak use the same selected window.

The dashboard scrolls through Drive, Training, Insights, Q-table and Guide. The route illustration uses WebGL with an image fallback. It is separate from the live Pygame window. The Guide displays the original repository Markdown, including historical paths, ports and controls. Use this README for the current Desktop build on port 8765. Markdown rendering uses locally bundled Marked and DOMPurify with licenses in frontend/vendor.

In Pygame, the gap indicator measures bumper clearance to the nearest vehicle ahead within two lateral metres. A red value means less than one second of travel at the current speed.

[Read the mode evaluation](docs/road_results.md) for results across both horizons.

## New route checks

Before the passing update, two 60-second headless playback runs per route with seeds 1500 and 1501 reached all 900 decisions without collision. The simulator used 22 traffic vehicles, 30 Hz physics, 15 Hz decisions and the independent proximity guard. This small check does not establish safety. Use the command below to repeat it with the refined snapshot.

~~~powershell
foreach ($road in 'city','highway','express') {
    .\.venv\Scripts\python.exe scripts/compare_drives.py artifacts/refined $road --viewer --assist --steps 900 --seed 1500 --episodes 2
}
~~~

## Highway and Express evaluation

The installed SARSA checkpoint was fine-tuned for 24 alternating Highway and Express episodes. In 12 held-out episodes at 300 decisions each, the original completed 10 without collision and the refined model completed 12. Both used the simulator alone with no assist. These are limited simulated tests, not a guarantee. In Insights, compare Original and Refined for each pace. The histories represent the checkpoint at test time, even after future training.

The original local model is backed up in artifacts/pre-refinement. The tested candidate and practice log are in artifacts/refined. Normal training and playback use the single runtime checkpoint at artifacts/checkpoints. The shared table has four scenario blocks of 864 states each (3,456 × 5); legacy 864 × 5 checkpoints are expanded across the blocks when loaded. Assisted playback checks traffic gaps outside that table. Live learning and standard evaluation do not use the guard.

[See the evaluation protocol and results](docs/refinement.md).

## Model and architecture

~~~mermaid
flowchart LR
    Browser[HTML CSS JavaScript] <-->|HTTP and WebSockets| API[FastAPI and Uvicorn]
    API --> Worker[Training subprocess]
    API --> Viewer[Pygame drive and playback]
    Viewer --> Demos[JSONL demonstrations]
    Demos --> Worker
    Worker --> Core[Tabular SARSA]
    Viewer --> Core
    Core <--> Environment[HighwayEnv and Gymnasium]
    YAML[Environment YAML] --> Environment
    Core <--> Table[NumPy checkpoint]
    Worker --> History[JSONL episode history]
    History --> API
    Table --> API
~~~

The state encoder combines scenario, lane, ego speed, front gap, front relative speed, left clearance, right clearance and rear gap. Each scenario block has 4 × 3 × 3 × 3 × 2 × 2 × 2 = **864 states**. Standard, City, Highway and Express give one **3,456 × 5** table with **17,280 action values**. The mixed trainer updates one block per episode; it does not create per-road checkpoints.

**SARSA** updates the action taken with the next action sampled from the same policy.

~~~text
Q(s,a) ← Q(s,a) + α [r + γ Q(s′,a′) − Q(s,a)]
2 + 0.1 × (0.5 + 0.99 × 3 − 2) = 2.147
~~~

The presentation compares two historical 10-episode samples. Mean reward rose from 51.5 to 84.9, mean survival from 60.2 to 101.0 steps and collision-free rate from 10% to 30%. The dashboard computes its own statistics from each selected JSONL file. The two included histories contain 50 episodes each. Their results are not interchangeable with the slide samples. Report the seed, checkpoint, traffic and episode horizon with any new measurements.

## Terminal commands

~~~powershell
$py = '.\.venv\Scripts\python.exe'
& $py scripts/play_human.py --duration 30 --vehicles-count 12
& $py scripts/play_agent.py
& $py scripts/play_agent.py --train
& $py scripts/train.py --episodes 10 --duration 100 --seed 7 --resume
& $py scripts/evaluate_model.py --episodes 10 --steps 300 --seed 1000 --report evaluation.md
& $py -m pytest -q
~~~

Native duration is in seconds. Trainer duration counts decisions. Live training accepts Q/E for exploration and saves only with --save. Keep one checkpoint writer at a time. The viewer uses recycled surrounding traffic and 15 decisions per second, so its scores can differ from headless training.

## Project map

| Location | Purpose |
|---|---|
| frontend/ | Browser preview, training form, charts, checkpoint inspector and guide |
| backend/main.py | Local API, process management and metric streaming |
| src/simulation/cockpit.py | Perspective projection, radar, setup and instruments |
| src/envs/ and configs/ | Road factory, state bins and keyboard configuration |
| src/agents/ and src/training/ | SARSA policy and episode orchestration |
| data/human_demonstrations/ | Saved human episodes |
| artifacts/checkpoints/ | Writable Q-table |
| artifacts/runs/ | Browser training histories and metadata |

Keep the API on localhost. Its controls launch local processes. This project is an educational simulation and provides no evidence of real-world driving safety.

## Code reuse

The [MIT license](LICENSE) applies to original source code contributed by Priyanshu Bisht and participating collaborators who authorized this license. This grant excludes third-party code, artwork, media, fonts, model weights, datasets, personal documents and branding. Existing notices and attribution requirements remain in effect.
