# Snapshot benchmark results

## Does pairing voltage with current help?

For each phase at each relay, we derived two power-related measurements from the voltage magnitude, current magnitude and their angle difference. All three variants used the same two-step classifier and location splits. The power variant detected 62 additional attack snapshots in the first round and 33 in the second compared with the default. It also raised 48 additional attack alarms across 2,639 distinct physical fault snapshots. The default remains the simpler model. These are development comparisons on previously examined scenarios.

| Measurements available to the diagnosis stage (all include logs) | Faults called attacks across four locations, out of 2,639 | Attacks detected in round 1, out of 3,396 | Attacks detected in round 2, out of 3,396 |
|---|---:|---:|---:|
| Magnitudes | 2,401 | 3,084 | 3,200 |
| Magnitudes and angles | 2,471 | 3,151 | 3,101 |
| Magnitudes and derived power components | 2,449 | 3,146 | 3,233 |

The two rounds share attack snapshots, so adding their attack counts would double-count cases. [Per-location results and confusion matrices](results/location-power.json)

## Does adding phase angles help?

Adding 24 voltage and current phase angles to the second decision produced **70 more false attack alarms on 2,639 distinct fault snapshots** across four held-out locations (2,401 without angles, 2,471 with angles). Three locations got worse. At the fourth, near the far end of line 1, false alarms fell from 438 to 431 out of 471. The default detector therefore keeps the original inputs.

| Held-out part of each line | Fault snapshots called attacks, original → with angles | Attack snapshots detected, original → with angles |
|---|---:|---:|
| 10–19% | 1,129 → 1,162 of 1,253 | 3,084 → 3,151 of 3,396 |
| 80–90% | 1,272 → 1,309 of 1,386 | 3,200 → 3,101 of 3,396 |

Both runs used the same first decision, snapshot rows and training settings. All 24 angle columns were finite in the original training partition. The two rounds reuse the same attack and normal validation rows, so their attack counts must be interpreted separately. The angle comparison uses files 1–12 only for fitting and scoring. Its results apply to the released signed angles on this testbed. [Original counts](results/location-check.json) · [Angle counts and full confusion matrices](results/location-angles.json)

## Ongoing prototype

**Effect of the review threshold.** At a class-score cutoff of 0.60, the detector flagged 402 of 4,175 held-out snapshots (9.6%) for review. These included 279 attacks, 109 faults and 14 normal snapshots. Among 920 faults, automatic attack alerts fell from 829 to 760. Among 2,459 attacks, automatic detections also fell, from 2,206 to 2,025. Of the 279 deferred attacks, the original detector had labeled 181 as attacks and 98 as faults. The benchmark measured automated decisions and queue size. Operator accuracy and review time were outside its scope.

| Actual snapshot | Called attack | Called fault | Called normal | Sent to review |
|---|---:|---:|---:|---:|
| Attack | 2,025 | 143 | 12 | 279 |
| Fault | 760 | 47 | 4 | 109 |
| Normal | 155 | 7 | 620 | 14 |

The one-step and two-step detectors received the same electrical measurements and eight device-log flags on the same split. The two-step version caught 25 additional attack snapshots and called four additional fault snapshots attacks. In the two-step version, the first decision passed 916 of the 920 real fault snapshots on as disturbances. The second decision labeled 829 of those 916 as attacks. Distinguishing the cause of a disturbance remains the main difficulty on this split.

| Detector | Actual class | Called attack | Called fault | Called normal | Recall |
|---|---|---:|---:|---:|---:|
| One-step | Attack | 2,181 | 260 | 18 | 88.69% |
| One-step | Fault | 825 | 88 | 7 | 9.57% |
| One-step | Normal | 145 | 9 | 642 | 80.65% |
| Two-step | Attack | 2,206 | 241 | 12 | 89.71% |
| Two-step | Fault | 829 | 87 | 4 | 9.46% |
| Two-step | Normal | 167 | 9 | 620 | 77.89% |

The fault-to-attack rates were 89.67% and 90.11%, respectively. The earlier baseline scores on this test split were already known. The log flags appear in the offline records and their availability at decision time is unverified.

## Electrical-only baselines

On the same 4,175 test snapshots, the forest recovered 2,167 of 2,459 attacks (88.13%), up from 128 (5.21%) for nearest centroid. It also labeled 821 of 920 physical faults as attacks (89.24%), up from 38 (4.13%). Both held-out fault templates had an attack plurality in each of the three forest test files. Neither baseline met both aims of recognizing attacks and avoiding attack alarms on faults.

**Nearest centroid**

| Actual snapshot | Predicted attack | Predicted fault | Predicted normal | Recall |
|---|---:|---:|---:|---:|
| Attack | 128 | 736 | 1,595 | 5.21% |
| Fault | 38 | 306 | 576 | 33.26% |
| Normal | 0 | 301 | 495 | 62.19% |

**Random forest**

| Actual snapshot | Predicted attack | Predicted fault | Predicted normal | Recall |
|---|---:|---:|---:|---:|
| Attack | 2,167 | 276 | 16 | 88.13% |
| Fault | 821 | 91 | 8 | 9.89% |
| Normal | 139 | 14 | 643 | 80.78% |

Each percentage uses the observed number of snapshots in the corresponding true class. The six file-and-fault-template groups cover two distinct mid-line fault templates. The physical-event denominator is unknown.

**Scope.** The training classes contain 33,612 attack, 8,046 fault and 3,609 normal rows. Test sets 13–15 share no file with training. All tested attack and fault templates are unseen, while the normal template appears in both partitions. No test snapshot exactly matched a training snapshot on all 24 inputs, and all selected inputs were finite. Neighboring operating points, related templates and repeated testbed conditions can still resemble one another. Sampled records from a common scenario are correlated. The observed rates describe this split on one testbed. The prior paper's anomaly alarms used a different task and evaluation unit, so a percentage improvement over it would be unsupported.

## Faults near the ends of both lines

The original comparison held out faults in the middle section of each line. Two further rounds checked the opposite ends of both lines using only the original training partition. The detector was refitted in each round, with the same settings. Its second decision continued to confuse real faults with attacks at all four locations.

| Fault location | Fault snapshots | Detected a disturbance | Called an attack |
|---|---:|---:|---:|
| Line 1, 10–19% | 439 | 422 | 374 (85.2%) |
| Line 2, 10–19% | 814 | 814 | 755 (92.8%) |
| Line 1, 80–90% | 471 | 462 | 438 (93.0%) |
| Line 2, 80–90% | 915 | 915 | 834 (91.1%) |

Percentages use all fault snapshots at each location. The repeated error across locations supports investigating the attack-versus-fault decision. These observations come from two lines on one testbed, with several snapshots potentially describing the same incident. Variation in these percentages cannot establish a causal effect of location. [Protocol](README.md) · [Full counts and confusion matrices](results/location-check.json)

## Summary of findings

- Built a two-stage detector for attacks, line faults and normal operation using MSU/ORNL grid readings and device logs. On 4,175 held-out snapshots, traced 829 false attack alarms to the stage that classifies the cause of a disturbance.
- Tested whether 24 additional phase-angle measurements reduced false alarms near the ends of two transmission lines. The added inputs produced 70 more false alarms across 2,639 fault snapshots, supporting the simpler default.
