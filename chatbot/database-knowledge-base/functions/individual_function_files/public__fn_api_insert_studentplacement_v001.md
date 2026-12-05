# `public.fn_api_insert_studentplacement_v001`

> **Function ID:** `FUN-037` | **Group:** Ingestion write functions | **Safety:** **WRITE**  
> **Admin-only:** YES | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_insert_studentplacement_v001(14 args)')`

## Signature

```sql
public.fn_api_insert_studentplacement_v001(14 args)
```

Returns: **not documented (legacy insert)**

## Purpose

plain insert of one parsed placement (message id, student, company, package, job uuid, notes).

## Parameters

- Documented arguments: `14 args`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- none documented

## Writes

- `studentplacements` (legacy camelCase table).

## Return shape and output

not documented (legacy insert)

## Logic and rules

plain insert of one parsed placement (message id, student, company, package, job uuid, notes). **No production caller remains**; the table is empty.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: none found.

```sql
SELECT * FROM public.fn_api_insert_studentplacement_v001(<arg>);
```

**Invocation status:** signature-derived — **NOT_EXECUTED**. Replace placeholders with authorized values.

## Safety assessment

- Writes data. Requires admin authorization, explicit intent and a transaction/backup policy.
- Admin-only surface; not part of the anonymous public chatbot scope.

## Relevant questions

- How does a mail get stored?
- What does this ingest?

## Caveats

- Admin-only surface; do not expose to public users.
- May read/store PII; do not return raw mail/body data.

## Source references

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_insert_studentplacement_v001(14 args)')`
