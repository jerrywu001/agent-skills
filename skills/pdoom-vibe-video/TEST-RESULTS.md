# Validation results — V3.0 (2026-12-03)

## Passed in the packaging environment

- `python3 -m unittest discover -s tests -v` — **28/28 passed**: 8 inherited bootstrap/engine-comparison tests and 20 new V3 storyboard tests. The bootstrap tests use temporary Git repositories, including an actual `git clone` with a process-local URL rewrite to a fixture; they do not establish live GitHub access.
- The new tests cover all 24 camera IDs, valid camera data, missing/invalid camera fields, motif/intentional-none modes, energy ranges and gaps, shot gaps/overlaps, event bounds, handoffs and match-cut invariants, typography, source candidates, review criteria, and explicit legacy mode.
- `python3 scripts/check_storyboard.py assets/storyboard.template.json` — PASS (3 scenes, 4 shots, 12 seconds, 1920×1080 at 60 fps). This verifies planning structure, not render quality.
- `python3 -m compileall -q scripts tests` — passed.
- Actual V2 ZIP was unpacked and updated. `ensure_pdoom.py`, `compare_engine.py`, `contact_sheet.py`, `probe_video.py` and `tests/test_bootstrap.py` were retained. The source gate, worktree isolation, runtime reuse rules and review requirements were preserved.
- Re-read public pdoom main documents/source listed in `references/source-audit.md`; rechecked the uploaded reference MP4 metadata and the chart-to-canyon contact sheet. The original clip's render parameters and exact base revision remain unknown.

## Not verified

- `git ls-remote https://github.com/mexicat/pdoom-video.git HEAD` again failed with DNS resolution error. Live upstream clone, immutable remote revision and actual pdoom runtime integration were not verified here. The bootstrap script must obtain and record actual source when run by the user's Agent.
- This is a Skill update, not a camera library or a renderer update. The 24 technique descriptions are not 24 executed camera implementations; no new video or original case was rendered with the upgraded Skill. Real GPU, native preview/export, motion/continuity and visual-quality validation are mandatory on the next relevant video production task.
- No original MP4, music, third-party reference images or font files are redistributed. The case-study records observations and source paths only.
- Existing probe/contact-sheet helpers were syntax checked, not retested on media in this update.

## V3.0.1 — reference-image creative policy patch

- Patched the actual V3.0 archive: global information-only reference-image policy, creative direction, rendered review, README and source-log template. This is a user creative rule, not a newly asserted upstream pdoom feature.
- Re-ran all 28 existing unit tests: PASS; storyboard template validation: PASS. No runtime scripts, schemas or source-gating logic changed.
- No new visual render or live upstream integration was performed for this documentation-only patch. Creative quality must be verified on the next actual production.
