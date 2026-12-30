# Taking part

Questions, bug reports and planets that look wrong are all welcome. For a wrong-looking planet, please give the seed,
the level, any settings you changed and the output of `python -m pip list`.

## Set up

```
python -m pip install -e ".[exact,test]"
python -m pytest
```

The tests take about a minute. `python -m pytest --all-seeds` also checks all 20 reference planets and takes about
three minutes.

When a change moves planets, run `python tools/earth_table.py` with the exact dependencies and compare the
table with the README. For a smaller experiment try `python tools/earth_table.py --settings custom.json --seeds 8 12`.
The range check uses the unrounded medians.

## Rules for changes

Add a line to [the changelog](CHANGELOG.md) for each change a user would notice.
If the same seed and settings now give a different planet, use the heading
“Changes that move planets”.

- **A change that moves planets must say so.** Any change to the order of random draws, or to arithmetic, can change
  every planet. The tests in `tests/test_reference.py` will show it. Such a change needs a reason and a new version
  number, and it makes the reference file again.
- **Run `python tools/make_reference.py` to make the reference file again.** It needs the exact versions from the
  `exact` extra (`numpy==2.2.6`, `scipy==1.15.3`) and stops and says why with any other version. `python
  tools/make_reference.py --list` only lists the planets that moved and by how much, and writes nothing.
- **Every new number needs a source** in [docs/SCIENCE.md](docs/SCIENCE.md), or an honest "chosen" or "tuned".
- Refuse a planet that breaks a rule rather than patching it.

## Jobs

The open jobs are on the [issues page](https://github.com/shantanu2209/planetwright/issues). Those marked "good first
issue" are the smaller ones, and those marked "help wanted" are larger. Each says why it matters and how you know it's
done.

Please comment on a job before you start, so that two people don't do the same one. For anything that isn't listed, open
an issue first and describe your idea. That matters most for erosion, rivers and climate, which are large and touch
everything else.

Reviews of other people's changes are welcome. Please say what you ran and what you saw, so that anyone can repeat it.
If a job has had no update for 7 days, it is open to others again. We may also finish a job ourselves if we need it
sooner, and we'll say so on its page first.
