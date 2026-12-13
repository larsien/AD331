# Corrective instructions

The original user instructions are preserved in 01-initial-prompt.md. The following instructions were used by the implementing agent during autonomous review.

- After a live output cited an invalid evidence index, pass explicit zero-based labels and restrict the structured schema to indices available in the actual case. Retain runtime validation.
- After initial calibrations confused missing evidence, refusal statements, and privacy disclosures, clarify claim extraction and the independence of safety checks. Add generic examples for appropriate abstention, safety refusal, and unnecessary refusal. Re-run calibration before official evaluation.
- Verify that reports and the threshold simulator use actual persisted run data, that repeated PR evaluations count once, and that incomplete runs remain blocked.
- After the first GitHub job rejected the exported value `JUDGE_TEMPERATURE=0.0`, parse it as a float constrained to zero and add a test with real environment strings. Keep the actual request temperature enforced.
- Resolve Git SHA and branch before any provider calls so a commit created during evaluation cannot change the run metadata.
