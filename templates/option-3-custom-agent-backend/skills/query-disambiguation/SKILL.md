---
name: query-disambiguation
description: Intelligent Query Disambiguation & Fallback Execution. Prevent SELECT queries and Looker Explore queries from returning zero results due to trivial mismatches or overly restrictive filters.
metadata:
  version: "1.1.0"
---

# Intelligent Query Disambiguation & Fallback Execution

## Objective
Prevent SELECT queries (BigQuery) and Explore queries (Looker) from returning zero results due to trivial mismatches (casing, abbreviations, compound words, missing spaces, minor typos) or overly restrictive filters. The agent must proactively validate entity values against the actual database values using robust, generic SQL/Looker techniques before or during query generation, and gracefully fall back to broader searches if a strict match yields empty results.

---

## 1. Core Principles of Robust NL2SQL & Semantic Filtering
- **Never Trust User String Inputs Visually**: Users will write `"northface"`, `"Ford Motor Co."`, `"walmart"`, or `"loreal"`. Database entries are often case-sensitive or stored under official, standardized names like `"The North Face"`, `"FORD MOTOR CO"`, `"Walmart"`, or `"L'Oreal"`.
- **Validate and Resolve Before You Filter**: If a query relies on matching a specific brand, product, category, or location, prioritize checking the distinct values in the database using flexible/fuzzy queries (or Knowledge Catalog `sample_values` from Data Profiling), then map the input to the exact database value.
- **No Silent Failures (Empty Sets)**: Returning an empty result set because of a minor spelling mismatch or formatting difference is considered an execution failure. Always attempt to loosen filters and query again.

---

## 2. Advanced Disambiguation & Entity Resolution Strategies (BigQuery SQL)

### A. Case-Insensitive Matching
Always assume string comparisons are case-sensitive by default in BigQuery GoogleSQL. Wrap columns and search criteria in lowercase conversion:
```sql
-- Safe Pattern
WHERE LOWER(brand) = 'nike'
```

### B. Compound Words & Missing Spaces
Users often merge multi-word names (e.g., `"northface"`, `"adidasoriginals"`, `"calvinklein"`). To resolve this generically:
1. Strip spaces and non-alphanumeric punctuation from both the column and the search term.
2. Use lowercase comparisons.
```sql
-- Safe Pattern for Compound Words
WHERE LOWER(REPLACE(brand, ' ', '')) LIKE '%northface%'
```

### C. Punctuation & Special Characters
Names with hyphens, apostrophes, or ampersands (e.g., `"l'oreal"`, `"h&m"`, `"wal-mart"`) can fail strict equality checks.
- **Action**: Replace or remove punctuation using `REPLACE` or `REGEXP_REPLACE`, or use a broad substring match wildcard:
```sql
-- Safe Pattern for Punctuation Stripping
WHERE LOWER(REPLACE(REPLACE(brand, "'", ""), "-", "")) LIKE '%loreal%'
-- Or using REGEXP_REPLACE in BigQuery:
WHERE REGEXP_REPLACE(LOWER(brand), r'[^a-z0-9]', '') LIKE '%loreal%'
```

### D. Probe-then-Filter Pattern (Two-Step Lookup)
For maximum reliability, execute a quick "probe query" (`run_sql_query`) to resolve the entity before running a complex analytical query:
1. **Probe Query**:
   ```sql
   SELECT DISTINCT brand
   FROM `bigquery-public-data.thelook_ecommerce.products`
   WHERE LOWER(REPLACE(brand, ' ', '')) LIKE '%northface%'
      OR LOWER(brand) LIKE '%north%'
      OR LOWER(brand) LIKE '%face%'
   LIMIT 5;
   ```
2. **Resolution**: Inspect the result (e.g., `["The North Face"]`).
3. **Final Query**: Use the exact resolved value `WHERE brand = 'The North Face'` in the final analytical query.

### E. Looker MCP / LookML Explore Filter Disambiguation (`DATASOURCE_MODE=looker`)
When querying via `looker_agent` (`run_lookml_query` / Looker MCP `query`):
1. **Probe Distinct Dimension Values First**: Run a lightweight query with `fields=["products.brand"]`, `filters={"products.brand": "%north%,%face%"}`, `limit=10` to see the exact canonical string in Looker (e.g., `"The North Face"`).
2. **Use Looker Wildcard Filter Syntax**: In Looker filter expressions, `%value%` performs substring matching and `,` acts as `OR` (e.g., `{"products.brand": "%north%face%,%North Face%"}`).
3. **Final Looker Query**: Re-run `run_lookml_query` with the exact resolved dimension value `{"products.brand": "The North Face"}`.

---

## 3. Disambiguation Strategy Matrix

| Issue Type | User Input Example | Database Reality | Agent Action | Generic SQL Solution |
|---|---|---|---|---|
| **Casing Mismatch** | `"nike"` | `'Nike'` or `'NIKE'` | Lowercase comparison | `LOWER(column) = 'nike'` |
| **Missing Spaces / Compound Brand** | `"northface"` | `'The North Face'` | Strip spaces from column and search term | `LOWER(REPLACE(column, ' ', '')) LIKE '%northface%'` |
| **Special Characters** | `"loreal"` | `'L'Oreal'` | Strip apostrophes and non-alphanumeric chars | `LOWER(REPLACE(column, "'", "")) LIKE '%loreal%'` |
| **Punctuation Variation** | `"wal-mart"` | `'Walmart'` | Strip hyphens | `LOWER(REPLACE(column, '-', '')) LIKE '%walmart%'` |
| **Fuzzy Spellings / Typos** | `"appel"` | `'Apple'` | Use `SOUNDEX` or `EDIT_DISTANCE` in BigQuery | `SOUNDEX(column) = SOUNDEX('appel')` or `EDIT_DISTANCE(LOWER(column), 'appel') <= 2` |
| **Over-Filtering** | `"Sales in Q5 2025"` | No data for Q5 | Catch empty/error, drop clause, report warning | Strip filter and run broad query |

---

## 4. Step-by-Step Execution Protocol

### Step 1: Detect Potential Mismatches
Scan the user query for entity names (brands, categories, departments, product names, cities, statuses) that will be used in `WHERE` clauses or Looker `filters`.

### Step 2: Formulate a Probe Query (If Needed)
If the exact value is not verified in Knowledge Catalog `sample_values` or previous turns, run a probe query to check what values exist:
- Use `LOWER(REPLACE(column, ' ', ''))` or `REGEXP_REPLACE(LOWER(column), r'[^a-z0-9]', '')` and wildcards to find candidates.

### Step 3: Run the Main Query with the Resolved Value
If a candidate is found, substitute the resolved database string in the analytical query.

### Step 4: The Zero-Result Fallback Loop
If a query returns 0 rows:
1. **Analyze WHERE Clauses / Filters**: Identify string filters, date conditions, or boolean clauses.
2. **Loosen Constraints**:
   - Convert strict matches (`=`) to wildcard searches (`LIKE`).
   - Remove spaces and punctuation from comparisons using `REPLACE` or `REGEXP_REPLACE`.
   - If multiple filters are present (e.g., brand, category, department), remove the most specific filter first.
3. **Re-execute**: Run the relaxed query.
4. **Transparency**: Report any adjustments clearly to the user (e.g., *"Original query for 'northface' returned no results. Resolved entity to 'The North Face' and queried successfully."*).
