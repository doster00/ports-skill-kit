# Measuring peak RSS without GNU time on the console

- On the RG43H with dArkOS, the Witcher 2 ARM64 test had `python3` and `timeout`, but the console had no `/usr/bin/time`.
- Run `timeout` with `subprocess.run` and, after it exits, read `resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss`. On Linux the value is in KiB. The script also records the exit code and collects `free -k` before and after.
- Use a fresh Python process for each round. The metric gives the largest individual RSS in the tree of waited-for children. To measure aggregate memory, GPU, or the lowest system headroom during the run, use dedicated sampling.
- Script to copy: `<ports>/witcher2/scripts/boot-rg43h.sh`. Evidence: `<ports>/witcher2/experiments/2026-12-10-rg43h-headless.md`.
