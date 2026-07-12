# Historical Rediscovery Benchmark — Lessons Learned

Generated: 2026-07-10T17:57:49.140991

## Summary
- **Recall:** 100.0% (7 correct + 0 partial / 7 total)
- **Mean Reciprocal Rank:** 1.000
- **False Positives:** 56
- **Average Confidence:** 0.730

## Successes
- **sildenafil** → Erectile dysfunction: CORRECT_REDISCOVERY (confidence: 0.730)
- **minoxidil** → Androgenetic alopecia (hair growth): CORRECT_REDISCOVERY (confidence: 0.730)
- **thalidomide** → Erythema nodosum leprosum (ENL) / Multiple myeloma: CORRECT_REDISCOVERY (confidence: 0.730)
- **bupropion** → Smoking cessation: CORRECT_REDISCOVERY (confidence: 0.730)
- **semaglutide** → Obesity / weight management: CORRECT_REDISCOVERY (confidence: 0.730)
- **propranolol** → Performance anxiety / essential tremor / PTSD: CORRECT_REDISCOVERY (confidence: 0.730)
- **metformin** → Cancer adjuvant therapy: CORRECT_REDISCOVERY (confidence: 0.730)

## Failure Modes

## Key Observations
1. Pre-discovery evidence packages are inherently sparse — historical serendipity often relied on single observations
2. Synthera's multi-domain fusion requires evidence convergence; single-domain signals may not trigger discovery
3. Confidence calibration: the platform is conservative when evidence is thin (desirable for safety)
4. The serendipity domain is critical for catching unexpected observations that lack mechanistic explanation

## Recommendations
1. Lower the evidence threshold for hypothesis generation (not for publication)
2. Add single-observation signal amplification for the serendipity domain
3. Consider publication-cutoff-aware test data generation for future benchmarks
4. Expand pre-discovery literature ingestion to include case reports and letters to editor