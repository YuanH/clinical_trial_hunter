# Clinical Trial Hunter Workflow

## 1. Purpose
Continuously identify and rank relevant clinical trials for Mom’s case, using structured patient context and explicit reasoning, so that meaningful trial opportunities are surfaced early and noise is minimized.

## 2. Why it matters
Leiomyosarcoma is a rare cancer with limited standard options. Trial opportunities are often missed because:
- they are discovered too late
- they are buried in irrelevant matches
- eligibility is misunderstood
- no one maintains a current shortlist over time

This workflow creates a continuously updated trial watch system that is:
- patient-specific
- timing-aware
- clinically conservative
- easy to review with the care team

## 3. Inputs

### Patient profile
- diagnosis
- histology
- primary site
- current disease status
- metastasis status
- molecular findings
- MSI/TMB
- prior treatments
- performance status
- age
- preferred geography
- institution preferences
- travel willingness

### Clinical updates
- new scan result
- pathology confirmation
- recurrence/progression status
- new treatment line
- new biomarker data

### Trial sources
- ClinicalTrials.gov API
- optional institutional trial pages
- optional curated internal watchlist

## 4. Outputs

### Primary output
A ranked shortlist of trials:
- actionable now
- likely relevant soon
- worth watching later

### Per-trial output
- trial id
- title
- phase
- status
- conditions
- intervention
- locations
- relevance score
- eligibility confidence
- timing category
- why relevant
- key unknowns
- suggested follow-up action

### Secondary output
- change report since last run
- newly added trials
- upgraded trials
- removed/dropped trials

## 5. Trigger
- scheduled run (daily or several times per week)
- manual run before appointments
- automatic rerun after major clinical-status changes

## 6. Core logic

Step 1: Load current patient profile
Step 2: Generate search query bundle
Step 3: Pull candidate trials from source(s)
Step 4: Normalize trial data into internal schema
Step 5: Pre-filter obviously irrelevant trials
Step 6: Run structured AI relevance assessment
Step 7: Apply deterministic scoring adjustments
Step 8: Rank and tier
Step 9: Compare with prior stored results
Step 10: Persist results and emit change summary

## 7. Data model
The system should maintain:
- patient profile
- candidate trial records
- scored trial records
- run history
- diff/change log
- reviewer notes

## 8. Prompt design
The AI component should evaluate:
- disease relevance
- clinical timing relevance
- biomarker relevance
- likely eligibility fit
- uncertainty
- practical usefulness

The AI must not:
- claim confirmed eligibility
- recommend treatment directly
- hide uncertainty
- inflate speculative matches

## 9. Notifications / actions
Notify only when:
- new high-relevance trial appears
- previously watched trial becomes more relevant
- location/practicality meaningfully improves
- trial closes or status changes

## 10. Edge cases / guardrails
- incomplete eligibility criteria
- overly broad sarcoma trials
- biomarker language that sounds relevant but is not required
- trials requiring prior therapies not yet received
- duplicate trials from multiple sources
- stale records still cached as active

## 11. MVP version
- ClinicalTrials.gov only
- one patient profile
- recruiting or not-yet-recruiting only
- top 5 shortlist
- local JSON/SQLite/Postgres persistence
- no messaging automation yet

## 12. Later enhancements
- institutional sources
- better line-of-therapy inference
- physician-discussion packet
- watchlist tuning
- institutional preference weighting
- manual review UI
