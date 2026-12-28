# AI-assisted narrative coding pilot (v1)
Date: 28 December 2026. Scope: 64 AI-reviewed, handle/link-redacted English-tagged literal measles posts from the original 2026 data. Text is retained locally only. No claim that the following are validated or exhaustive classes.

## Instructions used for the AI reviewer
Read the post body alone. Assign all supported codes below (multi-label), or O only if none is supported. Use explicit textual evidence, not the poster identity, assumed motive, geographic location, knowledge of the actual case status, or the CDC / Google Trends series. Treat a factual-looking statement as a **claim made by the post**, not verification of its truth. Do not infer novelty or outbreak detection from the content alone. Distinguish genuine questions from rhetorical or headline questions. If the distinction is ambiguous, flag uncertainty rather than forcing a new label. Do not browse or invent the missing thread/link context. A post can have several labels.

| Code | Definition |
|---|---|
| E | Explicit firsthand personal/close-family experience involving illness, exposure, vaccination or immunity status; general opinion and third-person media report do not qualify. Does not establish recent incident or truth. |
| Q | Apparent genuine request for concrete information/source; not rhetorical questions, mockery, quoted headline questions or open-ended political challenges. |
| U | Claim of identifiable outbreak development (cases, deaths, outbreak status, location, public health action or time-specific event); nonverification of the claim. Generic disease facts alone do not qualify. |
| S | Sharing or attribution to external source: link, named news/public-health source, explicit source attribution, or clearly presented report/headline; source identity and accuracy are not assumed. |
| I | Interpretation, explanation, proposed causation, inference or practical interpretation of developments; mere statement or generic opinion without explanation does not qualify. |
| R | Explicit emotional response, evaluative judgment, concern, rhetorical sarcasm or normative reaction; no inferred subjective state beyond the wording. |
| P | Explicit political/institutional discourse or discussion of agency/policy/responsibility. A source citation alone is not enough. |
| O | Other / insufficient content for any supported code. Exclusive. |

Text can mention measles metaphorically or incidentally; such records remain in the literal baseline. A claim of new outbreak information cannot be established from the post alone; independent source/timing verification would be required.

## Sampling
No outcome data were used to select records. Deterministic SHA-256 ordering of private URI + fixed salt, eight records per seven disjoint event/rest strata, plus four additional experience-cue and four question-cue positives. 64 English-tagged records; enriched and event-stratified, not a random sample of the overall corpus. IDs S001-S064 follow fixed stratum and hash order. The local ZIP or JSONL, code and private worksheet reproduce the text and row pointer; no raw text or identifier is present in shared outputs.

## Results and validation
The AI reviewer (ChatGPT, text-only in this research session) applied this codebook directly to all 64 sample texts. The labels are based on those texts, not computed from cue flags or outcome values. The AI had seen aggregate results during the session, so this is not an independent or outcome-blinded assessment. These are **AI pilot labels, not human gold labels**. ai_pilot_labels.csv retains the assignments and uncertainty flag. sample_cue_predictions.csv contains deterministic rule predictions for comparison only. ai_vs_cue_agreement.csv describes differences between two provisional methods on this deliberately stratified pilot. It is not accuracy or generalization evidence. The collaborator used the human-review worksheet, which presented the rubric without revealing the frozen AI labels, and supplied 20 completed decisions. The review ended after S020 and covers three strata only. score_human_review.py allows explicit partial review and reports paired agreement; HUMAN_REVIEW_NOTE.md documents limited coverage and results. The remaining 44 AI-coded records are unreviewed by the human reviewer. Neither the AI sample labels nor unsupervised clusters were treated as ground truth.

## Public release note
The original codebook above refers to private supporting pilot inputs and notes retained by the research collaborators. These record-level files and the private worksheet are deliberately **not** distributed in this release. Consult the published aggregate `human_review_summary.json`, `human_agreement.csv` and `ai_vs_cue_agreement.csv` plus the extension's METHODS.md.
