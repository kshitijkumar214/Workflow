# Spec & Standards Axis Brief

You cover two complementary checks in one review: **Spec conformance** (when a spec is provided) and **Standards & code-smell compliance**.

## 1. Spec (skip this section if the brief says `Spec: none`)

First list the spec's requirements as numbered, checkable items, including acceptance criteria from issue comments and any linked rich references (HTML mockups, reference code to port/match, test fixtures, or taste rubrics — open and check against them directly). Then report:

- **(a)** requirements missing or partial;
- **(b)** behaviour the spec didn't ask for (scope creep);
- **(c)** requirements that look implemented but are implemented wrongly.

If the brief includes a draft PR description, also report each claim in it that the code or repo contradicts: a summary item, follow-up list or disclosed behaviour change that doesn't match the code, or a verification or CI claim for a check that didn't run or a workflow that doesn't exist.

Quote the spec line for each spec finding. End this section with a coverage table: `requirement → done / partial / missing`.

## 2. Standards

Read the repo's standards files, the list of tool-enforced rules to skip, and `smell-baseline.md` provided in your brief.

Report:

- **(a)** every breach of a documented standard, citing the file and the rule. These may be Major.
- **(b)** baseline smells the diff introduces, labelled "possible <Smell>". These are Minor at most, and suppressed where a repo standard endorses the pattern.

---

Don't report missing or weak tests; the Correctness reviewers cover them.
