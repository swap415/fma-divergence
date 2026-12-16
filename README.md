# fma-divergence

Measures CPython math ops that are sensitive to fused multiply-add (FMA) on macos-26, macos-15, linux-64, linux-aarch64, windows-64 and windows-arm64, for Python 3.11-3.15 installed via setup-python and miniconda. Run the `fma-divergence` workflow with workflow_dispatch; the final table job combines all results and uploads `fma-table.md` and `fma-table.csv` as the `fma-table` artifact.
