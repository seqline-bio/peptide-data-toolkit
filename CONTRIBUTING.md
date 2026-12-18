# Contributing

Use the commands in the [README](README.md) to run the Python suite and browser checks. The generated web app, build artifacts and dependency folders stay out of Git. When adding files intended for the source download, review and update `web/source-files.txt` with their relative paths.

## Propose a check

Include a fictional input row, expected finding code and a counterexample where the check should stay silent. Explain the measurement basis, matching scope and how missing evidence is handled. Test normal cases, boundaries and conflicting units. Keep supplier conventions out of shared defaults. Add regression tests and document changes to field meaning and status.

Never include a real order, identifying details, private correspondence, access tokens, or unpublished laboratory documents. Use your own examples or material you have permission to share. Contributions to this project are offered under the MIT license.
