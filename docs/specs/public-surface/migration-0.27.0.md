# Migrating to 0.27.0: rules enforced, and clean re-ingests

For a product building on the engine (TexWright, RuleWright). Not released yet; up to date with `main` on 2026-12-27. A
product that installs the engine editable from a checkout has this as soon as it is on `main`.

One new dependency comes with the engine: `pyshacl` (Apache 2.0).

## 1. What can change with no code change of yours

| Change | Who is affected | What to do |
|---|---|---|
| **Ingestion enforces the rules in your pack.** A record that breaks a SHACL rule is left out, marked `AMBIGUOUS` or only reported, by the rule's severity. | A product whose `EngineConfig.pack` file holds shapes that target a type it declares. As of 2026-12-27 neither product's does: TexWright keeps its shapes in a file of their own, and RuleWright's target classes that are not stored. When the engine reads such a pack, a warning in the log names them. | Nothing. To have the engine enforce them, put them in the pack file and target the stored types ([Ontology authoring](../../domain-adaptation/ontology-authoring.md), section 2). |
| **A re-ingest removes what the document no longer gives**: passages, records, links, values and embedded files, once the document was read completely. | A product that uses the engine's own writer. **With your own `writer` it is off**, as in TexWright. | To turn it on, pass `build_ingestion(..., remove_outdated=True)`, if your writer stores the records and links it is handed under their own types and keys. |
| **`DocumentReport` has more fields**: `rule_breaches`, `undeclared_properties`, `removed`, `removed_passages`, `kept`, `rejected`, `not_removed`. | Code that reads the report with a model that refuses unknown fields. | Accept the new fields. |
| **The workspace has one more type**, `GivenRecord`: what each document gave. | Code that lists or counts every type of the database. | Leave it out. |
| **`kg_update` clears a field set to `None`.** Before, it changed nothing, though the docs said it did. | Code that passes `None` and relied on nothing happening. | Leave the field out instead. |
| **The engine quotes every type, field and link name in the SQL it sends** (`` UPDATE `Clause` SET ... ``), so a pack may use a word the database reserves, such as `Batch`. | Tests of yours that compare the engine's SQL text. In RuleWright-reference 14 do, in `tests/capabilities/test_contract_kg_store.py` and `tests/store/`; we found none in TexWright or RuleWright. | Add the backticks to the expected text, or check what a read returns instead of the SQL. |
| **A name in the pack that is not letters, digits and underscores is refused by name**, before anything is created. | Nobody we know of: such a name already failed, with a bare SQL error. | Rename it. |

A product that drives `IngestionStages` itself, as RuleWright does, gets the rule check only by calling the new stages:
`correct` and then `check` between `extract` and `write`, and `remove_outdated` once everything is written. What people
corrected and rejected holds without them, because `write` applies it; `correct` is what reports it and lets the rules
see it.

## 2. What is new

- **Rules**: `check_records(ws, nodes, edges)` checks records a tool or script writes, by the same rules.
- **Corrections**: `correct_record`, `corrections`, `undo_correction`. A value a person corrected is not overwritten, and
  its record not removed, by any later ingest.
- **Rejections**: `reject_record`, `rejections`, `undo_rejection`. A record or link a person rejected does not come back.
- **`remove_document`** (and `aremove_document`) takes a whole document out: its passages, and what only it gave.

If your product lets people edit or delete records today with `kg_update` or `kg_delete`, change those places to
`correct_record` and `reject_record`: the engine cannot tell a person's change from an old value, so the next ingest of
the document undoes a plain one. See [KG construction](../../domain-adaptation/kg-construction.md), "Re-ingesting".
