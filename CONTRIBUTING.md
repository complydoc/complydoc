# Contributing

Thank you for helping. If complydoc is useful to you, a star on the repository helps other
engineers find it.

## Picking an issue

Comment on the issue to be assigned before you start, and wait for it: the first person
assigned takes it. A pull request for an issue assigned to someone else is closed, so that
two people do not do the same work. One issue per pull request, with its tests.

## Setup

```bash
make install-all   # dependencies, optional extras and the spaCy model
make check         # lint, types and tests, as CI runs them
make               # list every target
```

`make tool` installs the working tree as the global `complydoc`; re-run it after each change
you want on your PATH. `make unslop` flags leftovers and attribution in what your branch adds.

## Tests

Assert on behaviour: CLI help text and Rich tables wrap differently in CI. Calibrate
thresholds on real pages. Identifiers in fixtures are test values (a published test card
number, the ISO 13616 example IBAN, an Ofcom drama-range phone number, invented names).

## Performance at scale

`make -s bench-scale N=1000` generates 1,000 mixed documents, runs `complydoc audit` on them
and prints the time, documents per second, peak memory and report size as JSON. Run it on
`development` and on your branch when a change could make an audit slower.
[The benchmark's README](examples/scale-benchmark/README.md) explains how to compare the two.

## Branches and releases

Work lands on `development`, on a branch named `<type>/<issue>-<slug>`; `main` receives
fast-forward merges for releases. Releases increment the patch number. The minor number
changes only for a breaking change to the report JSON or a config key. `schema_version` in
the report JSON is versioned separately.

```bash
make release-check   # version, changelog and tree agree
git tag -a "v$VERSION" -m "complydoc v$VERSION"
git push origin "v$VERSION"
```

Publishing the draft release runs `publish.yml`, which uploads to PyPI through Trusted
Publishing and lists the version in the MCP Registry.
