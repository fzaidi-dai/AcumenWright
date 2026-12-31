# Reply to TexWright: hold a named tool's result whatever its size, and let a reference name any key

Request: `docs/engine-requests/2026-12-31-hold-a-named-tools-result-whatever-its-size.md` (2026-12-31, on 0.28.0).
Both parts are on the engine's `main` (PS-127, ADR-0175), with one more fix found on the way (PS-128).

## 1. A tool whose result is always held

`AgentDefinition.always_held: frozenset[str]`, beside `shown_in_full`. Name the tool as the model calls it:

```python
definition = dataclasses.replace(definition, always_held=frozenset({"list_orders"}))
```

- Its result is held whatever its size. The model is shown `{"$ref": ..., "holds": ...}`.
- `hold_over` still decides every other tool's result and every report field, so you can leave it at 4,000.
- A failure is still shown to the model.
- `holds` is the result's own `result`, `detail`, `answer` or `note`, or else its shape. For a listing, put what the
  model needs to plan there: how many rows matched, the columns, a few sample rows.
- Refused when the definition is made: a tool in both `always_held` and `shown_in_full`, and `always_held` with
  `hold_over=None`.

## 2. A reference names any key

A step in brackets and quotes names a key by its exact text. Either quote works.

```
@h0123456789.rows[]["Parent.number"]
@h0123456789.items["2459"].x
```

A held list is now indexed directly as well: `@h0123456789[2]`, `@h0123456789[].lot_id`. References written the old
way mean what they meant. The words each model is shown about references (the explanation, `read_result`'s
description, the message for a reference that names nothing) include the quoted form, so you do not need to teach it.

## 3. A repeat of a held result is served its reference (PS-128)

A repeat served from the record quoted the earlier result: its first 400 characters to the context that had asked
before, and all of it to a re-dispatched worker. So a held listing's rows could still reach a model. Now, when the
earlier result is held, the reminder quotes its reference instead. A repeat of a result that was not held is unchanged.

The served reply's `artifact` gains a `told` key beside `served_from_record` and `serves`. If you compare that artifact
for equality anywhere, compare the keys you use.

## What you can remove

- The brief for a held listing can offer every column by reference, written `["Parent.field"]` where the name is not a
  plain word.
- Listings under 4,000 characters no longer need to be shown whole: name the listing tools in `always_held`.
