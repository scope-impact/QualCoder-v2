# QualCoder v2 vs. Label Studio

A side-by-side comparison of two open-source tools that both involve "marking
up data," but target very different users and workflows. The short version:
**Label Studio is an ML data-labeling platform; QualCoder v2 is a qualitative
data analysis (QDA) application.** They overlap on the surface (both let you
annotate text, images, audio, and video) but diverge sharply on methodology,
data model, and intended user.

---

## At-a-glance

| Dimension | QualCoder v2 | Label Studio |
|---|---|---|
| Primary purpose | Qualitative data analysis (coding, theming, interpretation) | Producing labeled datasets for ML training & evaluation |
| Target user | Social scientists, UX researchers, ethnographers | ML engineers, data scientists, annotation teams |
| Methodology heritage | Saldaña / Grounded Theory / Thematic Analysis / Framework Analysis | Active learning, RLHF, supervised dataset creation |
| Deployment | PySide6/Qt desktop app (single-user, local-first) | Web app (Django + React), self-hosted or SaaS |
| Architecture | DDD vertical slices, event-sourced, SQLite | Django monolith, PostgreSQL, REST API |
| Multi-user / teams | Not first-class (local project files, version control) | First-class (accounts, projects, assignments, agreement) |
| AI integration | MCP tools — AI agents are first-class users of the app | ML Backend SDK — model serves predictions for human review |
| License | LGPL-3.0 | Apache-2.0 (Community); commercial Enterprise tier |

---

## What each tool optimizes for

**Label Studio** optimizes for *throughput and consistency*. You define a
labeling schema (XML config), import a batch of tasks, assign annotators, and
export structured labels. Quality is measured by inter-annotator agreement and
gold-standard accuracy. The end product is a **dataset**.

**QualCoder v2** optimizes for *interpretation and theory building*. You import
heterogeneous sources, iteratively develop a coding scheme as patterns emerge,
write memos about what you're seeing, and organize codes into hierarchies and
themes. Quality is measured by trustworthiness criteria (Lincoln & Guba),
audit trails, and reflexivity. The end product is an **argument** about the
data.

---

## Data & annotation model

### Text

| | QualCoder v2 | Label Studio |
|---|---|---|
| Unit | Free-form text segment (character ranges) | Tasks (one document/sample per task) |
| Annotation | "Code" applied to a span; segments can carry memos | Spans / labels / classifications per `<Labels>` config |
| Schema | Codes + categories form a researcher-evolved hierarchy | Schema is pre-declared in XML at project creation |
| Overlap | Multiple codes per span supported; segments can nest | Overlap rules configurable per `<Labels>` element |
| Cross-source | A code spans every source it touches; views aggregate | Per-task; aggregation is downstream of export |

### Images / Audio / Video

Both support all three. The semantics differ:

- **Label Studio** asks: "where is the object?" → bounding boxes, polygons,
  segmentation masks, temporal regions, transcription transcripts. Output is
  geometry + class.
- **QualCoder v2** asks: "what does this segment *mean*?" → region or
  time-range gets a code from your evolving scheme, plus optional memo. The
  region is a pointer to interpretive work, not a class label.

### Structured / behavioural data

QualCoder v2 has a **Firebase Analytics import** (QC-051) that pulls event
data and turns it into case attributes — useful when an interview participant
is also a product user. Label Studio doesn't model this; it labels time-series
as a generic data type.

---

## AI / ML integration — the philosophical split

This is where the tools diverge most.

**Label Studio's ML backend**: A model exposes a prediction API; Label Studio
shows predictions to humans who correct them. The loop produces training data
for that model. The AI is the *subject* of labeling.

**QualCoder v2's MCP tools**: Every domain operation (create code, apply code,
suggest codes, find duplicates, auto-code by pattern, find similar passages,
transcribe media, detect speakers) is exposed as an MCP tool. An AI agent
operates the application *as a peer to the researcher*. The AI is a
*collaborator*, not the labeled subject.

Concrete feature mapping in QualCoder v2:

- `QC-028.07` Suggest new codes from document content
- `QC-028.08` Detect duplicate codes (token-level similarity, with memo
  comparison when both have descriptions)
