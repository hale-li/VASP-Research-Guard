# Maintainer handoff

This document accompanies the v0.1.0 development snapshot. See README for the
CLI, scientific scope and limitations; RESEARCH for source comparison; and
VALIDATION for verified test outcomes. No real VASP output is included.

For a release:
1. Review the code and synthetic tests, including unsupported formats and
   conservative unknown states.
2. Confirm the publisher has rights to release all contributions under MIT.
3. Verify the intended GitHub account, commit author, repository write and
   release permissions, and run sensitive-information checks.
4. Create the repository and publish only with the owner's explicit approval.
5. Check GitHub Actions results for the exact main commit, then tag and release
   that same reviewed commit as v0.1.0. Update URLs and release notes honestly.

Open limitations: no selective-dynamics projection, stress/cell convergence,
job scheduler status, live watch service, or generalized parser. File snapshot
checks cannot guarantee consistency across files or detect every mutation.
