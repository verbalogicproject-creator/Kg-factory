# SAG Event Protocol Specification

**Version:** sag-event-protocol/1.0
**Status:** Draft
**Date:** 2026-06-10

---

## Table of Contents

1. [Overview & Scope](#1-overview--scope)
2. [Event Schema](#2-event-schema)
3. [Event-Kind Catalog & Namespacing](#3-event-kind-catalog--namespacing)
4. [NOF Declarations](#4-nof-declarations)
5. [Operation Calls — Inputs Are Operations](#5-operation-calls--inputs-are-operations)
6. [Intent Slots](#6-intent-slots)
7. [Deictic Query API](#7-deictic-query-api)
8. [Runtime Contract](#8-runtime-contract)
9. [Validation Rules](#9-validation-rules)
10. [Worked Example](#10-worked-example)
11. [Out of Scope for v1](#11-out-of-scope-for-v1)

---

## 1. Overview & Scope

### 1.1 What SAG Is

SAG is the cross-studio protocol substrate inside the `modules/` studio-of-studios architecture. It serves **four roles simultaneously, on one substrate**:

1. **Fact-arbitration gate.** Every mutation that crosses a studio boundary passes through SAG. There are no silent mutations.
2. **Runtime observation substrate.** Every signal crossing a studio boundary lands as an immutable event. There is no parallel telemetry channel to drift from runtime truth.
3. **Audit trail.** The same event log serves post-hoc examination. *"Did X happen, when, and what did it carry?"* is answered by query, not reconstruction.
4. **Deictic addressing system.** The event log is the substrate against which deictic references in human↔AI conversation resolve. *"The thing I just touched"* is a SAG query, not a guess.

One substrate, four roles. This is the same surface-collapse move NOF performs (logic + topology + execution → one file). SAG collapses gate + telemetry + audit + deictic-addressing → one event log.

### 1.2 What This Document Specifies

This specification defines:

- The canonical schema of a SAG event record (§2).
- The event-kind catalog format and namespacing convention (§3).
- The NOF declaration syntax studios use to declare their event-kinds, payload schemas, and emit-points (§4).
- The operation-call mechanism — how AI calls map to typed signal sends into declared inputs (§5).
- The `intent_user` and `intent_ai` slot semantics — the contextual-embeddings methodology applied as a protocol field (§6).
- The deictic query API for referent resolution (§7).
- The runtime contract: synchronous emission, hard-block on SAG-down, route-through routing, registration handshake (§8).
- The validation rules for typed payloads at emit time (§9).
- A worked end-to-end example in a hypothetical `persona-studio` node (§10).
- Items deliberately out of scope for v1 (§11).

### 1.3 What This Document Does NOT Authorize

This specification does **not** authorize:

- **Custom log instrumentation at studio boundaries.** If observability is needed, the event log already exists. Adding parallel logs reintroduces drift between log and truth — the exact pattern this architecture is built to defeat.
- **Asynchronous side-channels for events.** Signals cross synchronously through SAG, or they do not cross.
- **Direct studio-to-studio signal paths that bypass SAG.** Routing is route-through; observation cannot be opt-in.
- **Untyped payloads.** Every payload validates against its declared schema at emit time. Schema-free events are not permitted.
- **Free-text intent fields.** Intent declarations are typed. Studios may constrain admissible intent-kinds per operation; freeform notes belong in a separate documentation layer, not in the protocol.
- **Inference of intent.** SAG records *declared* intent. It does not guess at undeclared intent. If a call lands without an intent declaration, the slot is recorded as null, not filled in by post-hoc inference.
- **Mutation of recorded events.** Once a SAG event is written, it is immutable. No edit, no delete, no in-place update, no soft-delete via tombstone. Corrections take the form of new compensating events that point at the original via `trace_id`; the original event remains in place. History is never overwritten.

### 1.4 Why This Protocol Exists

The fact-arbitration methodology that underlies kg-factory holds that interpretations drift; only recorded facts are arbitrable. SAG is that methodology applied at the cross-studio layer.

Without SAG, the studio-of-studios architecture would have to reinvent its own observability, gating, and audit surface inside each studio — and those parallel implementations would drift from each other the same way the diagram, the code, and the prose drifted in pre-NOF workflows.

SAG exists so there is exactly one substrate against which the question *"what just happened, and what did it mean?"* has a single, examinable answer. Every design choice in this protocol (synchronous emission, hard-block on failure, route-through routing, typed payloads, declared intent slots) converges on preserving that single-substrate guarantee.

### 1.5 Conformance Language

In this document, the words **MUST**, **MUST NOT**, **SHOULD**, **SHOULD NOT**, and **MAY** carry the conventional RFC 2119 meanings. A studio is *conformant* to `sag-event-protocol/1.0` only if it satisfies every MUST and MUST NOT clause in the sections that follow.

---

## 2. Event Schema

### 2.1 Canonical Record Shape

A SAG event is a single immutable record with the following fields. Field order in the table is canonical; the on-disk representation MAY vary by storage backend, but the logical contract is fixed.

| Field | Type | Required | Set By | Mutable |
|---|---|---|---|---|
| `id` | string (UUIDv7) | yes | SAG | no |
| `timestamp` | ISO 8601 UTC, microsecond precision | yes | SAG | no |
| `session_id` | string | yes | caller | no |
| `trace_id` | string | yes | caller (or SAG for trace-roots) | no |
| `kind` | string (`<studio>.<event_name>`) | yes | caller | no |
| `schema_version` | string (e.g., `1.0`) | yes | caller | no |
| `studio` | string | yes (derived from `kind`) | SAG | no |
| `source_node` | string (node ID) or `null` | conditional | caller | no |
| `target_node` | string (node ID) or `null` | conditional | caller | no |
| `payload` | object (matches schema for `kind`+`schema_version`) | yes | caller | no |
| `intent_user` | typed object or `null` | optional | caller | no |
| `intent_ai` | typed object or `null` | optional | caller | no |
| `caller_id` | string | yes | caller (verified by SAG) | no |

A conformant SAG implementation MUST persist all thirteen fields for every event. A conformant emitter MUST supply every field marked "set by caller" with values that satisfy the validation rules in §9.

### 2.2 Field Semantics

#### `id` — Event Identifier
Globally unique identifier for this event. SAG MUST generate `id` using UUIDv7 (or an equivalent time-ordered UUID scheme) at the moment the event is persisted. The identifier is the primary key for deictic queries (§7) and the referent for any future trace lookup.

#### `timestamp` — Recording Time
The wall-clock moment at which SAG persisted the event. SAG MUST set this field; emitters MUST NOT supply a `timestamp` value. *Recording time is not the same as caller-intended time.* If a caller needs to record an intended-action time distinct from recording time, that intended time belongs in `payload`, not in `timestamp`.

#### `session_id` — Session Scope
The conversational or work session this event belongs to. Deictic queries (§7) are scoped by `session_id` by default — "the thing I just touched" means "in this session." Studios MUST NOT share `session_id` across logically separate conversations.

#### `trace_id` — Correlation Across Related Events
Groups events that participate in a single logical operation. For the root event of a trace (no parent), `trace_id` MAY equal `id`. For subsequent events (validations, applications, responses), `trace_id` MUST match the trace they belong to. This is how an AI operation that emits → validates → applies → responds is reconstructible as a single chain. *Operation status is derived by querying the kind chain within a `trace_id`, not stored as a mutable field on the root event.*

#### `kind` — Event-Kind Discriminator
The namespaced event-kind, formatted as `<studio>.<event_name>` (see §3). MUST be registered in the catalog before SAG accepts an event with that kind. Unregistered kinds are rejected at validation (§9).

#### `schema_version` — Payload Schema Version
Identifies which version of the payload schema this event conforms to. Schema versions are append-only — new versions can be added, but existing versions MUST NOT be modified. See §2.5.

#### `studio` — Namespace Component
The studio portion of `kind` (`persona`, `agentic`, `rag-graph-pipeline`, etc.). SAG MUST derive this from `kind` at write time; emitters MUST NOT supply it. Storing the derived value separately is an optimization for per-studio query filtering.

#### `source_node` and `target_node` — Endpoints
For signal-crossing events (the common case), `source_node` is the node emitting the signal and `target_node` is the node receiving it. Both MUST be valid node IDs registered within their respective studios. For system-initiated events (e.g., studio registration), `source_node` MAY be `null`. For broadcast or topology-level events with no specific target, `target_node` MAY be `null`. At least one of the two MUST be non-null.

#### `payload` — Typed Body
The structured body of the event. Its shape is determined by the combination of `kind` and `schema_version`. SAG validates `payload` against the declared schema at emit time (§9). Payloads MUST NOT contain free-form fields; everything in `payload` is schema-bound.

#### `intent_user` — Declared User Intent
The user's declared intent at call time, if any. Shape is determined by the intent-kind the studio admits for this operation (see §6). If the call lands without a user-intent declaration, SAG MUST record `null`. SAG MUST NOT infer a value.

#### `intent_ai` — Declared AI Interpretation
The AI agent's declared interpretation of what it is doing at call time, if any. Same rules as `intent_user`. SAG MUST NOT infer a value.

#### `caller_id` — Initiating Actor
Identifies the actor that initiated the operation: a user session ID, an AI agent ID, or a system-process ID. SAG MUST verify that `caller_id` matches the authenticated caller at emit time; mismatches are rejected (§9).

### 2.3 Immutability Guarantee

Every field of a persisted SAG event is immutable. Implementations MUST NOT provide any operation that edits, deletes, or in-place updates a recorded event. Specifically:

- No `UPDATE` operations against the event table.
- No `DELETE` operations against the event table.
- No "soft delete" via tombstone column or status flag — the absence of such a field is intentional and enforces this by construction.
- No retroactive rewriting of stored payloads when a new `schema_version` is added.

**Corrections take the form of new compensating events.** A studio that needs to revise a prior claim emits a new event of an appropriate kind (e.g., `<studio>.correction` or a domain-specific reversal kind) with `trace_id` pointing at the original event's trace and an explicit intent declaration explaining the correction. The original event remains in place. History is never overwritten.

### 2.4 Identifier and Timestamp Generation

#### Identifiers
- SAG MUST use UUIDv7 (or an equivalent time-ordered UUID variant) for event `id`.
- The chosen scheme MUST be monotonic with respect to write order within a single SAG instance, so that `ORDER BY id` is equivalent to `ORDER BY timestamp` for events from the same writer.
- IDs MUST be unique across all events ever recorded; collisions are unacceptable.

#### Timestamps
- SAG MUST use UTC with at least microsecond precision.
- Timestamps MUST be set at the moment of successful persistence, not at the moment of emission attempt. A signal that is rejected at validation does not produce a persisted event with the original emission's timestamp.

### 2.5 Schema Versioning

The combination `(kind, schema_version)` uniquely identifies a payload schema. Versioning rules:

- A given `(kind, schema_version)` pair, once registered, MUST NOT be modified. Its payload schema is frozen.
- New schemas for an existing `kind` are introduced as new `schema_version` values (e.g., `1.0` → `1.1` → `2.0`). The catalog (§3) maintains all versions concurrently.
- Existing stored events MUST NOT be rewritten when a new version is introduced. Old events remain valid under their original schema.
- Studios MAY deprecate emission of older schema versions, but stored historical events under those versions remain immutable and queryable.

This versioning model preserves the immutability guarantee at the schema layer: schemas evolve forward, and history never has to be re-interpreted under a new schema.

---

## 3. Event-Kind Catalog & Namespacing

### 3.1 Naming Convention

Every event-kind has a two-part name: `<studio>.<event_name>`.

- **`<studio>`** is the namespace component, identifying which studio owns the kind.
- **`<event_name>`** is the specific kind within that namespace.
- The two parts are joined by a single dot (`.`). There MUST be exactly one dot. Nested namespaces (e.g., `a.b.c`) are not permitted in v1.

#### Character rules

Both `<studio>` and `<event_name>` MUST match the regular expression `[a-z][a-z0-9_]*`:

- Lowercase Latin letters, digits, and underscores only.
- MUST begin with a letter.
- No hyphens. No uppercase. No Unicode beyond ASCII.

This rule is restrictive on purpose: `kind` strings are simultaneously query primitives, log keys, routing identifiers, and filename fragments. Restricting the character set eliminates a class of escaping bugs across every surface that consumes them.

#### Examples

| Valid | Invalid | Reason invalid |
|---|---|---|
| `persona.kb_attached` | `Persona.KbAttached` | uppercase not permitted |
| `agentic.signal_received` | `agentic-studio.signal_received` | hyphen not permitted |
| `rag_graph.embedding_built` | `rag-graph.embedding_built` | hyphen not permitted |
| `sag.signal_rejected` | `sag.signal.rejected` | only one dot permitted |
| `text_editor.buffer_saved` | `1text_editor.buffer_saved` | MUST begin with a letter |

### 3.2 Namespace Ownership

Each studio in `modules/` owns exactly one namespace, and that namespace is owned by exactly one studio. Ownership is established at studio registration (§8) and MUST NOT change without retiring the namespace.

- A studio MUST NOT emit events under another studio's namespace.
- SAG MUST reject any emission whose `kind` namespace does not match the registered namespace of the emitting studio.

#### Reserved namespaces

The following namespaces are reserved for protocol-level use and MUST NOT be claimed by user-defined studios:

- **`sag.*`** — used by SAG itself for protocol-level events: validation rejections, registration acknowledgments, parity-drift events, system errors.
- **`meta.*`** — reserved for cross-cutting events that do not belong to any single studio: session lifecycle, system bootstrap, future protocol-level use.

A studio attempting to register a name under a reserved namespace MUST be rejected at registration time (§8).

### 3.3 The Catalog

The event-kind catalog is the authoritative registry of every `(kind, schema_version)` pair that SAG is willing to accept. It is itself a SAG-managed structure, not an external configuration file.

#### Catalog entry shape

Each catalog entry contains:

| Field | Description |
|---|---|
| `kind` | The namespaced event-kind name. |
| `schema_version` | The schema version this entry describes. |
| `payload_schema` | The typed schema for the payload under this `(kind, schema_version)`. |
| `intent_user_schema` | The typed schema for admissible user-intent declarations on this kind, or `null` if intent declaration is not constrained. |
| `intent_ai_schema` | The typed schema for admissible AI-interpretation declarations on this kind, or `null` if not constrained. |
| `owner_studio` | The studio that registered the entry. |
| `registered_at` | The timestamp at which the entry was registered. |
| `deprecated_at` | Optional timestamp indicating the version is no longer recommended for new emissions. Informational only — SAG continues to accept emissions of deprecated versions; existing events under deprecated versions remain queryable. |

#### Catalog immutability

Once a catalog entry is registered, all fields except `deprecated_at` are immutable. New schema versions for the same `kind` are added as new entries with a new `schema_version` value. Removal of a registered entry is not permitted in v1; the catalog inherits the no-mutation guarantee from §1.3.

Intent schemas (`intent_user_schema`, `intent_ai_schema`) version together with the `kind` itself — there is no independent intent-schema versioning. If an intent schema needs to change, the studio registers a new `schema_version` for the kind. This avoids a second versioning axis whose drift the methodology would have to defend against.

### 3.4 Registration

The mechanics of registration — when and how a studio's declared kinds enter the catalog — are specified in §8 (Runtime Contract). At the protocol level, §3 establishes only the following:

- A `kind` is **valid** if and only if it is present in the catalog.
- An event MAY be emitted only with a valid `kind`. Emissions with unknown kinds are rejected (§9).
- New kinds MUST enter the catalog through the registration handshake described in §8. Ad-hoc on-emission registration is NOT permitted.

This is a deliberate constraint. Allowing lazy registration would mean the first emission of a kind serves as its declaration, which makes the payload schema implicit and easy to drift from. Eager registration at studio load makes the declaration explicit and examinable before any event is ever recorded.

### 3.5 Kind as Discriminator

The `kind` field is the single discriminator that downstream consumers use to determine what an event means. Specifically:

- **Routing (§8).** The target studio is implied by `target_node`, but the operation-type is identified by `kind`. SAG uses the namespace component to verify ownership and the full kind to dispatch to the correct handler.
- **Validation (§9).** The `(kind, schema_version)` pair identifies which schemas to validate `payload`, `intent_user`, and `intent_ai` against.
- **Observation (§7).** The runtime preview surface in the Hub groups, filters, and color-codes by `kind`.
- **Querying (§7).** Deictic queries that filter by kind use the namespaced string directly as a query primitive.

This is what justifies the restrictive character rules in §3.1: `kind` is touched everywhere, so it MUST be safe everywhere without escaping or normalization.

---

## 4. NOF Declarations

This section specifies the `.nof.md` syntax studios use to declare their event-kinds, payload schemas, intent schemas, and emit-points. These declarations are the input to the registration handshake (§8) — SAG reads them at studio load and populates the catalog (§3) accordingly.

### 4.1 Two Declaration Surfaces

A conformant studio places its SAG-related declarations in two locations within its `.nof.md` file:

1. **`## SAG Catalog`** — a single top-level section per studio. Declares every event-kind the studio emits, with payload schema, intent schemas, and metadata. This is the input that populates the catalog described in §3.3.
2. **`emits:`** — a key inside each node's declaration. Specifies which event-kinds fire on which of that node's signal-crossings. This is the input that lets SAG know, at runtime, which event-kind to record when a given signal crosses.

The catalog is **per studio**; the emit-points are **per node**. Schema is declared once; emission is declared where it happens. This keeps schema definitions DRY while locating emission decisions at the boundary where they occur.

### 4.2 The `## SAG Catalog` Section

The `## SAG Catalog` section MUST appear exactly once in a studio's `.nof.md` file. It contains a single fenced YAML code block whose top-level key is `kinds`:

````markdown
## SAG Catalog

```yaml
kinds:
  - name: persona.kb_attached
    schema_version: "1.0"
    description: Emitted when a KB reference is bound to a persona node.
    payload_schema:
      kb_id:
        type: string
        required: true
      binding_mode:
        type: enum
        values: [strict, loose]
        required: true
    intent_user_schema:
      purpose:
        type: enum
        values: [test, explore, commit]
        required: true
    intent_ai_schema:
      interpretation:
        type: string
        required: true
  - name: persona.temperature_set
    schema_version: "1.0"
    description: Emitted when the persona's temperature is adjusted.
    payload_schema:
      value:
        type: float
        min: 0.0
        max: 1.0
        required: true
    intent_user_schema: null
    intent_ai_schema: null
```
````

#### Field rules for catalog entries

| Field | Required | Notes |
|---|---|---|
| `name` | yes | Full namespaced kind (`<studio>.<event_name>`). Studio namespace MUST match the file's owning studio. |
| `schema_version` | yes | String. Semantic-versioning recommended (`major.minor`), but any unique string per `name` is acceptable. |
| `description` | yes | Human-readable. Surfaced in catalog browsing and runtime preview. |
| `payload_schema` | yes | Typed schema (see §4.4). MAY be an empty object `{}` for kinds with no payload. |
| `intent_user_schema` | yes | Typed schema, or `null` if intent declaration is not constrained for this kind. |
| `intent_ai_schema` | yes | Same as `intent_user_schema`. |

### 4.3 Per-Node `emits:` Annotations

Inside each node's declaration block (per the NOF format spec), a new `emits:` key lists the event-kinds that fire on that node's signal-crossings. The value is a list of emit-point objects:

```yaml
nodes:
  - id: persona_node_42
    type: persona
    inputs:
      attach_kb: { type: KB_REFERENCE }
      set_temperature: { type: FLOAT_0_TO_1 }
    outputs:
      kb_bound: { type: BINDING_RESULT }
    emits:
      - on: input_received
        input: attach_kb
        kind: persona.kb_attached
        schema_version: "1.0"
      - on: input_received
        input: set_temperature
        kind: persona.temperature_set
        schema_version: "1.0"
      - on: output_fired
        output: kb_bound
        kind: persona.binding_completed
        schema_version: "1.0"
```

#### Emit-point fields

| Field | Required | Notes |
|---|---|---|
| `on` | yes | When the emission fires. MUST be one of: `input_received`, `output_fired`, `error_raised`. |
| `input` | conditional | Required if `on: input_received`. Names the input slot. |
| `output` | conditional | Required if `on: output_fired`. Names the output slot. |
| `kind` | yes | A namespaced kind that MUST be declared in the studio's `## SAG Catalog`. |
| `schema_version` | yes | MUST match a `schema_version` registered for that kind in the catalog. |

#### Multiple kinds per crossing

A single signal-crossing MAY produce multiple events if multiple emit-points target it. Order of emission within a single crossing is the order of declaration in the `emits:` list. Each emission is a separate SAG event with its own `id`, but all share `trace_id` (§2.2).

### 4.4 Payload and Intent Schema Sub-Language

Payload schemas, `intent_user_schema`, and `intent_ai_schema` use a single typed-fields sub-language. Each field is a key whose value is an object describing the field's type and constraints.

#### Allowed field types

| Type | Notes |
|---|---|
| `string` | Plain string. MAY specify `max_length`, `pattern` (regex). |
| `integer` | Whole number. MAY specify `min`, `max`. |
| `float` | Floating-point. MAY specify `min`, `max`. |
| `boolean` | True or false. |
| `timestamp` | ISO 8601 UTC. |
| `node_id` | Reference to a node ID. SAG MAY validate existence at emit time. |
| `kind_ref` | Reference to an event-kind name. MUST be a kind registered in some catalog. |
| `enum` | Discrete value from a `values` list. |
| `object` | Nested object with its own `fields:` map. |
| `array` | Ordered list. MUST specify `items:` (an inner type). |

#### Common constraints

| Constraint | Applies to | Notes |
|---|---|---|
| `required` | all | Boolean. If `true`, the field MUST be present in the payload. Default: `false`. |
| `default` | all except `required: true` | Value to assume if field is absent. |
| `min` / `max` | integer, float | Numeric bounds (inclusive). |
| `max_length` | string, array | Upper bound on length. |
| `pattern` | string | Regex pattern the value MUST match. |
| `values` | enum | The discrete set of allowed values. |
| `fields` | object | Nested field map (recursive use of the sub-language). |
| `items` | array | Type of each element. |

#### Example: nested schema

```yaml
payload_schema:
  binding:
    type: object
    required: true
    fields:
      kb_id:
        type: string
        required: true
      tags:
        type: array
        items:
          type: string
        max_length: 16
```

The sub-language is intentionally narrow. It is enough to express every payload shape the protocol needs without inviting the kind of unbounded schema-language drift that JSON Schema or OpenAPI eventually produces.

### 4.5 Parser Behavior

A conformant NOF parser, when handling a `.nof.md` that contains SAG declarations, MUST:

1. **Locate the `## SAG Catalog` section** by header match. Studios that emit no events MAY omit the section.
2. **Parse the `kinds:` list** and validate every entry against the rules in §4.2.
3. **Validate every payload/intent schema** against the sub-language rules in §4.4. Malformed schemas reject the file at parse time.
4. **Locate `emits:` keys** within each node block.
5. **Cross-check** that every `(kind, schema_version)` referenced in `emits:` is declared in `## SAG Catalog`. Unresolved references reject the file at parse time.
6. **Surface the parsed catalog** to SAG at studio-load time for registration (§8).

The parser MUST treat any declaration error as a hard failure. Partial registration is not permitted — either the studio loads with its full catalog intact, or it does not load at all.

---

## 5. Operation Calls — Inputs Are Operations

### 5.1 The Principle

The AI-callable operation vocabulary for any node is exactly the set of inputs that node declares in its NOF block. There is no separate "operations" declaration; inputs ARE operations.

A conformant studio MUST NOT expose an AI-callable operation that is not declared as an input on the target node. A conformant SAG implementation MUST reject any call that targets an undeclared input.

This collapse — operations into inputs — keeps the operation surface on a single declaration. It eliminates the drift surface that would exist between an "operations" list and the underlying I/O contract those operations would have to call through.

### 5.2 Call Shape

An operation call is a structured request submitted to SAG. It MUST contain the following fields:

| Field | Type | Required | Notes |
|---|---|---|---|
| `target` | node reference (explicit ID or deictic expression) | yes | The node receiving the operation. Resolution rules in §5.3. |
| `input` | string | yes | The name of an input declared on the resolved target. |
| `payload` | object | yes (may be `{}`) | Conforms to the input's declared type and the matching catalog entry's `payload_schema`. |
| `intent_user` | typed object or `null` | optional | Conforms to the kind's `intent_user_schema` if present (§6). |
| `intent_ai` | typed object or `null` | optional | Conforms to the kind's `intent_ai_schema` if present (§6). |
| `session_id` | string | yes | The session scope (§2.2). |
| `caller_id` | string | yes | The initiating actor (§2.2). |
| `trace_id` | string | optional | If continuing an existing trace, supply it. If absent, SAG generates a new trace where `trace_id = id` of the resulting root event. |

Operation calls are the *only* mechanism by which an external caller can cause a node to execute. Direct invocation paths that bypass SAG are explicitly prohibited (§1.3, §8).

### 5.3 Target Resolution

The `target` field MAY be one of two forms:

1. **Explicit node ID** — a string matching a node ID registered within some studio. SAG resolves directly.
2. **Deictic expression** — a structured object describing a referent to be resolved against the event log. The full deictic syntax is specified in §7. From §5's perspective, a deictic expression is opaque input that SAG resolves before validation.

Resolution happens before any other validation step. If the target cannot be resolved (no such node ID; deictic expression matches no event), SAG MUST reject the call and record a `sag.target_not_found` event (§5.5).

Resolution is a fact-of-record: the resolved node ID is captured on the resulting event as `target_node`. Subsequent inspection of the event answers "what did this call actually touch?" — not what the caller asked to touch, but what SAG resolved.

### 5.4 Validation, Dispatch, and Event Emission

When SAG accepts an operation call, it performs the following steps in order. Each step MUST complete successfully before the next begins. Any failure aborts the call and records a rejection event (§5.5).

1. **Resolve `target`** to a concrete node ID (§5.3).
2. **Verify `input`** is declared on the resolved node. Reject if not.
3. **Identify the `(kind, schema_version)`** the resolved node's `emits:` block associates with `on: input_received` for this input. If no emit-point is declared for this input, no event-kind applies and SAG rejects the call (a node MUST declare an emit-point for every AI-callable input).
4. **Validate `payload`** against the catalog's `payload_schema` for that `(kind, schema_version)` (§9).
5. **Validate `intent_user`** against the catalog's `intent_user_schema`, if non-null. Reject on mismatch.
6. **Validate `intent_ai`** against the catalog's `intent_ai_schema`, if non-null. Reject on mismatch.
7. **Verify `caller_id`** matches the authenticated caller. Reject on mismatch.
8. **Generate `trace_id`** if not supplied: equal to the `id` of the event produced in step 9.
9. **Record the event** with kind matching the input's `on: input_received` declaration, populated `payload`, `intent_user`, `intent_ai`, `session_id`, `caller_id`, `trace_id`, the resolved `target_node`, and the caller's `source_node` if applicable.
10. **Dispatch** the resolved input + payload to the target node for execution.

Steps 1–9 are synchronous and complete before step 10 begins. The dispatched node MAY emit additional events during its execution, all sharing the same `trace_id`.

### 5.5 Mismatch Handling

Every rejection produced by §5.4 is itself a SAG event under the `sag.*` reserved namespace. The methodology applies to rejections too: a failed call is a fact, recorded immutably, queryable later.

| Cause | Event kind | Notes |
|---|---|---|
| Target unresolvable | `sag.target_not_found` | Records the original `target` expression in payload. |
| Input not declared | `sag.input_not_declared` | Records the input name and lists the inputs that ARE declared, so the caller (or the AI's next turn) receives a typed error grounded in facts. |
| No emit-point for input | `sag.emit_point_missing` | Studio-author error; the input exists but has no `emits:` entry. |
| Payload schema mismatch | `sag.payload_validation_failed` | Records the offending field paths and expected types. |
| Intent schema mismatch | `sag.intent_validation_failed` | Records which intent slot failed (`user` or `ai`) and the violation. |
| Caller unauthorized | `sag.caller_unauthorized` | Records the asserted `caller_id` and the authentication scope it failed against. |

Rejection events MUST include `trace_id` set to the rejected call's would-be trace, so the rejection is queryable alongside related call attempts. A retry following a rejection MAY supply the same `trace_id` to preserve the lineage.

### 5.6 Composite Operations

Operations that compose multiple underlying actions (e.g., "reset all parameters to defaults") are expressed at the **node declaration layer**, not at the protocol layer. To support a composite, the studio author declares a single input on the node (e.g., `reset_to_defaults`) whose handler internally performs the composite sequence and emits each underlying event in turn.

From the AI's perspective, the call is one operation. From the SAG event log's perspective, the call produces multiple events sharing one `trace_id` — the call event itself plus each downstream event the node emits during execution. The deictic resolution layer (§7) sees the composite as a single touch on the composite input.

This preserves Q6=true. There is no separate "operations" abstraction layer; composition is expressed using the same declaration machinery as primitive operations.

### 5.7 Privilege and Authorization (Deferred)

Caller-authorization rules — which `caller_id` values are permitted to call which inputs on which nodes — are deliberately deferred to a future protocol version. The current specification establishes only that:

- Every call carries a `caller_id`.
- SAG MUST verify `caller_id` matches the authenticated caller at emit time and reject on mismatch.
- The protocol surface accommodates future authorization checks without schema change; only the `caller_id`-against-policy lookup logic needs to be added.

Until v1.1, all authenticated callers MAY call all declared inputs on all registered nodes. Studios SHOULD NOT rely on the absence of authorization as a security boundary; this is a protocol-internal note, not a public guarantee.

---

## 6. Intent Slots

### 6.1 The Two Slots

Every SAG event carries two intent slots: `intent_user` and `intent_ai`. They are symmetric — neither is privileged over the other, and both follow the same rules.

These slots are the protocol-level surface for the *contextual-embeddings methodology*: the principle that meaning and intent must be **declared as facts at the time of action**, not inferred or re-interpreted after the fact. The two slots answer two distinct questions about a single event:

- `intent_user` answers: *"What did the user (the human or the calling agent on behalf of the user) declare as their intent when initiating this operation?"*
- `intent_ai` answers: *"What did the AI declare as its interpretation of what it was doing when executing this operation?"*

Recording both makes human↔AI collaboration auditable at the intent level. *"Why did the AI do X?"* is answered by the recorded `intent_ai`, not by reconstructing the conversation log. *"What was the user trying to accomplish?"* is answered by the recorded `intent_user`, not by a post-hoc claim.

Once recorded, intent slots are immutable (§2.3). Neither party can retroactively rewrite what they declared.

### 6.2 Typing: Schemas Per Kind

Intent slots are **typed**, not free-text. The shape of each slot is determined by the catalog entry for the event's `(kind, schema_version)`:

- `intent_user_schema` — the typed schema for admissible user-intent declarations on this kind.
- `intent_ai_schema` — the typed schema for admissible AI-interpretation declarations on this kind.

Both schemas use the typed-fields sub-language defined in §4.4. Either MAY be `null` in the catalog entry.

#### Example

```yaml
# Inside a studio's ## SAG Catalog section:
- name: persona.kb_attached
  schema_version: "1.0"
  payload_schema:
    kb_id: { type: string, required: true }
    binding_mode: { type: enum, values: [strict, loose], required: true }
  intent_user_schema:
    purpose:
      type: enum
      values: [test, explore, commit]
      required: true
    notes:
      type: string
      required: false
      max_length: 200
  intent_ai_schema:
    interpretation:
      type: string
      required: true
    confidence:
      type: enum
      values: [low, medium, high]
      required: true
```

A call against this kind might supply:

```yaml
intent_user:
  purpose: test
  notes: "checking how this persona answers with wiki KB"
intent_ai:
  interpretation: "interpreting attach as strict binding, not loose association"
  confidence: high
```

The validation rules in §9 enforce conformance to both schemas at emit time.

### 6.3 The No-Inference Rule

SAG MUST NOT infer the value of an intent slot. If a call arrives without an `intent_user` value, SAG records `null`. If a call arrives without an `intent_ai` value, SAG records `null`. SAG does not consult prior events, prompt history, or model outputs to fill in a missing intent.

A `null` intent slot is itself a fact: *"no intent was declared by this party at this moment."* This is materially different from *"the intent is unknown."* It is a recorded fact about the absence of declaration.

This rule has three consequences:

1. **The methodology extends to negative facts.** Absence of declaration is recorded, queryable, and immutable — same as presence. Future tools cannot quietly fill in defaults that change the meaning of historical events.
2. **No retroactive intent claims.** A party cannot later say *"oh, when I called X, I actually meant Y"* and have that claim absorb into the event record. If the intent was not declared at call time, it is null in the log, and any later claim is a separate event under its own intent declaration.
3. **Inference layers stay out-of-band.** Tools that wish to *guess* at intent (e.g., for analytics, recommendation, or summarization) MUST treat their guesses as derived data outside the SAG event log. They MAY emit their own events recording their guesses, with `intent_ai` declaring *"this is a derived inference, not the original intent."* The original event's intent slots remain null.

### 6.4 Optionality, Required Fields, and Null

#### Catalog-level optionality

- If `intent_user_schema` is `null` in the catalog entry for a `(kind, schema_version)`, no user-intent declaration is supported for that kind. Calls MUST send `intent_user: null`; non-null user-intent is rejected at validation (§9).
- The same rule applies symmetrically to `intent_ai_schema`.

This is deliberate. The §1.3 prohibition against free-text intent fields applies here: a `null` schema does NOT mean "send any intent shape you like." It means "this kind has no intent surface." Studios that want to admit a flexible intent surface MUST declare a schema with a defined shape (e.g., a single `notes: { type: string, max_length: 500 }` field) and live with the consequences of declaring that surface.

#### Field-level requirement

When an intent schema IS declared, individual fields within it follow the standard sub-language rules from §4.4:

- A field with `required: true` MUST be present in any non-null intent declaration for that kind.
- A field with `required: false` (or unspecified) MAY be omitted.
- If every field in an intent schema is optional, the intent slot itself remains optional at the call level — the caller MAY send `null`, an empty object, or a partial declaration, all of which validate.
- If any field is `required: true`, the intent slot becomes effectively mandatory: a `null` intent will fail validation because the required field is missing. Studios use this to enforce intent declaration on high-stakes operations.

#### Per-call optionality

At the call level, both `intent_user` and `intent_ai` are MAY-fields. Callers (whether human-driven or AI-agent-driven) are not required by the protocol itself to supply them. The catalog's intent schemas may impose that requirement per kind, but the protocol does not impose it globally.

### 6.5 Querying by Intent (Brief)

Intent slots are queryable like any other event field. The full deictic query API is in §7; here it is enough to note that the following query shapes are first-class:

- *"All events where my declared user-intent purpose was `test`."*
- *"The last touch where intent_ai.confidence was `low`."*
- *"All calls where intent_user was null."*
- *"Events where intent_user.purpose differs from intent_ai's interpretation."*

The methodology's promise is that these queries return *facts*, not reconstructions. The intent on a recorded event is the intent that was declared at the time the event was recorded, and nothing else.

---

## 7. Deictic Query API

### 7.1 The Query Model

A SAG query is a structured object that selects a subset of the event log. The same query primitive serves two consumers:

1. **Deictic resolution.** When an AI agent says *"the thing I just touched"*, that phrase is rewritten as a query, executed by SAG, and resolved to a concrete event (and from it, a `target_node`). This is the primary use described in §5.3.
2. **General event lookup.** Studios, the Hub's runtime preview surface, and audit tooling use the same query primitives to fetch event history.

The underlying mechanism is shared. The named shortcuts in §7.6 desugar to the structured query form defined in §7.2–§7.5. There is no separate "deictic API" parallel to the "event query API" — one set of primitives serves both.

### 7.2 Structured Query Shape

A query has four parts: `scope`, `filter`, `ordering`, and `limit`.

```yaml
scope:
  session: current        # or an explicit session_id, or { trace: <trace_id> }
filter:
  kind: persona.*         # exact match or glob; optional
  target_node: persona_node_42   # optional
  source_node: ...        # optional
  caller_id: ...          # optional
  time_window:            # optional
    start: 2026-06-10T08:00:00Z
    end:   2026-06-10T09:00:00Z
  intent_user:            # typed predicate; optional
    purpose: test
  intent_ai:              # typed predicate; optional
    confidence: high
  payload:                # typed predicate; optional
    binding_mode: strict
ordering: desc            # asc or desc; default desc for deictic queries
limit: 1                  # positive integer; default 1
offset: 0                 # optional pagination offset
```

A conformant SAG implementation MUST accept this shape and return a list of events satisfying the query.

### 7.3 Scope

Scope defines the universe of events the query operates over. For v1, two scope types are supported:

| Scope value | Meaning |
|---|---|
| `session: current` | All events in the current session (the default for deictic resolution). |
| `session: <session_id>` | All events in the named session. |
| `trace: <trace_id>` | All events sharing the given `trace_id`, regardless of session. |

A query MUST specify exactly one of `session` or `trace`. Cross-session deictic queries (querying multiple sessions in one query) are deferred to v1.1 and listed in §11.

### 7.4 Filters

The `filter` block applies predicates over event fields. All declared filters are combined with logical AND — an event is included only if it matches every filter present.

#### Field-level predicates

| Filter | Predicate semantics |
|---|---|
| `kind` | Exact match OR glob with `*` as the wildcard. `persona.*` matches any event-kind under the `persona` namespace; `*.signal_rejected` matches that name across all studios. |
| `target_node`, `source_node`, `caller_id` | Exact match on the field's value. |
| `time_window` | Includes events whose `timestamp` falls in `[start, end]` (inclusive). Either bound MAY be omitted. |
| `intent_user`, `intent_ai`, `payload` | Typed predicate. Each named subfield is compared against the candidate event's corresponding subfield using equality, or — for numeric fields — using the comparison operators in §7.4.1. |

#### 7.4.1 Comparison operators for numeric and timestamp fields

Numeric and timestamp predicates MAY use the operators `eq`, `ne`, `lt`, `le`, `gt`, `ge`. The default operator is `eq`:

```yaml
filter:
  payload:
    value: { ge: 0.5, lt: 0.9 }   # 0.5 ≤ value < 0.9
```

For all other field types, the only operator is exact equality.

### 7.5 Ordering, Limits, and Return Shape

#### Ordering
- `ordering: desc` returns events in reverse-chronological order (newest first). This is the default for deictic queries because *"the thing I just touched"* means the most recent.
- `ordering: asc` returns events in chronological order. Used for trace replay and forward-walk queries.

#### Limit and offset
- `limit: N` returns at most N events. Default is 1 for deictic queries; consumers fetching trace history typically set higher limits.
- `offset: N` skips the first N matching events. Used for positional queries such as *"the second-to-last thing I touched"* — `ordering: desc, limit: 1, offset: 1`.

#### Return shape
- A query always returns a **list of events**, possibly empty. A query with `limit: 1` returns a list of zero or one event, not a bare event. This keeps the return type uniform across all queries.
- Each event in the result is a complete record per the schema in §2 — every field of the recorded event is included.

#### Use as a target for operation calls (§5.3)
When a query result is used as the `target` of an operation call, SAG resolves the query, takes the first event in the returned list, and extracts that event's `target_node` as the resolved target. If the result list is empty, the operation call is rejected with `sag.target_not_found` (§5.5).

### 7.6 Named Shortcuts

The following named query forms desugar to structured queries. They are protocol-level conveniences for the most common deictic patterns. A conformant SAG implementation MUST accept both the named form and its structured equivalent.

| Named form | Desugars to |
|---|---|
| `last_touch()` | `{ scope: { session: current }, ordering: desc, limit: 1 }` |
| `last_n_touches(N)` | `{ scope: { session: current }, ordering: desc, limit: N }` |
| `nth_last_touch(N)` | `{ scope: { session: current }, ordering: desc, limit: 1, offset: N-1 }` |
| `last_touch_of_kind(kind)` | `{ scope: { session: current }, filter: { kind: <kind> }, ordering: desc, limit: 1 }` |
| `last_touch_on_node(node_id)` | `{ scope: { session: current }, filter: { target_node: <node_id> }, ordering: desc, limit: 1 }` |
| `events_in_trace(trace_id)` | `{ scope: { trace: <trace_id> }, ordering: asc, limit: <unbounded-per-implementation> }` |
| `events_in_session(session_id)` | `{ scope: { session: <session_id> }, ordering: asc, limit: <unbounded-per-implementation> }` |
| `last_touch_with_intent(slot, predicate)` | `{ scope: { session: current }, filter: { <slot>: <predicate> }, ordering: desc, limit: 1 }` where `<slot>` is `intent_user` or `intent_ai`. |

Implementations MAY add additional named shortcuts in v1.1+; the named-shortcut surface is open to extension as long as every shortcut desugars to a valid structured query.

### 7.7 Empty and Ambiguous Results

#### Empty results
An empty result list is itself a fact-of-record: the query matched nothing. It is not an error.

- For deictic resolution as a target in §5.3, an empty result triggers a `sag.target_not_found` rejection event.
- For general event lookup, the caller decides how to handle an empty result. The protocol imposes no behavior.

#### Ambiguous results
A query with `limit: 1` that matches multiple events is resolved by the ordering: with `desc` (the default), the newest matching event wins. There is no "ambiguity error" at the protocol level — the ordering deterministically resolves the choice.

Callers that need to detect multiplicity SHOULD query with a higher limit and inspect the result list length, rather than relying on protocol-level ambiguity detection.

### 7.8 Use in Operation Calls

When an operation call (§5) supplies a query as its `target`, the query MUST be a complete structured query or a named shortcut. The query is resolved synchronously before any other validation step in §5.4. The resolved `target_node` is recorded on the resulting event.

The original query expression is NOT recorded on the resulting event by default. If a studio wants to preserve the original deictic expression as part of the operation's audit trail, it MUST do so by adding the expression to the operation's `intent_user` or `intent_ai` declaration (which is then subject to the intent-schema rules in §6).

---

## 8. Runtime Contract

This section specifies the operational behavior of a conformant SAG implementation: when emissions happen, what blocks on what, how routing flows, what fails how, and how studios enter and leave the system.

### 8.1 Emission Semantics

Every signal-crossing and every operation call invokes SAG synchronously. The caller's execution context blocks from the moment a signal is submitted until the moment SAG either acknowledges its successful recording or rejects it.

A conformant SAG implementation MUST guarantee, before returning control to the caller, that:

1. All validation steps (§5.4, §9) have completed.
2. The resulting event is durably persisted to storage. *Durable* means the storage acknowledged the write; in-memory buffers without flush guarantees do not count.
3. If the call was accepted, the event is queryable by a subsequent §7 query against the same SAG instance.

A signal whose emission has not yet returned MUST NOT be considered to have "crossed." From the caller's perspective, the moment of crossing and the moment of recording are the same moment. There is no intermediate state where a signal has propagated but the event log does not yet reflect it.

This is the temporal companion to the immutability guarantee in §2.3: combined, they ensure there is never a moment where the system's behavior diverges from its recorded fact-history.

### 8.2 Routing

All signal-crossings flow through SAG. This includes:

- **Cross-studio signals.** A node in studio A sending to a node in studio B passes through SAG.
- **Intra-studio signals.** A node in studio A sending to another node in studio A also passes through SAG.
- **Self-loops.** A node sending a signal to one of its own inputs (e.g., a recursive operation) passes through SAG.

Studios MUST NOT establish direct point-to-point signal channels that bypass SAG, even for intra-studio communication, even as an optimization. The uniformity of the routing path is what guarantees uniformity of the event log: every signal that crossed is in the log, and every entry in the log was a signal that crossed. Special-casing intra-studio paths would reintroduce a dual-path surface where signals could exist without corresponding events.

Routing is otherwise mechanical: SAG inspects the resolved `target_node` (after deictic resolution per §5.3) and dispatches the signal to the studio that owns that node, identified by the `studio` field on the event. The receiving studio's input handler executes; any signals it emits during execution are themselves new signal-crossings, subject to this same routing rule.

### 8.3 Failure Mode — Hard-Block on SAG-Down

If SAG is unreachable from a caller, the caller's signal MUST NOT cross. The studio MUST surface SAG-unavailability as a hard error to the layer that invoked the signal. No fallback paths, no local queues, no eventual-consistency modes, no in-memory deferral are permitted.

Concretely:

- A node attempting to emit during SAG outage receives an error from the emission call and MUST propagate it upward.
- A studio whose registration handshake (§8.4) fails because SAG is unreachable MUST fail to load.
- Read queries (§7) against an unreachable SAG return an error to the caller; the caller does not receive partial or cached results.

The rationale is consistent with the rest of the protocol: it is preferable for the system to stop than for it to silently produce signals without corresponding facts. A stopped system is observable as stopped; a system producing unrecorded signals is observable as broken in a way that requires reconstructing what was lost.

Recovery from SAG-down is a startup process, not a runtime process. Once SAG is reachable again, studios re-establish through the registration handshake; callers retry their signals from the application layer.

### 8.4 Registration Handshake

A studio enters SAG's active set through a registration handshake at studio load. The handshake has four phases. Each MUST complete successfully before the next begins; any failure aborts registration entirely.

#### Phase 1 — Parse
The studio's NOF parser (§4.5) reads the studio's `.nof.md`. It locates the `## SAG Catalog` section, parses every catalog entry, and parses the per-node `emits:` annotations. Schema validation per §4.4 occurs here. Any parse error aborts.

#### Phase 2 — Submit
The parsed catalog and emit-points are submitted to SAG as a registration request. The request includes:

- The studio's claimed namespace (the prefix of every kind name).
- The list of `(kind, schema_version)` entries with their payload, `intent_user`, and `intent_ai` schemas.
- For each node, the `emits:` annotations cross-referenced against the catalog.

#### Phase 3 — Validate
SAG performs registration-time validation:

- The claimed namespace MUST NOT be a reserved namespace (`sag.*`, `meta.*`).
- The claimed namespace MUST NOT already be owned by another currently-registered studio.
- Every catalog entry's `name` MUST begin with the claimed namespace prefix.
- Every kind name MUST satisfy the character rules in §3.1.
- Every schema MUST be valid under §4.4.
- Every emit-point's `(kind, schema_version)` MUST appear in the submitted catalog.

Any failure rejects the registration. SAG records a `sag.studio_registration_failed` event including the reason in its payload. The studio's load fails.

#### Phase 4 — Commit
On successful validation, SAG atomically:

- Adds every submitted catalog entry to the catalog (§3.3).
- Records the studio as the owner of its namespace.
- Records a `sag.studio_registered` event whose payload identifies the studio, its namespace, and the kinds registered.

The studio is now active and MAY emit events under its namespace.

#### Partial registration is forbidden
A studio either registers its full declared catalog or it does not register at all. SAG MUST NOT accept a subset of a studio's declarations even if some entries fail validation. This is the same hard-failure principle as §4.5 applied at the runtime boundary.

### 8.5 Lifecycle Events

The following protocol-level event kinds are emitted automatically by SAG itself, under the `sag.*` reserved namespace. Studios MUST NOT emit these directly.

| Kind | When emitted |
|---|---|
| `sag.studio_registered` | After successful registration (§8.4 Phase 4). |
| `sag.studio_registration_failed` | After a registration request fails any validation step. |
| `sag.session_started` | When a new `session_id` first appears in any event. The session-start event is recorded with that `session_id` and `trace_id = id`. |
| `sag.session_ended` | When a session is explicitly closed by the application layer. Implicit/timeout-based session ending is out of scope for v1. |
| `sag.signal_rejected` | Umbrella kind covering rejections detailed in §5.5. |
| `sag.read_parity_drift` | Reserved for dual-backend implementations where read paths disagree (consistent with the parity-drift design in the kg-factory persistence stack). |

Studio deregistration is deferred to v1.1 and listed in §11.

### 8.6 Concurrency and Ordering

For v1, a SAG instance is assumed to be **single-writer**: one logical SAG instance serializes all event writes. Concurrent emissions from multiple callers are serialized by SAG; each caller's emission is fully persisted before SAG acknowledges and proceeds to the next.

This gives the following properties:

- Within a single SAG instance, the event log is a totally ordered sequence.
- `ORDER BY id` and `ORDER BY timestamp` yield the same order (per the UUIDv7 monotonicity rule in §2.4).
- Two events with the same `trace_id` are guaranteed to be in causal order.
- A read query (§7) executed after an emission's acknowledgment is guaranteed to see that emission's event in its results.

Distributed or multi-instance SAG topologies (sharding, replication, cross-region) are out of scope for v1 and listed in §11. The single-instance assumption simplifies the conformance surface and matches the personal-workbench scope of the `modules/` architecture.

---

## 9. Validation Rules

This section specifies what SAG validates before persisting an event, the semantics of that validation, and how validation failures are recorded.

### 9.1 Validation Timing

Validation runs **after** target resolution (§5.3) and **before** event persistence (§8.1). A signal is never persisted as a successful event under one `(kind, schema_version)` and then re-validated against a different schema; the validation step locks the schema interpretation at emit time.

More precisely, in the §5.4 pipeline, validation occupies steps 4, 5, and 6:

- Step 4 — `payload` validates against the catalog's `payload_schema` for the determined `(kind, schema_version)`.
- Step 5 — `intent_user` validates against `intent_user_schema` (if non-null in the catalog).
- Step 6 — `intent_ai` validates against `intent_ai_schema` (if non-null in the catalog).

If any of these fails, the pipeline aborts at the failing step. No event of the originally-intended kind is recorded. Only a rejection event (§9.4) is recorded.

### 9.2 Scope of Validation

A conformant SAG validator MUST check, for every operation call (§5) and every direct event emission:

1. **Kind is registered.** The `(kind, schema_version)` pair is present in the catalog (§3.3). If not, reject with `sag.kind_not_in_catalog`.
2. **Studio namespace ownership.** The `studio` derived from `kind` matches the namespace owned by the emitting studio. If not, reject with `sag.namespace_violation`.
3. **Payload schema conformance.** Every required field is present; every present field matches its declared type and constraints (per the sub-language in §4.4).
4. **Intent schema conformance.** If the catalog declares an `intent_user_schema`, the call's `intent_user` (if non-null) conforms to it; if the catalog says `intent_user_schema: null`, the call MUST supply `intent_user: null` (per §6.4). Same rules for `intent_ai`.
5. **Endpoint validity.** `target_node` is a registered node; `source_node`, if non-null, is a registered node. References to nonexistent nodes are rejected.
6. **Caller authentication.** `caller_id` matches the authenticated caller. Authorization (which callers may invoke which inputs) is deferred per §5.7.
7. **Field-level constraints.** Numeric `min`/`max`, string `max_length` and `pattern`, enum `values`, array `max_length`, and any other constraints declared in the schemas.

### 9.3 Strict Semantics

Validation is strict. The validator MUST NOT perform any of the following implicit transformations:

- **No type coercion.** The string `"5"` is not the integer `5`. The string `"true"` is not the boolean `true`. A schema declaring `type: integer` rejects a string-typed value, even if the string is numerically parseable.
- **No implicit defaults.** If a field is `required: true` and absent, the validator rejects. The validator MUST NOT silently fill in a default unless the schema field explicitly declares a `default` value, in which case the default is applied and the field is treated as present.
- **No fuzzy field-name matching.** `kb_id` and `kbId` are different field names. The validator does not normalize case, strip underscores, or apply any other transformation to field names before lookup.
- **No partial-match enum values.** Enum values are compared with strict equality. `"test"` matches `[test, explore, commit]`; `"testing"` does not.
- **No range coercion.** A numeric value violating a `min` or `max` is rejected, not clamped.

Strictness preserves the methodology's guarantee at the validation layer: what the call supplied is what the event records, modulo only explicit-default substitution. Implicit transformations would introduce a drift surface between the call as sent and the event as recorded.

### 9.4 Rejection Event Shape

When validation fails, SAG records a single rejection event under the appropriate kind from §5.5 or §9.2. The rejection event's `payload` has the following shape:

```yaml
payload:
  call_target: <original target expression — explicit node ID or deictic query>
  call_input: <input name attempted>
  call_kind: <kind that would have been emitted on success>
  call_schema_version: <schema version of the intended kind>
  violations:
    - field_path: payload.kb_id
      expected: { type: string, required: true }
      actual: null
      reason: required_field_missing
    - field_path: intent_user.purpose
      expected: { type: enum, values: [test, explore, commit] }
      actual: "experimentation"
      reason: enum_value_not_admitted
```

#### Required payload fields on rejection events

| Field | Required | Notes |
|---|---|---|
| `call_target` | yes | The target as supplied, before resolution (deictic expressions preserved verbatim). |
| `call_input` | yes (if the call supplied one) | The input name; may be absent for direct event emissions. |
| `call_kind` | yes (if determinable) | The kind that would have been emitted on success. Absent if rejection happened before kind determination (e.g., unknown kind). |
| `call_schema_version` | yes (if determinable) | Same condition as `call_kind`. |
| `violations` | yes (for validation failures) | Non-empty list. Other rejection causes (e.g., `sag.target_not_found`) MAY use a different payload shape per §5.5. |

#### Violation entry shape

| Field | Required | Notes |
|---|---|---|
| `field_path` | yes | Dot-delimited path to the offending field (e.g., `payload.binding.tags[0]`). |
| `expected` | yes | The schema fragment the field was checked against. |
| `actual` | yes | The value the call supplied (or `null` if absent). |
| `reason` | yes | A short machine-readable code: `required_field_missing`, `type_mismatch`, `enum_value_not_admitted`, `range_violation`, `pattern_mismatch`, `unknown_field`, `intent_slot_must_be_null`, `intent_slot_must_not_be_null`, etc. |

### 9.5 Aggregation: One Rejection Event Per Call

A single call that fails validation in multiple ways MUST produce **one** rejection event whose `violations` list contains all violations detected, not one event per individual violation.

The rationale follows the methodology's "one fact per outcome" pattern: the outcome of a single call is rejection-or-acceptance, a single result. Spreading a single rejection across multiple events would inflate the event log and complicate trace reconstruction without adding factual content.

Implementations MAY short-circuit after detecting the first violation if their internal pipeline can't continue (e.g., if a `payload` field type is wrong, downstream checks against that field cannot meaningfully run). In that case, the `violations` list contains only the first detected violation, and the rejection event still represents the call's outcome as a single fact.

### 9.6 Validation Outcomes as Facts

Rejection events are recorded under the same immutability and queryability rules as accepted events. They are not "less real" than successful events — they are the fact-of-record that a call was attempted and rejected. The methodology applies symmetrically to acceptance and rejection.

Consequences:

- A studio or AI agent that wants to know "what calls have been rejected against this node" issues a §7 deictic query filtered by `kind` matching the rejection kinds and `target_node` matching the node. The answer is grounded in the event log, not in error-log scraping.
- A retry following a rejection MAY share the `trace_id` of the rejection event, preserving the call → reject → retry → accept lineage as a single queryable chain.
- The methodology's defense against gaslighting extends here: a caller cannot later claim *"I never sent that bad call"* if the rejection event is on record. The negative outcome is as factually grounded as the positive one.

---

## 10. Worked Example

This section walks a single concrete scenario end-to-end through every protocol surface defined in §1–§9: a `.nof.md` snippet, a studio registration, an AI operation call with deictic resolution, the recorded SAG event, and a rejection variant.

The example uses a hypothetical `persona-studio` and one of its nodes. Every field shown below would be present in a real conformant implementation; the values are illustrative.

### 10.1 Scenario

A user is testing how a persona node behaves when bound to a knowledge base. They have just created a persona node and tell the AI agent:

> *"Attach the wiki knowledge base to the persona I just made. I'm testing this binding."*

The AI's tool-call layer transforms this utterance into a structured SAG operation call. The next subsections show every step from declaration through to recorded fact.

### 10.2 The Studio's `.nof.md` Snippet

The `persona-studio` `.nof.md` includes two SAG-related surfaces: the catalog declaration and the per-node `emits:` annotation. Both are introduced in §4.

````markdown
## SAG Catalog

```yaml
kinds:
  - name: persona.created
    schema_version: "1.0"
    description: Emitted when a new persona node is created in the studio.
    payload_schema:
      persona_id: { type: node_id, required: true }
      base_model: { type: string, required: true }
    intent_user_schema:
      purpose: { type: enum, values: [test, explore, commit], required: true }
    intent_ai_schema: null

  - name: persona.kb_attached
    schema_version: "1.0"
    description: Emitted when a KB reference is bound to a persona node.
    payload_schema:
      kb_id: { type: string, required: true }
      binding_mode: { type: enum, values: [strict, loose], required: true }
    intent_user_schema:
      purpose: { type: enum, values: [test, explore, commit], required: true }
      notes:   { type: string, required: false, max_length: 200 }
    intent_ai_schema:
      interpretation: { type: string, required: true }
      confidence:     { type: enum, values: [low, medium, high], required: true }
```

## Nodes

```yaml
nodes:
  - id: persona_node_42
    type: persona
    inputs:
      attach_kb:       { type: KB_REFERENCE }
      set_temperature: { type: FLOAT_0_TO_1 }
    outputs:
      kb_bound:        { type: BINDING_RESULT }
    emits:
      - on: input_received
        input: attach_kb
        kind: persona.kb_attached
        schema_version: "1.0"
      - on: output_fired
        output: kb_bound
        kind: persona.binding_completed
        schema_version: "1.0"
```
````

### 10.3 Studio Registration

At studio load, the four-phase handshake from §8.4 runs:

- **Phase 1 (Parse).** The NOF parser reads the file, validates the catalog YAML and the node block, and confirms every kind referenced in `emits:` is declared in `## SAG Catalog`.
- **Phase 2 (Submit).** The parsed payload is submitted to SAG.
- **Phase 3 (Validate).** SAG checks that `persona` namespace is not reserved and is not already owned, that all kind names match `persona.*`, and that all schemas are valid under §4.4.
- **Phase 4 (Commit).** SAG adds the catalog entries, records the studio as owner of the `persona` namespace, and emits a `sag.studio_registered` event.

The lifecycle event has the shape:

```yaml
id: 0190a8f0-1234-7000-89ab-000000000001
timestamp: 2026-06-10T10:00:00.000000Z
session_id: sess-system-bootstrap-2026-06-10
trace_id: 0190a8f0-1234-7000-89ab-000000000001
kind: sag.studio_registered
schema_version: "1.0"
studio: sag
source_node: null
target_node: null
payload:
  studio: persona
  namespace: persona
  kinds_registered:
    - persona.created@1.0
    - persona.kb_attached@1.0
    - persona.binding_completed@1.0
intent_user: null
intent_ai: null
caller_id: system-loader
```

### 10.4 The Operation Call

Earlier in the session, the AI agent already called `persona.created` against the studio's create endpoint and the user said *"that's the one I want to test."* That earlier call produced an accepted event whose `target_node` is `persona_node_42`. It sits in the session log.

When the user then says *"attach the wiki KB to the persona I just made"*, the AI's tool layer produces this call:

```yaml
target:
  last_touch_of_kind: persona.created
input: attach_kb
payload:
  kb_id: wiki-kb-001
  binding_mode: strict
intent_user:
  purpose: test
  notes: "testing this binding"
intent_ai:
  interpretation: "strict binding to wiki KB; expecting deterministic retrieval scope"
  confidence: high
session_id: sess-2026-06-10-001
caller_id: ai-agent-claude-001
```

The `target` field uses one of the named shortcuts from §7.6.

### 10.5 SAG's Processing

SAG runs the §5.4 pipeline:

1. **Resolve `target`.** The shortcut `last_touch_of_kind: persona.created` desugars to `{ scope: { session: current }, filter: { kind: persona.created }, ordering: desc, limit: 1 }`. SAG executes the query, finds the earlier `persona.created` event, and extracts its `target_node` → `persona_node_42`.
2. **Verify `input`.** `attach_kb` is declared on `persona_node_42`. ✓
3. **Identify `(kind, schema_version)`.** The node's `emits:` block maps `on: input_received` of `attach_kb` to `persona.kb_attached@1.0`. ✓
4. **Validate `payload`.** Both `kb_id` (string, present) and `binding_mode` (enum value `strict` ∈ `[strict, loose]`) satisfy the schema. ✓
5. **Validate `intent_user`.** `purpose: test` ∈ `[test, explore, commit]`; `notes` is optional and within `max_length: 200`. ✓
6. **Validate `intent_ai`.** `interpretation` is a non-empty string; `confidence: high` ∈ `[low, medium, high]`. ✓
7. **Verify `caller_id`.** Matches authenticated caller. ✓
8. **Generate `trace_id`.** No prior trace; SAG assigns `trace_id = id` for the root event.
9. **Record the event.**
10. **Dispatch** to `persona_node_42`'s `attach_kb` handler.

### 10.6 The Recorded Event

```yaml
id: 0190a8f0-1234-7000-89ab-000000003a01
timestamp: 2026-06-10T11:00:00.182311Z
session_id: sess-2026-06-10-001
trace_id: 0190a8f0-1234-7000-89ab-000000003a01
kind: persona.kb_attached
schema_version: "1.0"
studio: persona
source_node: null
target_node: persona_node_42
payload:
  kb_id: wiki-kb-001
  binding_mode: strict
intent_user:
  purpose: test
  notes: "testing this binding"
intent_ai:
  interpretation: "strict binding to wiki KB; expecting deterministic retrieval scope"
  confidence: high
caller_id: ai-agent-claude-001
```

Note that the original `target` expression (`last_touch_of_kind: persona.created`) is NOT recorded on the event by default — per §7.9, the resolved `target_node` is the recorded fact. The AI's interpretation in `intent_ai` is what preserves *why* it called this specific node.

When `persona_node_42`'s handler finishes binding the KB and fires its `kb_bound` output, a second event `persona.binding_completed@1.0` is recorded with the same `trace_id`. A §7 query `events_in_trace(<trace_id>)` returns both events as the chain that this single AI utterance produced.

### 10.7 Rejection Variant

Suppose the AI's tool layer instead supplied an out-of-enum value for `purpose`:

```yaml
intent_user:
  purpose: experimentation       # not in [test, explore, commit]
  notes: "testing this binding"
```

Steps 1–4 of §5.4 succeed. Step 5 (intent_user validation) fails. The pipeline aborts. No `persona.kb_attached` event is recorded. SAG records a single rejection event per §9.4 / §9.5:

```yaml
id: 0190a8f0-1234-7000-89ab-000000003a02
timestamp: 2026-06-10T11:00:00.196740Z
session_id: sess-2026-06-10-001
trace_id: 0190a8f0-1234-7000-89ab-000000003a02
kind: sag.intent_validation_failed
schema_version: "1.0"
studio: sag
source_node: null
target_node: persona_node_42
payload:
  call_target:
    last_touch_of_kind: persona.created
  call_input: attach_kb
  call_kind: persona.kb_attached
  call_schema_version: "1.0"
  violations:
    - field_path: intent_user.purpose
      expected: { type: enum, values: [test, explore, commit] }
      actual: experimentation
      reason: enum_value_not_admitted
intent_user: null
intent_ai: null
caller_id: ai-agent-claude-001
```

The AI receives the rejection. It can read the `violations[0]` entry, see exactly which enum admitted which values, and retry with `purpose: test`. The retry MAY supply `trace_id: 0190a8f0-1234-7000-89ab-000000003a02` to preserve the lineage; the eventual accepted event then sits in a queryable trace with its rejected predecessor.

The methodology's promise holds end-to-end: the rejection is a fact-of-record, the violation detail is structured, the retry is grounded in the prior rejection's facts, and no party can later claim the bad call was never made or the rejection was for a different reason.

---

## 11. Out of Scope for v1

This section enumerates capabilities that v1 deliberately does not specify. Two categories are tracked separately:

- **Deferred features** (§11.1) — additive capabilities that are coherent with the methodology and may be specified in a future protocol version.
- **Permanently out of scope** (§11.2) — capabilities prohibited by §1.3 that will not appear in any future version because they violate the methodology.

### 11.1 Deferred Features

The following items are absent from v1 but compatible with the protocol's design. Each entry names the capability, the section where v1 explicitly notes its absence, and a one-line reason.

| Capability | Referenced in | Why deferred |
|---|---|---|
| Caller authorization (policy-driven lookup of who may call which inputs on which nodes) | §5.7 | The `caller_id` field is already captured and authenticated; only the policy lookup logic is missing. Adding it requires a separate decision on policy representation, which deserves its own design cycle. |
| Cross-session deictic queries (single query spanning multiple `session_id` scopes) | §7.3 | Within-session scope covers the deictic use case end-to-end. Cross-session adds an orthogonal "scope unification" surface that should be designed against a real motivating workflow rather than speculatively. |
| Studio deregistration and clean unload | §8.5 | The v1 model treats studio load as one-way. Clean deregistration requires a decision on what happens to existing events under the unloaded studio's namespace (kept queryable? archived? namespace reusable?). |
| Implicit / timeout-based session ending | §8.5 | v1 requires explicit `sag.session_ended`. Timeout policies vary too widely to standardize without a concrete cross-studio convention. |
| OR semantics and richer query operators in `filter` blocks | §7.4 | v1 supports AND-only filter composition. Structured `or` / `not` operators are additive and can be specified later without breaking existing queries. |
| Relative time-window specifications in queries (e.g., `last_5_minutes`) | §7.4 | v1 requires absolute ISO 8601 bounds. Relative durations introduce a clock-source question (server, caller, recording-time-minus-N) that needs explicit resolution. |
| Distributed / multi-instance SAG topologies (sharding, replication, cross-region) | §8.6 | v1 assumes single-writer for total ordering. Multi-instance requires a consensus or partial-ordering design that is out of scope for a personal-workbench substrate. |
| SAG-as-pubsub for external consumers (subscriptions, webhooks, push notifications) | (implicit) | v1 specifies pull-based queries only. Push semantics introduce delivery-guarantee questions (at-least-once, at-most-once, exactly-once) that should be designed against a real consumer profile. |
| Canonical wire format specification | §10 | v1 is format-agnostic; YAML is used illustratively. A normative wire format (JSON, MessagePack, CBOR, etc.) is an interop-layer decision that need not constrain the data model. |
| Removal of registered catalog entries | §3.3 | v1's catalog is append-only except for `deprecated_at`. Removal raises the question of what happens to existing events under the removed kind; the safer default is forbid-in-v1 and revisit if real removal cases emerge. |
| Schema-migration tooling (helpers for studios evolving payload schemas across versions) | §2.5, §3.3 | The protocol forbids retroactive payload rewriting. Tooling that helps studios author compensating events or new-version emitters is additive and out of v1 scope. |
| Multi-actor calls (single call attributed to multiple `caller_id`s, e.g., human + AI co-signing) | §5.2 | v1 records a single `caller_id` per call. Co-signed operations could be modeled as a separate kind, but a first-class multi-actor field deserves its own design. |

### 11.2 Permanently Out of Scope

The prohibitions in §1.3 are not deferred — they will not appear in any future version of this protocol. Cross-referenced here for completeness:

- Custom log instrumentation at studio boundaries.
- Asynchronous side-channels for event emission.
- Direct studio-to-studio signal paths that bypass SAG.
- Untyped payloads.
- Free-text intent fields.
- Inference of undeclared intent.
- Mutation of recorded events.

These items are load-bearing for the methodology. Removing any of them would reintroduce the drift surfaces the protocol exists to defeat. Future protocol versions MAY extend the conformance surface; they MUST NOT relax these prohibitions.

### 11.3 Versioning Path Forward

A future protocol version specifying any deferred feature in §11.1 MUST:

- Increment the protocol version in §1's frontmatter (e.g., `sag-event-protocol/1.1`).
- Preserve backward compatibility with v1 events: every event recorded under v1 MUST remain queryable and valid under the new version.
- Cross-reference the §11.1 row it consumes, so the deferral list shrinks over time and changes are auditable.

This is the same append-only discipline the catalog and event log themselves obey, applied to the specification document. The methodology applies to the protocol's own evolution: changes are facts, not interpretations.