- `QC-029.08` Suggest codes for a specific text segment
- `QC-031.05`–`07` Transcribe media → detect speakers → suggest codes from
  transcript
- `QC-032.05`–`06` Auto-code by speaker; find passages similar to a coded
  segment

Crucially, every AI suggestion is a *suggestion*: approve/reject/edit before
it touches the project. The audit trail records who (or what agent) made each
change.

---

## Architecture

**QualCoder v2**

- PySide6/Qt 6 desktop app, Python 3.12+
- DDD vertical slices: `contexts/{coding,sources,cases,projects,settings,folders,exchange,storage}`
- Each context split into `core/` (domain), `infra/` (repos), `interface/`
  (signal bridges + MCP handlers), `presentation/` (Qt screens)
- Event bus + signal bridge pattern: command handlers emit events → bridge
  converts them to Qt signals → UI reacts. The same events power AI agents.
- SQLite per-project with UUIDv7 keys (ADR-001) and a sync-engine pattern
  (ADR-002)
- S3-compatible storage backend for media (QC-047)

**Label Studio**

- Django backend + React frontend, served as a web app
- PostgreSQL (production) / SQLite (dev)
- Labeling configs are XML templates rendered to a React component tree
- REST API + Python SDK + webhooks; ML Backend is a separate process
- Cloud storage adapters for S3 / GCS / Azure as task sources

### Architectural consequences

- Label Studio scales to teams of annotators on one server but assumes the
  schema is largely fixed; changing the labeling config mid-project is
  awkward.
- QualCoder v2 expects the coding scheme to evolve constantly — merging,
  splitting, renaming, recoloring codes are first-class operations with
  history and undo (version control feature). It's single-user per project
  file, but the file is portable.

---

## Collaboration & multi-user

| | QualCoder v2 | Label Studio |
|---|---|---|
| Accounts / roles | None (single user per project file) | Annotator / reviewer / manager roles |
| Task assignment | N/A | Built-in distribution & queues |
| Agreement metrics | Inter-coder reliability (planned, methodology supports it) | Built-in agreement matrices |
| Sharing | Project file + version control history | Server-based, live |

Label Studio wins decisively for crowd / team annotation. QualCoder v2's bet
is that AI agents reduce the *need* for human teams for many coding tasks,
and that for the work humans still do, version-controlled project files +
audit trails are sufficient.

---

## Export & interop

- **Label Studio**: JSON, CSV, CoNLL, COCO, Pascal VOC, YOLO, and others via
  `label-studio-converter` — designed to plug directly into ML training
  pipelines.
- **QualCoder v2**: REFI-QDA exchange format (the QDA-tool interop standard,
  via the `exchange` context), plus project-file-level export. The target is
  other QDA tools (NVivo, ATLAS.ti, MAXQDA), not ML frameworks.

---

## When to pick which

**Pick Label Studio if** you're building a training set, evaluating an LLM,
running RLHF, doing NER for an NLP model, or coordinating a team of paid
annotators against a fixed schema.

**Pick QualCoder v2 if** you're doing thematic analysis of interview
transcripts, ethnographic fieldnotes, focus group recordings, or mixed-media
research, and you want an audit trail of an *interpretive* process with AI
helping rather than being trained.

They are not really competitors. The clearest case where they overlap is
"large corpus of text, coarse classification, single researcher" — and even
then, Label Studio's schema-first model fights against the inductive coding
that QualCoder v2 is built around.

---

## References

- Label Studio: <https://labelstud.io/> · <https://github.com/HumanSignal/label-studio>
- QualCoder v2 architecture: [`docs/ARCHITECTURE.md`](../ARCHITECTURE.md)
- Functional DDD design: [`docs/design/FUNCTIONAL_DDD_DESIGN.md`](../design/FUNCTIONAL_DDD_DESIGN.md)
- AI / agent context design: [`docs/design/AGENT_CONTEXT_DESIGN.md`](../design/AGENT_CONTEXT_DESIGN.md)
- AI features in QualCoder v2: [`docs/user-manual/ai-features.md`](../user-manual/ai-features.md)
