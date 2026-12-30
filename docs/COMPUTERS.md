# Running planetwright on different computers

The comparison uses the 20 reference planets. A changed digest can reflect a small
difference in height. The last two columns give elapsed time and peak resident memory
for the full command, including writing the files.

| Processor | System | Python | Planets moved | Largest height change | Level 6 | Level 7 |
|---|---|---|---|---|---|---|
| Apple M5 | macOS 26.5.1 | 3.13.15 | 20 of 20 | 0.531 m (seed 424658) | 8.69 s, 789 MiB | 23.03 s, 890 MiB |

To add a row, install the [exact dependencies](../CONTRIBUTING.md#set-up)
(NumPy 2.2.6 and SciPy 1.15.3), then run:

```
python tools/make_reference.py --list
planetwright 7 --level 6
planetwright 7 --level 7
```

On the M5, the comparison printed NumPy warnings during matrix multiplication
but completed all 20 planets. The timings use macOS `/usr/bin/time -l`, with
maximum resident set size converted from bytes to MiB. Level 6 was repeated
because the first run took 910.34 s elapsed for just 8.84 s of CPU time.
