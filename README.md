# GridIDS — distinguishing attacks from power-grid faults

A grid disturbance can trigger an alarm whether its cause is a physical line fault or a cyberattack. GridIDS tests how reliably an offline detector can distinguish the two using voltage and current measurements plus device-log flags from the MSU/ORNL power-system dataset.

The detector works in two stages. The first flags a disturbance using voltage and current measurements. The second uses those measurements and device logs to distinguish a suspected attack from a physical line fault. The evaluation compares this design with a one-stage model and tests whether phase angles or derived power measurements reduce false alarms across fault locations.

**What the benchmark shows.** On 4,175 held-out snapshots, the two-stage model detected 2,206 of 2,459 attack snapshots (89.7%). It also labeled 829 of 920 physical fault snapshots as attacks (90.1%). That error rate limits the model's value for deciding which alarms require a security response. These counts describe snapshots from a testbed. Several snapshots can belong to the same incident.

| To explore | Start here |
| --- | --- |
| Inspect the predictions without installing anything | [Confusion matrices and example predictions](results/detector/default.txt) |
| Understand the experiments and their limits | [Benchmark analysis](RESULTS.md) |
| Follow a prediction through the code | [Two-stage detector](demo.py) and [data preparation and baselines](baseline.py) |
| Check reproducibility | [Protocol tests](tests/) and [recorded clean-clone run](results/verification/manual-rerun.md) |

## Setup

