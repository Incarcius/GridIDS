"""Compare direct and two-step decisions on the frozen snapshot benchmark."""
import argparse
import json
from pathlib import Path

import numpy as np
from sklearn.ensemble import RandomForestClassifier

from baseline import ATTACK, CLASSES, FEATURES, HOLDOUT, NORMAL, impute, load_archive, split


LOGS = [f"control_panel_log{i}" for i in range(1, 5)] + [f"relay{i}_log" for i in range(1, 5)]
ANGLES = [f"R{relay}-PA{phase}:{'VH' if phase <= 3 else 'IH'}"
          for relay in range(1, 5) for phase in range(1, 7)]
REVIEW_CLASSES = CLASSES + ["review"]


def power_components(rows):
    """Replace raw angles with real and imaginary parts of V * conjugate(I)."""
    base_width = len(FEATURES) + len(LOGS)
    magnitudes = rows[:, :len(FEATURES)].reshape(-1, 4, 6)
    angles = rows[:, base_width:].reshape(-1, 4, 6)
    delta = np.deg2rad(angles[:, :, :3] - angles[:, :, 3:])
    product = magnitudes[:, :, :3] * magnitudes[:, :, 3:]
    real = (product * np.cos(delta)).reshape(-1, 12)
    reactive = (product * np.sin(delta)).reshape(-1, 12)
    return np.column_stack((rows[:, :base_width], real, reactive))


def fit_forest(x, y):
    return RandomForestClassifier(n_estimators=100, random_state=42, n_jobs=1).fit(x, y)


def confusion(actual, predicted):
    matrix = np.zeros((3, 3), dtype=int)
    np.add.at(matrix, (actual, predicted), 1)
    return matrix


def summarize(name, actual, predicted):
    matrix = confusion(actual, predicted)
    print(name, "(rows = actual, columns = predicted; attack, fault, normal)")
    print(matrix)
    print("Recall:", ", ".join(f"{v:.2%}" for v in matrix.diagonal() / matrix.sum(axis=1)))
    print(f"Faults called attacks: {matrix[1, 0]}/{matrix[1].sum()}\n")


def two_step(train, labels, test, *, review=False):
    n = len(FEATURES)
    disturbed_train = labels != CLASSES.index("normal")
    gate = fit_forest(train[:, :n], disturbed_train)
    disturbed = gate.predict(test[:, :n])
    predicted = np.full(len(test), CLASSES.index("normal"))
    if disturbed.any():
        diagnosis = fit_forest(train[disturbed_train], labels[disturbed_train])
        scores = diagnosis.predict_proba(test[disturbed])
        decisions = diagnosis.classes_[scores.argmax(axis=1)]
        if review:
            decisions[scores.max(axis=1) < 0.60] = REVIEW_CLASSES.index("review")
        predicted[disturbed] = decisions
    return predicted, disturbed


def check_locations(x, ids, groups, labels, pool):
    # Keep file IDs and attack templates fixed as the held-out fault locations change.
    attacks = sorted(ATTACK - HOLDOUT)[::4]
    report = {"classes": CLASSES, "validation_files": [9, 10, 11, 12],
              "validation_attack_templates": attacks, "folds": []}
    for faults in ([1, 4], [3, 6]):
        held = np.isin(ids, attacks + faults)
        train = pool & (groups <= 8) & ~held
        valid = pool & (groups >= 9) & (held | (ids == NORMAL))
        if (set(groups[train]) & set(groups[valid]) or
                set(ids[train]) & set(ids[valid]) != {NORMAL} or
                set(ids[valid]) != set(attacks + faults + [NORMAL])):
            raise ValueError("Location split invariant failed")
        a, b = impute(x[train], x[valid])
        pred, disturbed = two_step(a, labels[train], b)
        results = {}
        for scenario in faults:
            mask = ids[valid] == scenario
            results[scenario] = dict(snapshots=int(mask.sum()), passed_gate=int(disturbed[mask].sum()),
                                     called_attack=int((pred[mask] == CLASSES.index("attack")).sum()))
        report["folds"].append(dict(held_out_faults=faults, training_rows=int(train.sum()),
                                    confusion=confusion(labels[valid], pred).tolist(), fault_counts=results))
    return report


