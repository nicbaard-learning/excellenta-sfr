# SFR change spec: jurisdiction-safe framework recommendations

**Service:** Shared Framework Repository (`https://excellenta-sfr.onrender.com`)
**Consumer:** Excellenta TPRM, `app/services/sfr_service.py` (`_call_sfr_recommend_with_fallback`)
**Date:** 2026-10-14

## Problem

`POST /api/recommend/frameworks` treats every filter as optional. When the
combined filters match nothing, it skips some of them, and `jurisdiction` can be
one of the ones skipped. A South African SaaS vendor therefore gets US-only
frameworks.

Observed on 2026-10-14 for a vendor profile `ZA / SaaS / large`:

| Request body | `applied_filters` returned | Recommendations |
|---|---|---|
| `{size: large, category: SaaS, business_model: SAAS, jurisdiction: ZA}` | category, business_model, size | none |
| `{category: SaaS, business_model: SAAS, jurisdiction: ZA}` | category, business_model | none |
| `{size: large, business_model: SAAS, jurisdiction: ZA}` | business_model, size | FedRAMP (US), PCI-DSS, US-FedRAMP (US) |
| `{business_model: SAAS, jurisdiction: ZA}` | jurisdiction, business_model | EMEA-ZA |
| `{jurisdiction: ZA}` | jurisdiction | EMEA-ZA |

Earlier runs returned CMMC and NIST-800-171 for the same profile.

Excellenta now guards against this on its side (2026-10-14): it rejects answers
whose `applied_filters` lacks the jurisdiction and drops frameworks tagged for
other countries. The changes below fix it at the source.

## Required changes

### 1. Jurisdiction is a hard filter (must)

- If `jurisdiction` is supplied, never skip it. Only `category`, `size`/`firm_size`,
  `business_model`, `domain`, `privacy_context` and `threat_profile` may be relaxed.
- If nothing matches even with jurisdiction alone, return an empty
  `recommendations` list with a `note`. Don't fall back to other countries.
- `applied_filters` must keep reporting exactly what was applied. Excellenta
  relies on it.

### 2. Return country-specific plus global frameworks (must)

A framework with an empty `jurisdiction_codes` list is global (PCI-DSS,
ISO 27001, SOC 2, NIST CSF and so on). For a request with `jurisdiction=XX`:

- **Country group:** frameworks whose `jurisdiction_codes` contains `XX`.
  Don't narrow this group by business model, category or size unless those filters
  still leave at least one result. Country law applies regardless of industry.
- **Global group:** untagged frameworks matching the business model, category
  and size filters, relaxed in the existing order if needed.
- Never include a framework tagged only for other countries.
- Add a `scope` field to each recommendation, `"jurisdiction"` or `"global"`, so
  the UI can label them.

Expected result for `ZA / SaaS / large`: EMEA-ZA (jurisdiction) plus relevant
global frameworks such as ISO27001 and PCI-DSS. No FedRAMP, CMMC or NIST-800-171.

### 3. Reject bad input quickly (must)

- An unknown jurisdiction code (e.g. `XX`) currently hangs for more than 90 s.
  Return `422` straight away, listing valid codes or pointing to
  `GET /api/recommend/jurisdictions`.
- An empty body `{}` also hangs for more than 90 s. Return `422` ("at least one
  filter is required") or a bounded, paginated list.

### 4. Expose jurisdiction in the catalogue (should)

- `GET /api/frameworks` items carry `id, code, name, category, is_scf,
  version_count, control_count` but no jurisdiction. Add `jurisdiction_codes`.
- Optionally add a `?jurisdiction=ZA` filter.

This lets Excellenta check catalogue entries without fetching each framework's
detail.

### 5. Human-readable names (should)

`name` currently repeats the code (`"EMEA-ZA"`, `"AICPA-PMF"`), so Excellenta
shows codes to users. Populate `name` with the full title, e.g. "South Africa
(POPIA / SCF mapping)" or "AICPA Privacy Management Framework". Fill
`description`, `publisher` and `source_url` where available.

### 6. Make `/related` useful (could)

`GET /api/frameworks/{id}/related` for EMEA-ZA returns nearly the whole
catalogue, including US defence frameworks. Rank by shared-control overlap and
return the top N, with the overlap percentage, or remove the endpoint.

### 7. Cold-start latency (could)

The first call after idle took about 15 s, and US queries took about 52 s.
Excellenta's request timeout is 8 s, so cold calls fail. Options: keep the
Render instance warm (paid tier or a scheduled `/health` ping), or cache
recommendation results per filter combination.

## Acceptance tests

1. `{jurisdiction: ZA, business_model: SAAS, category: SaaS, size: large}` returns
   EMEA-ZA, and `applied_filters` contains `jurisdiction=ZA`. No framework in the
   result has `jurisdiction_codes` without `ZA`, other than untagged global ones.
2. The same request with `jurisdiction: US` returns no ZA-tagged frameworks.
3. `{jurisdiction: GB}` returns UK frameworks plus global ones, never US-tagged.
4. `{jurisdiction: XX}` returns `422` in under 1 s.
5. `{}` returns `422` (or a bounded list) in under 1 s.
6. `GET /api/frameworks` items include `jurisdiction_codes`.
7. Every recommendation has `scope` set to `jurisdiction` or `global`.

## Excellenta follow-up once deployed

- Show the `scope` label in the Compliance Framework Recommendations panel.
- Use the full `name` in place of the code mapping in `SFR_NAME_TO_LOCAL_CODE`
  where possible.
- The client-side guard in `_call_sfr_recommend_with_fallback` can stay as a
  safety net.