Use Windows PowerShell in this directory, Python 3.12 and a libarchive-based `tar` with 7z support. The verified project environment is `.venv` (Windows, CPython 3.12.14). For a fresh checkout, run the following setup once with a working Python 3.12 executable. The requirements pin NumPy, scikit-learn and its runtime dependencies.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Save the authors’ multiclass archive separately or use your existing copy. Set the path once in PowerShell, adjusting it to where you saved the file. [Download the multiclass archive](https://ece.uah.edu/~thm0009/icsdatasets/multiclass.7z)

```powershell
$archive = Join-Path $env:USERPROFILE 'AppData\Local\Temp\grid-ids-multiclass.7z'
```

After setting up the environment, run the checks from this directory with `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`. The tests run without the archive. All measured results use the authors' archive.

## Reproduce the benchmark

Start with the default detector and compare its output with the [recorded predictions](results/detector/default.txt).

~~~powershell
.\.venv\Scripts\python.exe demo.py $archive
~~~


**Power from paired readings.** Run `.\.venv\Scripts\python.exe demo.py $archive --check-locations --power` to evaluate a grid-specific alternative using the same 56 raw inputs as the angle experiment. For each phase at each relay, the program multiplies the voltage and current magnitudes and projects the result onto the cosine and sine of their angle difference. This gives two values related to active and reactive power. Their physical units depend on the source scaling. A common shift in the local voltage and current angle reference leaves both values unchanged. Only the second decision receives these 24 derived inputs. The same option works for single-snapshot classification. [Power-system equations](https://netlab.caltech.edu/assets/book/PSA/Low-PSA-v20260210.pdf#page=67) · [Validation report](results/location-power.json)

**Phase-angle comparison.** From the configured environment, run the following commands with `$archive` pointing to the authors' multiclass archive. The second run adds the three voltage and three current angles from each of four relays to the attack-versus-fault decision. Both runs use the same disturbances, forests, seed, log flags, training-only preprocessing and location splits. Each angle enters as its original signed value. Near the ±180° wrap, numerically distant readings may be physically close. No alternate angle encoding or threshold was tuned.

```powershell
.\.venv\Scripts\python.exe demo.py $archive --check-locations
.\.venv\Scripts\python.exe demo.py $archive --check-locations --angles
```

The two reports give a confusion matrix per round and counts for each fault location. To score a single snapshot with phase angles, add `--angles` and provide the additional keys listed under `diagnosis_angle_columns` in the [angle report](results/location-angles.json). The default snapshot format still takes 32 inputs. [Comparison and interpretation](RESULTS.md)

**Review mode.** Add `--review` to the demo or single-snapshot command to flag close attack-versus-fault decisions for human review. The first stage still decides which snapshots look disturbed. For those snapshots the second stage returns its usual label when its higher class score reaches 0.60. Below that threshold it returns `review`. This cutoff was chosen before running the review comparison. The score measures agreement within the classifier and has no verified interpretation as a probability of a real attack. Running the demo with this option prints the three true classes against all four possible outputs.

### Detector inputs and snapshot format

Step one reads the 24 electrical measurements and decides between normal operation and a disturbance. Step two examines disturbances using those measurements plus four relay and four control-panel flags. Each forest uses the existing settings. Scenario and file identifiers serve only for evaluation. The eight log columns contain binary values on the evaluated partitions. Only 3,248/45,267 training and 376/4,175 test snapshots have any of those flags set. A zero means the released column is zero. The authors describe the log sources but do not document flag arrival times, so this is an offline demonstration. [Dataset documentation](https://ece.uah.edu/~thm0009/icsdatasets/PowerSystem_Dataset_README.pdf)

To classify your own compatible snapshot, run `.\.venv\Scripts\python.exe demo.py $archive --snapshot readings.json`. Supply a JSON object keyed by the 24 names in the `features` list of [benchmark.json](results/benchmark.json), plus `control_panel_log1` through `control_panel_log4` and `relay1_log` through `relay4_log`. Use finite numerical readings in the source dataset's units and 0/1 log flags. The command fits the fixed detector locally and prints the disturbance decision and final prediction. It requires no scenario label. Retraining per invocation keeps this a reproducible offline tool.

Run `.\.venv\Scripts\python.exe demo.py $archive --check-locations` for the line-location check. It uses only the original training partition. Each round fits on files 1–8 and validates on files 9–12. One round holds out fault scenarios 1 and 4 (10–19% along each line), the other holds out 3 and 6 (80–90%). Both also hold out every fourth remaining attack scenario in ascending order. Normal shares its single template across disjoint files. Attack and normal validation rows recur across rounds, so read the two confusion matrices separately. [Reference counts](results/location-check.json)

Use the existing authors' archive. On a new machine, obtain the multiclass release from the authors and set `$archive` to its location.

```powershell
.\.venv\Scripts\python.exe baseline.py $archive --output reproduced.json
.\.venv\Scripts\python.exe baseline.py $archive --model forest --output reproduced-forest.json
Get-FileHash results/benchmark.json,reproduced.json
Get-FileHash results/forest.json,reproduced-forest.json
```

The script verifies the archive SHA-256 before extraction. The two output hashes should agree on Windows. Across systems, compare the parsed JSON to allow for different line endings. The report includes scenario counts by file, the split, class support, exact feature overlap, snapshot scores and votes for every test group. [Authors' release page](https://sites.google.com/a/uah.edu/tommy-morris-uah/ics-data-sets) · [Dataset description and scenario tables](https://ece.uah.edu/~thm0009/icsdatasets/PowerSystem_Dataset_README.pdf)

## Data and reuse audit

The project directory started empty. A neighboring manuscript project contains source code, a paper directory and a local MSU/ORNL copy. The audit found no project-wide license or permission covering reuse of those artifacts. The prior observation about fault alarms motivated the question. The benchmark code was developed from scratch with Codex and all measurements come from a fresh download. No explicit raw-data redistribution grant was identified on the authors' release page. The project contains only original code, documentation and aggregate results. The Git allowlist excludes archives, local environments and unreviewed files.

Use the multiclass release because its marker identifies each scenario. The two-class release merges faults and normal operation. The three-class release includes maintenance among natural events. The benchmark applies the following mapping from Tables I–IV of the authors' description.

| Target | Scenario markers | Interpretation |
|---|---|---|
| Attack | 7–12, 15–30, 35–40 | Publisher-labeled attack, including attacks that coincide with physical faults |
| Fault | 1–6 | Single-line-to-ground faults on either transmission line |
| Normal | 41 | Ordinary load changes |
| Excluded | 13, 14 | Scheduled line maintenance |

**Label spot checks.** Table I identifies 2 and 5 as faults at 20–79% along lines 1 and 2, and 13 and 14 as ordinary maintenance on those lines. Table III puts 21 in the attack class because relay disabling accompanies the fault. It also classifies 39 and 40 as attacks involving maintenance. Table II assigns ordinary load changes to 41. The released ARFF marker values are scenario IDs. [MSU/ORNL tables I–IV, pages 2–3](https://ece.uah.edu/~thm0009/icsdatasets/PowerSystem_Dataset_README.pdf)

The 15 files contain 78,377 sampled rows. Across the archive all 37 documented markers occur. Set 9 lacks marker 30 and set 10 lacks marker 23. A marker describes the generating scenario. The ARFF headers provide neither a physical event ID nor an onset timestamp. The authors describe one-percent random sampling, which rules out treating adjacent rows as a time window.

## Frozen evaluation protocol

Train on sets 1–12. Reserve both mid-line fault templates (2 and 5) and every fourth attack template in ascending order (7, 11, 17, 21, 25, 29, 37) for testing. Evaluate these nine templates only in sets 13–15. Include marker 41 on both sides in disjoint sets so that normal recall can be measured. This tests normal operation on other files under the same template. There is no second normal template. Discard crossed combinations outside this design. The resulting sample has 45,267 training and 4,175 test rows, with 3,309 maintenance rows and 25,626 otherwise eligible rows unused.

The electrical-only baselines use one snapshot and 24 named physical measurements (three phase voltages and three phase currents from each of four relays). These baselines exclude marker, file ID and log fields. Impute nonfinite measurements with training medians, compute training standard deviations, then assign the nearest class mean in standardized Euclidean distance with equal class weights. Each training row contributes equally within its class. Ties follow the report order of attack, fault, normal. All choices are fixed in the script.

The random forest uses the same rows, columns and training medians. It uses 100 bootstrap trees, square-root feature subsampling, unrestricted depth, default class weighting, seed 42 and one worker (scikit-learn 1.7.2). Its hyperparameters were fixed before scoring the forest. The earlier centroid scores were already known. Treat this as a baseline comparison on one split.

For a group summary, take the most frequent snapshot prediction in each observed (set, marker) pair. A group may pool several physical events. Recovering event-level recall, fault-to-attack rates and detection delays requires an original run/event identifier with row membership and event timing. Independent normal-run evaluation also requires confirmation of the recording boundaries across files.
