# Riffer Git-history integration

The former standalone Riffer repository is retained as a local evidence lab,
but its clean research lineage is now absorbed into this repository's Git
history as a second-parent lineage.

Sanitized source tip:
23456b6363f14381211dbff5c8589e96664fa2d8

The sanitized lineage excludes:
- raw runtime evidence
- Ghidra project databases
- installer/binary/archive payloads
- manuals/PDFs and generated MIDI/audio/image artifacts
- license/unlock experiment helpers

The canonical working-tree models, tests, research narrative and tooling remain
under products/riffer/.

The merge is intentionally an ours-merge: the suite tree remains canonical,
while the historical Riffer commits stay reachable for archaeology and exact
change provenance.
