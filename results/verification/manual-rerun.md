# Personal reproduction of the default detector benchmark

I, Hriday Patel ran the four protocol tests and the default one-step and two-step benchmarks from a clean Windows clone on 3 December 2026 using Python 3.12.16 and the pinned project dependencies.

- Commit: `145ff99a5eb07a38851132d2e2955253966fd3ee`
- Dataset SHA-256: `ba27c1fa81c53fe2718734b9c6311a41b93cd73c86de0f86e59566a6d70e8555`
- Commands: `python -m unittest discover -s tests -v` and `python demo.py <archive>` using the clone's virtual environment.
- All four tests passed. Both confusion matrices, recalls, and example predictions matched the [published detector output](../detector/default.txt) in a line-ending-normalized diff.
- Of 920 physical fault snapshots, the two-step detector labeled 829 as attacks, 87 as faults and 4 as normal. It detected 2,206 of 2,459 attack snapshots.
