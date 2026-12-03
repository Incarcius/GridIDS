"""Reproduce the PMU-only benchmark from the authors' multiclass archive."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np


ARCHIVE_HASH = "ba27c1fa81c53fe2718734b9c6311a41b93cd73c86de0f86e59566a6d70e8555"
CLASSES = ["attack", "fault", "normal"]
ATTACK = set(range(7, 13)) | set(range(15, 31)) | set(range(35, 41))
FAULT = set(range(1, 7))
MAINTENANCE = {13, 14}
NORMAL = 41
# Two mid-line faults and every fourth documented attack template, before fitting.
HOLDOUT = {2, 5} | set(sorted(ATTACK)[::4])
FEATURES = [f"R{relay}-PM{phase}:{'V' if phase <= 3 else 'I'}"
            for relay in range(1, 5) for phase in range(1, 7)]


def read_set(path, features=FEATURES):
    with path.open(encoding="ascii") as stream:
        names = []
        for line in stream:
            if line.lower().startswith("@attribute "):
                names.append(line.split(maxsplit=2)[1])
            if line.strip().lower() == "@data":
                break
        if len(names) != len(set(names)) or names[-1:] != ["marker"]:
            raise ValueError(f"Unexpected schema in {path.name}")
        indices = [names.index(name) for name in features]
        records, markers = [], []
        for row in csv.reader(stream):
            if not row:
                continue
            if len(row) != len(names):
                raise ValueError(f"Unexpected record width in {path.name}")
            markers.append(int(row[-1]))
            records.append([float(row[i]) if row[i] != "?" else np.nan for i in indices])
    x = np.array(records)
    x[~np.isfinite(x)] = np.nan
    unknown = set(markers) - (ATTACK | FAULT | MAINTENANCE | {NORMAL})
    if unknown or not markers:
        raise ValueError(f"Empty set or undocumented scenario in {path.name}: {unknown}")
    return x, np.array(markers)


def impute(train, test):
    median = np.nanmedian(train, axis=0)
    if not np.isfinite(median).all():
        raise ValueError("An entire training feature is missing")
    train = np.where(np.isnan(train), median, train)
    test = np.where(np.isnan(test), median, test)
    return train, test


def nearest_centroid(train, labels, test):
    scale = train.std(axis=0)
    scale[scale == 0] = 1
    centers = [train[labels == i].mean(axis=0) for i in range(len(CLASSES))]
    distances = [np.square((test - center) / scale).sum(axis=1) for center in centers]
    return np.argmin(distances, axis=0)


def load_archive(archive, features=FEATURES):
    with archive.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != ARCHIVE_HASH:
            raise ValueError("Archive checksum differs from the audited release")
    blocks, markers, sets = [], [], []
    counts = {}
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["tar", "-xf", str(archive.resolve()), "-C", tmp], check=True)
        for group in range(1, 16):
            x, ids = read_set(Path(tmp) / f"data{group} Sampled Scenarios.csv.arff", features)
            blocks.append(x)
            markers.append(ids)
            sets.append(np.full(len(ids), group))
            counts[group] = {int(i): int(n) for i, n in zip(*np.unique(ids, return_counts=True))}
    x, ids, groups = map(np.concatenate, (blocks, markers, sets))
    return x, ids, groups, counts


def split(ids, groups):
    held = np.isin(ids, sorted(HOLDOUT))
    eligible = ~np.isin(ids, sorted(MAINTENANCE))
    train = eligible & (groups <= 12) & ~held
    test = eligible & (groups > 12) & (held | (ids == NORMAL))
    shared = set(ids[train]) & set(ids[test])
    if shared != {NORMAL} or set(groups[train]) & set(groups[test]):
        raise ValueError("Split invariant failed")
    labels = np.select([np.isin(ids, sorted(ATTACK)), np.isin(ids, sorted(FAULT)),
                        ids == NORMAL], [0, 1, 2], default=-1)
    return train, test, labels


def evaluate(archive, model="centroid"):
    x, ids, groups, counts = load_archive(archive)
    train, test, labels = split(ids, groups)
    eligible = labels >= 0
    train_x, test_x = impute(x[train], x[test])
    if model == "centroid":
        pred = nearest_centroid(train_x, labels[train], test_x)
    elif model == "forest":
        from sklearn.ensemble import RandomForestClassifier

        forest = RandomForestClassifier(n_estimators=100, random_state=42, n_jobs=1)
        forest.fit(train_x, labels[train])
        pred = forest.predict(test_x)
    else:
        raise ValueError(f"Unknown model: {model}")
    matrix = np.zeros((3, 3), dtype=int)
    np.add.at(matrix, (labels[test], pred), 1)
    votes = []
    for group in sorted(set(groups[test])):
        for marker in sorted(set(ids[test])):
            mask = (groups[test] == group) & (ids[test] == marker)
            if not mask.any():
                continue
            totals = np.bincount(pred[mask], minlength=3)
            votes.append(dict(set_id=int(group), scenario=int(marker), votes=totals.tolist(),
                              prediction=CLASSES[totals.argmax()]))
    # Exact input-vector overlap, before imputation; canonicalize NaNs and signed zero.
    keys = np.where(np.isnan(x), np.inf, x) + 0.
    seen = {row.tobytes() for row in keys[train]}
    matched = [row.tobytes() in seen for row in keys[test]]
    report = dict(archive_sha256=ARCHIVE_HASH, classes=CLASSES, features=FEATURES,
                held_out_event_scenarios=sorted(HOLDOUT), counts_by_set_and_scenario=counts,
                total_rows=len(x), maintenance_rows=int((~eligible).sum()),
                unused_eligible_rows=int((eligible & ~train & ~test).sum()),
                train_counts=np.bincount(labels[train]).tolist(), test_counts=matrix.sum(1).tolist(),
                missing_feature_values_train=int(np.isnan(x[train]).sum()),
                missing_feature_values_test=int(np.isnan(x[test]).sum()),
                test_rows_matching_train_by_class=np.bincount(labels[test][matched], minlength=3).tolist(),
                snapshot_confusion=matrix.tolist(), snapshot_recall=(matrix.diagonal()/matrix.sum(1)).tolist(),
                fault_snapshot_attack_rate=float(matrix[1, 0]/matrix[1].sum()),
                fault_groups_called_attack=sum(v["prediction"] == "attack" for v in votes if v["scenario"] in FAULT),
                fault_groups=sum(v["scenario"] in FAULT for v in votes), set_scenario_votes=votes)
    if model == "forest":
        report.update(model="RandomForestClassifier", parameters=forest.get_params())
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--model", choices=["centroid", "forest"], default="centroid")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = evaluate(args.archive, args.model)
    output = args.output or Path("benchmark.json" if args.model == "centroid" else "forest.json")
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("Snapshot confusion (attack, fault, normal):", report["snapshot_confusion"])
    print("Fault groups predicted attack:", report["fault_groups_called_attack"], "/", report["fault_groups"])