def run(archive, location_check=False, snapshot=None, review=False, angles=False, power=False):
    fields = FEATURES + LOGS + (ANGLES if angles or power else [])
    x, ids, groups, _ = load_archive(archive, fields)
    if power:
        x = power_components(x)
    train, test, labels = split(ids, groups)
    if location_check:
        report = check_locations(x, ids, groups, labels, train)
        if angles:
            report["diagnosis_angle_columns"] = ANGLES
        if power:
            report["diagnosis_features"] = "magnitudes, logs, real and imaginary V*conj(I) for each relay and phase"
        print(json.dumps(report, indent=2))
        return
    if snapshot is not None:
        values = json.loads(snapshot.read_text(encoding="utf-8-sig"))
        if not isinstance(values, dict) or set(values) != set(fields):
            raise ValueError("Expected exactly these named inputs: " + ", ".join(fields))
        if any(type(values[k]) not in (int, float) for k in fields):
            raise ValueError("Snapshot fields must be numeric")
        row = np.array([[values[k] for k in fields]], dtype=float)
        log_columns = slice(len(FEATURES), len(FEATURES) + len(LOGS))
        if not np.isfinite(row).all() or not np.isin(row[:, log_columns], [0, 1]).all():
            raise ValueError("Use finite readings and binary log flags")
        a, b = impute(x[train], power_components(row) if power else row)
        prediction, disturbed = two_step(a, labels[train], b, review=review)
        print(json.dumps({"disturbance_detected": bool(disturbed[0]), "prediction": REVIEW_CLASSES[prediction[0]]}))
        return
    n = len(FEATURES)
    for name, mask in [("train", train), ("test", test)]:
        logs = x[mask, n:n + len(LOGS)]
        if not np.isin(logs, [0, 1]).all():
            raise ValueError("Unexpected log code in audited archive")
        print(f"{name}: {np.any(logs, axis=1).sum()}/{len(logs)} rows with a log flag")
    a, b = impute(x[train], x[test])
    y, actual = labels[train], labels[test]
    if review:
        predicted, _ = two_step(a, y, b, review=True)
        matrix = np.zeros((len(CLASSES), len(REVIEW_CLASSES)), dtype=int)
        np.add.at(matrix, (actual, predicted), 1)
        print("Rows:", CLASSES, "Columns:", REVIEW_CLASSES)
        print(matrix)
        print(f"Review queue: {matrix[:, -1].sum()}/{len(actual)} snapshots")
        return
    direct = fit_forest(a, y).predict(b)
    predicted, disturbed = two_step(a, y, b)
    summarize("One-step forest with logs", actual, direct)
    summarize("Two-step forest with logs", actual, predicted)
    print("Held-out examples (first snapshot per true class and first mistake):")
    examples = [np.flatnonzero(actual == i)[0] for i in range(3)]
    mistakes = np.flatnonzero(actual != predicted)
    if mistakes.size:
        examples.append(mistakes[0])
    for i in dict.fromkeys(examples):
        row = np.flatnonzero(test)[i]
        group = groups[row]
        file_row = np.count_nonzero(groups[:row + 1] == group)
        decision = "disturbance" if disturbed[i] else "normal"
        print(f"set {group}, record {file_row}: gate={decision}, predicted={CLASSES[predicted[i]]}, "
              f"actual={CLASSES[actual[i]]}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--check-locations", action="store_true", help="Validate inside original training data")
    modes.add_argument("--snapshot", type=Path, help="Classify one JSON object containing the named inputs")
    features = parser.add_mutually_exclusive_group()
    features.add_argument("--angles", action="store_true", help="Include 24 phase angles in the diagnosis")
    features.add_argument("--power", action="store_true", help="Use 24 per-phase power components in the diagnosis")
    parser.add_argument("--review", action="store_true", help="Send disturbances with a top diagnosis score below 0.60 to review")
    args = parser.parse_args()
    if args.check_locations and args.review:
        parser.error("--review applies to the benchmark or one snapshot")
    run(args.archive, args.check_locations, args.snapshot, args.review, args.angles, args.power)
