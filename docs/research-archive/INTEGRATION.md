# Audiomodern RE -> Audiomodern Suite RE

The Audiomodern Suite repository is the canonical Git repository for clean-room
models, reproducible tests, research notes, and suite-level architecture.

Historical research originally lived in /home/kruzi/Work/Research/audiomodern-re.
The Riffer deep-research checkout remains a local evidence/experimentation
workspace at audiomodern-re/riffer-4.1.0.

Integrated here:
- suite-level research reports and manifest
- Riffer deep RE report and non-entitlement research tooling
- Ghidra helper scripts
- clean-room models/tests already maintained under products/riffer

Intentionally not integrated:
- proprietary binaries/installers/ZIPs
- factory/sample/preset content
- Ghidra project databases
- raw runtime capture logs and generated capture dumps
- entitlement/license-bypass helpers and experimental unlock artifacts

Canonical relationship:
- audiomodern-suite-re = versioned, publishable clean-room research + models
- audiomodern-re/riffer-4.1.0 = local evidence lab / raw runtime receipts

Raw evidence is referenced by path and cryptographic receipt where needed,
rather than copied into the canonical repository.
