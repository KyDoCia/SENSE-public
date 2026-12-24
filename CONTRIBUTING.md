# Contributing to SENSE

Thanks for helping build practical, provider-independent engineering tools.

1. Discuss the problem and a reproducible example in an issue. Look for existing work before adding a feature.
2. Create a branch from the intended base and keep changes focused.
3. Use Python 3.10+ and run `python -m unittest discover -s tests -v`, `python scripts/validate_skills.py`, and `python scripts/benchmark_repository.py`.
4. Include a regression test for each bug fix and document the observed evidence and limitations.
5. Submit a pull request with the problem, changes, commands actually run, and remaining risks. Model-generated work receives the same review as any other change.

Keep agent tools opt-in, dependency-light, and project-local. Never share private code, credentials, proprietary assets or identifiable user data in issues, examples or fixtures. If a contribution incorporates third-party code or assets, identify the source and license and retain required notices. Only submit contributions you have the right to license under the project license. Read [SECURITY.md](SECURITY.md) for vulnerabilities instead of creating a public exploit issue.

First contributions: add edge-case tests, improve Windows onboarding, validate a skill on a real authorized project, or add an evidence-backed context retrieval fixture. Report unsuccessful results too. Do not invent usage, benchmark gains or testimonials.
