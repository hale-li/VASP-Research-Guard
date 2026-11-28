# Contributing

Thank you for helping improve reliable research tooling.

1. Describe the scientific question and expected evidence before implementing.
2. Add independently constructed, nonconfidential regression tests. Never add
   real unpublished output, proprietary VASP files, credentials, or personal
   paths. Keep fixtures small and state their synthetic origin.
3. Preserve uncertainty rather than treating missing evidence as success.
4. Run `python -m pytest` and `python -m build`; describe environments and
   failures honestly in the change.
5. Explain scientific assumptions and limitations with primary references.

Contributions are accepted under the repository's MIT license; contributors must
have the right to submit their changes. Do not copy third-party code or fixtures
without establishing license compatibility and preserving required notices.
