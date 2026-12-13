---
title: 🧠 IDEA → Towards a SotA Data Layer for Agentic Memory
subtitle: Beginner to Advanced AI Scientists and Engineers | Today's word: Provenance · Herkunft · 由来 (ゆらい) · מָקוֹר
date: 2026; 12; 12
---

![](/blog/assets/adl_pipeline.webp)

<br>

#### *Being in San Francisco makes you ridiculously productive, and this week I spent some of my time prototyping a proof of concept for an end-to-end **data layer pipeline**: a substrate that sits between an organization's documents and the agents that need to reason about them.*

#### *Documents go in; **[Amazon Bedrock](https://aws.amazon.com/bedrock/)** turns them into typed records; a bitemporal link table turns those records into dated, evidenced facts; and an **[MCP](https://modelcontextprotocol.io/)** server lets any agent walk those facts through time and cite exactly where each one came from. Today, we'll take it apart piece by piece.*

<br>

The whole thing is open source, and you should definitely check the **[source code on GitHub](https://github.com/future-ai-org/data-layer-for-agent-memory)**: it runs on your laptop in two commands, with or without AWS, and every snippet in this post is lifted from it.

<br>

The stack we'll be learning about is:

1️⃣ **[Amazon Bedrock](https://docs.aws.amazon.com/bedrock/latest/userguide/conversation-inference.html)**: the Converse API, forced tool use, document and image blocks, inference profiles, prompt caching, batch inference, Titan embeddings
2️⃣ **A bitemporal data layer**: entities, an arrivals ledger, and a link table with valid time and transaction time
3️⃣ **[SQLite FTS5](https://www.sqlite.org/fts5.html)** and reciprocal rank fusion: hybrid search that respects identifiers
4️⃣ **[MCP](https://modelcontextprotocol.io/)**: search and memory tools for agents, over stdio and streamable HTTP
5️⃣ **AWS around it**: S3, SQS, IAM, Iceberg, and what the production shape looks like

<br>

As always, please remember the rules:

**🤖 If you see a 👾, it means I found something particularly cool or learned something new.**
**🤖 If you see a ✨, it means things that are so cool that they need a lil glitter around them.**
**🤖 If these notes look cool to you, it's your ✦moral duty✦ to read the original resources.**
**🤖 Just another blog, but not your usual blog: they're living notes that I change as I fancy.**

<br>

---

# 🦑 Agentic Data Layer TL;DR

<br>

#### ✨ *Treat the LLM as a parser with a schema, not as a chatbot: force a tool call, slice every file to fit the model's limits, split and retry when the answer is cut off, and never trust a page number you did not check. Resolve what comes out to stable entities, and store every fact as an append-only link with two clocks (when it was true, and when you learned it) plus its evidence. Derive facts by projection (derive, diff, apply), so reprocessing, deletions and out-of-order arrivals are all the same operation. Then give agents four tools: find, walk, timeline, evidence.* ✨

<br>

| Layer | What it does | In the PoC | In production |
| :--- | :--- | :--- | :--- |
| **Landing** | keep originals, immutable | S3 or disk, keyed by SHA-256 | S3 event → SQS → workers, with a DLQ |
| **Chunking** | fit files to the model | per file type, within Converse limits | parse by bytes, `doc_id:ord` chunk ids |
| **Extraction** | bytes → typed records | Bedrock Converse, forced tool, temperature 0 | on-demand + batch inference for backfills |
| **Resolution** | records → entities | normalized keys for parts, orgs, assemblies | registries + review queue |
| **Facts** | entities → dated links | bitemporal link table + arrivals ledger | Iceberg tables, same schema |
| **Retrieval** | find things | exact + BM25 + cosine, fused by RRF | hybrid index (OpenSearch) |
| **Agents** | reason over time | MCP: search, walk, timeline, evidence | MCP behind a data API (privacy boundary) |

<br>

---

## 🦑 Why a Data Layer, and Not "Just RAG" or "Just Memory"

<br>

> Every organization runs on two kinds of data. **Structured** data lives in systems with schemas (ERP, inventory, billing), and it joins beautifully. **Unstructured** data lives in documents: bills of materials, change orders, datasheets, quotes, inspection reports, emails with attachments. It is where most of the *why* and *when* actually lives, and it joins with nothing.

<br>

- When people first point agents at documents, they usually reach for one of two things:

- **Retrieval (RAG)**: chunk, embed, top-k. Great for "find me text about X". Useless for "what was true on date D", because chunks have no identity, no time, and no relationship to the things they describe. Similarity is not a join.
- **Agent memory**: a store the agent writes to (facts, preferences, summaries of past conversations). Great for personalization. Dangerous as a system of record, because the agent is now the author of the truth it later reads.
- A **data layer** is the thing in between, and it should exist *before* memory:

<br>

> 💡 ***A data layer** is a shared, rebuildable model of an organization's facts, extracted from its source systems and documents, where every fact is about identified entities, carries the interval in which it was true, records when the system learned it, and points to the evidence it came from.*

<br>

- Four properties fall out of that definition, and the rest of this post is about implementing each of them well:

1️⃣ **Structure**: facts are typed records and typed relations, not paragraphs.
2️⃣ **Identity**: everything a fact mentions resolves to a stable entity id.
3️⃣ **Provenance**: every fact points to a document, a page, a verbatim snippet, and the processing run (model and prompt version) that wrote it.
4️⃣ **Time**: two clocks per fact, and changes are recorded as new rows, never as overwrites.

<br>

- And six design principles that I'd defend in any architecture review:

1️⃣ **Originals are immutable; everything else is derived.** Raw files are kept forever. Parts, passages, entities and links can all be rebuilt from them with a new prompt or a new model.
2️⃣ **Facts are append-only.** The only in-place update allowed is stamping `retracted_at`. A correction is a retraction plus a new row.
3️⃣ **Derivations are projections.** Each derived table is a pure function of its inputs, applied by *derive → diff → apply*. That makes reprocessing idempotent and turns deletions and out-of-order arrivals into non-events.
4️⃣ **Every fact carries its evidence.** If you can't show the page, you can't make the claim.
5️⃣ **Identity is resolved once, at write time**, into normalized keys, not guessed at query time by an LLM.
6️⃣ **Agents read through tools, not tables.** A small, task-shaped tool surface is part of the data layer's contract.

<br>

---

## 🦑 Architecture

<br>

![](/blog/assets/adl_pipeline.webp)

<br>

- The repository is small on purpose, one module per concern:

| Module | Responsibility |
| :--- | :--- |
| `loaders.py` | per-file-type chunking within Bedrock's request limits |
| `bedrock.py` | Converse extraction with a forced tool, Titan embeddings, an offline stub |
| `pipeline.py` | upload → storage → chunks → Bedrock → merge → index → data layer |
| `db.py` | documents, parts, passages, FTS5 indexes |
| `layer.py` | entities, arrivals, bitemporal links, `walk` / `timeline` / `evidence` |
| `search.py` | exact + BM25 + semantic retrieval, fused with reciprocal rank fusion |
| `mcp_server.py` | the agent-facing tools, over stdio or streamable HTTP |

<br>

- A few decisions shape everything downstream:

1️⃣ 👾 **Content-addressed documents.** A document's identity is the SHA-256 of its bytes. Uploading the same file twice returns the existing document at zero cost, which matters a lot once each document costs real money in model calls.
2️⃣ **One writer, many readers.** The ingestion side writes; the MCP server only reads. SQLite in WAL mode lets both share one file, and swapping it for Postgres touches only `db.py` and `layer.py`.
3️⃣ **Failures are data.** If Bedrock throws `AccessDeniedException` because model access was never enabled, the document is marked `failed` with that message. A log line nobody reads is not error handling.

<br>

---

## 🦑 Ingestion

<br>

- A model only accepts so much per request, so the first real design problem is **chunking by file type, within Bedrock's limits**.
- Every chunk carries the Converse content blocks the model will see, the plain text it covers, its page range, and a way to split itself in half:

```python
@dataclass
class Chunk:
    label: str          # "pages 1-8", "Sheet1 rows 2-151", "image"
    blocks: list[dict]  # Converse content blocks: document, image or text
    text: str           # what the chunk covers, for grounding and fallbacks
    first_page: int | None = None
    last_page: int | None = None
    split: Callable[[], list["Chunk"]] | None = None  # two halves, for truncation recovery
```

<br>

| File type | What Bedrock receives | Why |
| :--- | :--- | :--- |
| **PDF** | 8-page slices as native `document` blocks, rebuilt with `pypdf` | the model sees layout and tables, not just extracted text |
| **Scanned pages** | each page with no text layer is also rendered to a JPEG `image` block | a scan has nothing to extract; the model has to *look* |
| **Images** | an `image` block, re-encoded under 3.75 MB and 8,000 px | Converse's per-image limits |
| **XLSX / CSV / TSV** | 150-row slices as CSV text, **header repeated on every slice** | a row without its header is a row of mysteries |
| **DOCX / TXT / MD / HTML** | ~24k-character slices on line boundaries; DOCX tables kept as rows | reading order is preserved |

<br>

> The PDF slicer is a good example of defensive design: attach the slice as a real PDF when it fits, fall back to page-labeled text when it doesn't, and add page images for anything that looks scanned.

<br>

```python
def _pdf_chunk(data: bytes, page_texts: dict[int, str], first: int, last: int) -> Chunk:
    writer = PdfWriter()
    for i in range(first - 1, last):
        writer.add_page(PdfReader(io.BytesIO(data)).pages[i])
    buf = io.BytesIO(); writer.write(buf); pdf_bytes = buf.getvalue()
    label = f"pages {first}-{last}"

    blocks = []
    if len(pdf_bytes) <= MAX_DOC_BYTES:          # 4.5 MB per document block
        blocks.append({"document": {"format": "pdf", "name": _doc_name(label), "source": {"bytes": pdf_bytes}}})
    else:                                         # too big: send the text, page by page
        blocks.append({"text": "\n\n".join(f"=== Page {p} ===\n{page_texts[p]}" for p in range(first, last + 1))})
    for p in range(first, last + 1):              # scans have no text layer: let the model look
        if len(page_texts.get(p, "")) < SCANNED_PAGE_MIN_CHARS and (img := _render_pdf_page(data, p)):
            blocks += [{"text": f"Image of page {p} (scanned, no text layer):"},
                       {"image": {"format": "jpeg", "source": {"bytes": img}}}]

    def split() -> list[Chunk]:
        mid = (first + last) // 2
        return [] if last <= first else [_pdf_chunk(data, page_texts, first, mid), _pdf_chunk(data, page_texts, mid + 1, last)]

    return Chunk(label, blocks, text, first, last, split)
```

<br>

- 👾 **Converse document names have rules.** A document block's `name` only allows letters, digits, single spaces, hyphens, parentheses and brackets, so `Q3 BOM (final)_v2.pdf` is rejected as is. I name blocks after the slice (`pages 1-8`) and put the real filename in the prompt.
- **Text is indexed too.** Each page (or ~1 KB of prose, or 20 spreadsheet rows) also becomes a *passage* in a full-text index, so agents can still find context the extractor didn't turn into a record.
- **Two text extractions, two jobs.** Plain text feeds passages and page grounding; layout-preserving text (`extraction_mode="layout"`, which keeps table columns apart) is what the model gets when a slice is too large to attach as a PDF.

<br>

---

## 🦑 Bedrock

<br>

### Converse, inference profiles, and IAM

<br>

- Bedrock offers two ways to call a model. `InvokeModel` takes each provider's native request body; **`Converse`** takes one message format for every model that supports it, with first-class content blocks for text, documents, and images, a uniform `toolConfig`, and a uniform `stopReason`.
- Extraction uses Converse; embeddings use `InvokeModel`, because Titan's API isn't conversational.
- The pipeline is **model-agnostic**: any Bedrock text model that supports tool use works, and you choose it with one setting (`ADL_MODEL_ID`).
- I recommend a **cross-region inference profile** ID (the ones prefixed `us.`, `eu.`, or `apac.`) over a regional model ID. Profiles route each request to a region in the geography with capacity, so a fan-out of many calls throttles less.
- The catch is IAM: you need permission on the profile *and* on the foundation models it can route to. The PoC's policy allows any model, and you should scope it to the exact ARNs you enable:

```json
{
  "Effect": "Allow",
  "Action": ["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
  "Resource": [
    "arn:aws:bedrock:*::foundation-model/*",
    "arn:aws:bedrock:*:*:inference-profile/*",
    "arn:aws:bedrock:*::foundation-model/amazon.titan-embed-text-v2:0"
  ]
}
```

<br>

### Structured output by forcing a tool call

<br>

- I define one tool, `record_parts`, whose input schema *is* the output I want, and set `toolChoice` to that tool.
- The answer arrives as arguments that validate against the schema, not as prose with JSON somewhere inside it.
- The schema asks for two levels of facts. Per part: numbers, names, manufacturer, quantity, specs, and evidence. Per document: what it is about, when its facts take effect, and whether it is a *complete* parts list.
- Those three document-level fields are what make the data layer possible.

```python
EXTRACTION_SCHEMA = {
    "type": "object",
    "properties": {
        "document_type": {"type": "string"},
        "summary": {"type": "string"},
        "subject": {"type": ["string", "null"], "description": "Code of the assembly/product/kit/system the document is about."},
        "effective_date": {"type": ["string", "null"], "description": "YYYY-MM-DD the document's facts take effect."},
        "is_parts_list": {"type": "boolean", "description": "True if this is the complete parts list of the subject as of effective_date."},
        "parts": {"type": "array", "items": {"type": "object", "required": ["name"], "properties": {
            "part_number": {"type": ["string", "null"]},
            "name": {"type": "string"},
            "manufacturer": {"type": ["string", "null"]},
            "manufacturer_part_number": {"type": ["string", "null"]},
            "quantity": {"type": ["number", "null"]},
            "unit": {"type": ["string", "null"]},
            "attributes": {"type": "object", "additionalProperties": {"type": "string"}},
            "page": {"type": ["integer", "null"]},
            "evidence": {"type": ["string", "null"]},
        }}},
    },
    "required": ["parts"],
}

resp = client.converse(
    modelId=MODEL_ID,              # any Bedrock text model or inference profile with tool use
    system=[{"text": SYSTEM_PROMPT}],
    messages=[{"role": "user", "content": [*chunk.blocks, {"text": prompt}]}],
    toolConfig={
        "tools": [{"toolSpec": {"name": "record_parts", "description": "Record the parts found in the content.",
                                "inputSchema": {"json": EXTRACTION_SCHEMA}}}],
        "toolChoice": {"tool": {"name": "record_parts"}},
    },
    inferenceConfig={"maxTokens": 16000, "temperature": 0},
)
```

<br>

- The system prompt is short and opinionated, and each rule exists because of a failure I'd rather prevent than repair:

- record *every* part in reading order, and never skip table rows (models love to summarize long tables);
- copy part numbers exactly as written, dashes and case included (normalization is my job, not the model's);
- the document's own item number goes in `part_number`, a vendor's number in `manufacturer_part_number`;
- `effective_date` is the date the facts take effect, and **never a guess**;
- `is_parts_list` is true only for complete lists (a BOM, a kit list, a change order restating the full list), because *a part missing from it has been removed*. Reports, quotes and invoices are not parts lists.

<br>

> 💡 *Why temperature 0? Extraction is not a creative task. Same bytes, same prompt, same model should give the same records, so that reprocessing a document is a diff you can reason about.*

<br>

### Never trust the model's output types

<br>

- Forced tool use guarantees the *shape*, not the *values*.
- Every field is coerced and validated on the way in, and dates are the most important case, because a wrong date silently corrupts every query through time:

```python
def parse_date(v: Any) -> str | None:
    """Only a real calendar date survives; the model must not be able to smuggle in '2025-13-45' or 'Q3'."""
    s = _as_str(v)
    if not s:
        return None
    try:
        return date.fromisoformat(s[:10]).isoformat()
    except ValueError:
        return None
```

- A page outside the chunk's range is dropped rather than guessed.

<br>

### Truncation is a signal, not an error

<br>

- A dense 8-page BOM can easily produce more output than `maxTokens` allows.
- Converse then returns `stopReason: "max_tokens"`, with the tool call missing or cut off mid-JSON.
- Most pipelines silently keep whatever came back.
- This one **splits the chunk in half and retries both halves**, recursively, and grows the progress total so the dashboard stays honest:

```python
def _extract_chunk(self, chunk: Chunk, filename: str, progress: _Progress) -> list[ChunkResult]:
    result = self.extractor.extract(chunk, filename=filename)
    if result.truncated and chunk.split:
        halves = chunk.split()
        if halves:  # the answer was cut off: retry as two smaller chunks
            progress.add(len(halves) - 1)
            return [r for h in halves for r in self._extract_chunk(h, filename, progress)]
    progress.tick()
    return [result]
```

- If a single page still overflows (it happens with enormous drawing schedules), the document is marked done *with a warning* that says how many chunks hit the limit, instead of pretending to be complete.

<br>

### Merging chunk results into document facts

<br>

- A long BOM is read in several slices, and only the first one usually sees the title block.
- So document-level facts are merged with explicit rules rather than "take the first":

```python
subjects = Counter(r.subject for r in flat if r.subject)
subject = subjects.most_common(1)[0][0] if subjects else None              # the subject most chunks agree on
effective_date = next((r.effective_date for r in flat if r.effective_date), None)  # the first stated date
is_parts_list = bool(subject) and any(r.is_parts_list for r in flat)      # any chunk that saw the header
```

<br>

### Grounding: never trust a page number

<br>

- The model reports a `page` for every part, and it is usually right.
- "Usually" is not good enough for a citation.
- After extraction, every page is **re-checked against the PDF's own text layer**: normalize the part number, look for it in the normalized text of each page, and move the part to the page where it actually appears.

```python
def attribute_pages(parts: list[Part], page_texts: dict[int, str]) -> None:
    norm_pages = {p: normalize_code(t) for p, t in page_texts.items()}
    for part in parts:
        needles = [n for n in (normalize_code(part.part_number), normalize_code(part.manufacturer_part_number)) if len(n) >= 3]
        if not needles or (part.page and any(n in norm_pages.get(part.page, "") for n in needles)):
            continue
        hits = [p for p, t in norm_pages.items() if any(n in t for n in needles)]
        if hits:
            part.page = min(hits, key=lambda p: abs(p - (part.page or p)))
```

<br>

### Throughput, throttling and retries

<br>

- Three chunks of a document run concurrently, and two documents at a time: gentle enough for default quotas.
- The boto3 client uses **adaptive retries**, which add client-side rate limiting on top of exponential backoff when Bedrock returns `ThrottlingException`:

```python
client = boto3.client(
    "bedrock-runtime",
    config=Config(retries={"max_attempts": 10, "mode": "adaptive"}, read_timeout=600),
)
```

- Long answers need a long `read_timeout`: a 16k-token tool call is not instant.

<br>

### Prompt caching

<br>

- Every extraction call repeats the same system prompt and tool schema.
- Converse supports **[prompt caching](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html)** through `cachePoint` blocks placed after the static parts of a request (in `system`, at the end of `tools`, or in `messages`), and cached input is billed at a fraction of normal input.
- For a pipeline that sends the same preamble thousands of times, two markers are nearly free money:

```python
system=[{"text": SYSTEM_PROMPT}, {"cachePoint": {"type": "default"}}],
toolConfig={"tools": [{"toolSpec": RECORD_PARTS}, {"cachePoint": {"type": "default"}}],
            "toolChoice": {"tool": {"name": "record_parts"}}},
```

- The cache only pays off above a model-specific minimum prefix length, so it becomes worth it once the prompt grows few-shot examples.
- The response's `usage` reports cache reads and writes, which is how you verify it is actually working.

<br>

### Embeddings

<br>

- With `ADL_EMBEDDINGS=1`, each part's text (number, name, description, manufacturer, specs) is embedded with **[Titan Text Embeddings V2](https://docs.aws.amazon.com/bedrock/latest/userguide/titan-embedding-models.html)** at 512 dimensions, normalized, so a dot product is a cosine:

```python
body = json.dumps({"inputText": text[:8000], "dimensions": 512, "normalize": True})
resp = client.invoke_model(modelId="amazon.titan-embed-text-v2:0", body=body,
                           contentType="application/json", accept="application/json")
vector = json.loads(resp["body"].read())["embedding"]
```

- This catches queries like *"heat sensor"* finding an `NTC thermistor 10 kOhm`.
- It is off by default, because for identifiers the exact and lexical matchers do most of the work, and every embedding is another call.

<br>

### Batch inference and the cost of a million documents

<br>

- Back-of-the-envelope for one structured record per document, with a small, fast text model priced around $1 / $5 per million input / output tokens (check current Bedrock pricing for the one you pick), and about 5k tokens in and 600 out per document:

- 5,000 × $1/M + 600 × $5/M ≈ **$0.008 per document**, so **≈ $8k per million documents** on demand;
- **[Bedrock batch inference](https://docs.aws.amazon.com/bedrock/latest/userguide/batch-inference.html)** runs the same work asynchronously at half the on-demand price: **≈ $4k per million**.

- A batch job reads JSONL records from S3, each holding the chosen model's **native** request body (not the Converse shape, so the exact fields depend on the model family), and writes results back to S3:

```python
# one line per document chunk, in s3://bucket/batch/2026-12-12/input.jsonl
{"recordId": "4e00a235bf70:pages-1-8", "modelInput": {
    # the model family's native body: the same system prompt, the record_parts tool and its
    # EXTRACTION_SCHEMA, the forced tool choice, temperature 0, and the chunk's content
}}

bedrock = boto3.client("bedrock")
bedrock.create_model_invocation_job(
    jobName="adl-backfill-2026-12-12",
    modelId=BATCH_MODEL_ID,   # a model (or inference profile) enabled for batch inference in your region
    roleArn=BATCH_ROLE_ARN,
    inputDataConfig={"s3InputDataConfig": {"s3Uri": "s3://bucket/batch/2026-12-12/"}},
    outputDataConfig={"s3OutputDataConfig": {"s3Uri": "s3://bucket/batch-out/2026-12-12/"}},
)
```

- Every prompt or model change that forces a re-run costs that again, which is why each processing run is recorded in the **arrivals ledger** with its `model_id` and `PROMPT_VERSION`: you can always find exactly which facts are stale.

<br>

| How to run the model calls | Good for |
| :--- | :--- |
| In-process, 10–20 calls in flight, writing results as they arrive | new uploads, up to tens of thousands of documents |
| Bedrock batch inference, one job per load day | backfills and re-runs after a prompt change; half price |
| SQS workers outside the orchestrator | results within seconds of upload; more infrastructure |

<br>

---

## 🦑 The Data Layer

<br>

- Extraction gives us records *per document*.
- The data layer turns them into facts *about the world*, which is a different thing: a fact can be asserted by several documents, contradicted by a later one, or stop being true without anyone deleting anything.

<br>

### The schema

<br>

- Three tables, on top of `documents`, `parts` and `passages`:

```sql
CREATE TABLE entities (
    id INTEGER PRIMARY KEY,
    kind TEXT NOT NULL,              -- assembly | part | org | document
    key TEXT NOT NULL,               -- normalized identity: 'cel2170050k', 'kestrelenergy'
    name TEXT NOT NULL,              -- how people write it
    created_at REAL NOT NULL,
    UNIQUE (kind, key)
);

CREATE TABLE arrivals (              -- the episode log: one row per processing run, never deleted
    id INTEGER PRIMARY KEY,
    document_id TEXT NOT NULL,
    kind TEXT NOT NULL,              -- processed | forgotten
    model_id TEXT,
    prompt_version TEXT,
    received_at REAL NOT NULL
);

CREATE TABLE links (
    id INTEGER PRIMARY KEY,
    src INTEGER NOT NULL REFERENCES entities(id),
    rel TEXT NOT NULL,               -- uses | about | mentions | made_by
    dst INTEGER NOT NULL REFERENCES entities(id),
    props TEXT NOT NULL DEFAULT '{}',
    valid_from TEXT NOT NULL,        -- valid time, [from, to)
    valid_to TEXT,
    recorded_at REAL NOT NULL,       -- transaction time, [recorded, retracted)
    retracted_at REAL,
    document_id TEXT, part_id INTEGER, page INTEGER, evidence TEXT,   -- provenance
    arrival_id INTEGER REFERENCES arrivals(id),
    method TEXT NOT NULL DEFAULT 'model'   -- model | rule | person
);
CREATE INDEX links_src ON links(src, rel) WHERE retracted_at IS NULL;
CREATE INDEX links_dst ON links(dst, rel) WHERE retracted_at IS NULL;
```

<br>

- The relations in the PoC:

| Relation | Meaning | Derived from |
| :--- | :--- | :--- |
| `document -about-> assembly` | the document is about this subject | the document's `subject` |
| `document -mentions-> part` | the document names this part (with quantity and page) | each extracted part |
| `part -made_by-> org` | this part is made by this organization (with its MPN) | each part's manufacturer |
| `assembly -uses-> part` | this part was installed in this assembly, in this quantity | the **sequence** of the assembly's parts lists |

<br>

- The partial indexes on `retracted_at IS NULL` matter: almost every query reads only the current beliefs, and those indexes stay small no matter how much history accumulates.

<br>

### Two clocks

<br>

- How to read the figure: every fact is a rectangle, with **valid time** across (when it was true in the world) and **transaction time** up (when we believed it).
- A query is a point, and the facts it sees are the rectangles under it.
- The dashed rectangle is the old belief: from January 2024 until 14 January 2025, the system thought BP-7 used the Voltaris cells, with no end date.
- When ECO-23 was processed on 14 January 2025, that row was retracted, and two rows took its place: Voltaris until 2025-01-12, and Kestrel Energy from 2025-01-12 on.
- The yellow dot asks *"what was in BP-7 on 2025-02-14?"* with today's knowledge, and gets Kestrel Energy.
- The pink dot asks the same question with `known_at=2025-01-13`, before the change order was processed, and gets Voltaris: exactly what an agent would have answered that day.

<br>

![](/blog/assets/adl_two_clocks.webp)

<br>

- A **[bitemporal](https://en.wikipedia.org/wiki/Bitemporal_modeling)** fact has two intervals: **valid time** `[valid_from, valid_to)`, when the fact was true *in the world* (dates, taken from the documents), and **transaction time** `[recorded_at, retracted_at)`, when *this system* believed it (timestamps, taken from the clock).
- With both, an agent can ask two different questions and get two different, correct answers: *"what was installed on 14 February 2025?"* (valid time) and *"what did we think was installed on that date, before the change order was processed?"* (valid time *and* transaction time).
- The second one is what audits, incident reviews, and "why did the agent say that last week?" are made of.
- The rule that keeps this honest: **rows are never updated, only retracted.**
- When the change order arrives, the old open-ended row for the Voltaris cells is retracted, and two rows are recorded in its place: the Voltaris cells with `valid_to = 2025-01-12`, and the Kestrel Energy cells from that date.
- The old belief is still there, queryable at any `known_at` before the retraction.

<br>

### Entity resolution

<br>

- Facts are only as good as their identities.
- Resolution happens once, at write time, with deterministic normalizers:

```python
def part_key(part_number: str | None, mpn: str | None, name: str) -> str:
    """A part is identified by its own number, else the manufacturer's, else its name."""
    for code in (part_number, mpn):
        if code and len(normalize_code(code)) >= 3:
            return normalize_code(code)          # "CEL-21700-50K" -> "cel2170050k"
    return "name:" + re.sub(r"[^a-z0-9]+", " ", name.lower()).strip()


def org_key(name: str) -> str:
    """'Halden Metals GmbH & Co. KG' and 'HALDEN METALS' resolve to the same organization."""
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    ascii_name = _ORG_SUFFIXES.sub(" ", ascii_name.replace("&", " "))   # inc, ltd, gmbh, co, kg...
    return re.sub(r"[^a-z0-9]+", "", ascii_name) or normalize_code(name)


def resolve(c, kind: str, key: str, name: str, now: float) -> int:
    row = c.execute("SELECT id FROM entities WHERE kind=? AND key=?", (kind, key)).fetchone()
    if row:
        return row["id"]
    return c.execute("INSERT INTO entities (kind, key, name, created_at) VALUES (?,?,?,?)",
                     (kind, key, name, now)).lastrowid
```

<br>

> 💡 *Deterministic keys are the right first step, not the last one. In production, resolution grows a registry (canonical ids with aliases), an LLM-assisted candidate generator for fuzzy matches, and a human review queue for anything below a confidence threshold. A person's decision is recorded as a link with `method = 'person'`, so it outranks and survives every model re-run.*

<br>

### Projection: derive, diff, apply

<br>

- Every derived fact in the data layer is maintained by the same three-step move:

1️⃣ **Derive**: compute the facts that *should* be live.
2️⃣ **Diff**: compare them with the facts that *are* live.
3️⃣ **Apply**: retract the difference and record the new ones.

<br>

- Rows that already say exactly the same thing are left alone, so running it twice is a no-op:

```python
def _reconcile(c, live: list[Row], desired: Iterable[Fact], now: float, arrival_id: int) -> tuple[int, int]:
    """Make the live rows equal `desired`: retract what is no longer said, record what is new."""
    want = {f.identity: f for f in desired}
    have = {(r["src"], r["rel"], r["dst"], r["valid_from"], r["valid_to"], r["props"], r["document_id"]): r["id"]
            for r in live}
    retract = [have[k] for k in have.keys() - want.keys()]
    c.executemany("UPDATE links SET retracted_at=? WHERE id=?", [(now, i) for i in retract])
    for k in want.keys() - have.keys():
        _insert(c, want[k], now, arrival_id)
    return len(want.keys() - have.keys()), len(retract)
```

<br>

- Projecting one processed document is then short:

1️⃣ It records an arrival.
2️⃣ It builds the facts the document asserts on its own (`about`, `mentions`, `made_by`).
3️⃣ It reconciles them against what that document asserted before.
4️⃣ It re-derives the parts lists of every subject it touches.

<br>

```python
def apply_document(store: Store, doc_id: str, *, now: float | None = None) -> dict[str, int]:
    """Project one processed document into the link table. Idempotent per document."""
    now = now or time.time()
    with store._write_lock, store.connect() as c:
        doc = c.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
        arrival = c.execute(
            "INSERT INTO arrivals (document_id, kind, model_id, prompt_version, received_at) VALUES (?, 'processed', ?, ?, ?)",
            (doc_id, doc["model_id"], doc["prompt_version"], now)).lastrowid
        t = _effective(doc)                       # effective date, else the arrival day
        d = resolve(c, "document", doc_id, doc["filename"], now)
        subject = resolve(c, "assembly", doc["subject_key"], doc["subject"], now) if doc["subject_key"] else None

        facts = [Fact(d, "about", subject, t, document_id=doc_id, evidence=doc["summary"])] if subject else []
        for p in c.execute("SELECT * FROM parts WHERE document_id=?", (doc_id,)):
            key = part_key(p["part_number"], p["manufacturer_part_number"], p["name"])
            if subject and key == doc["subject_key"]:
                continue                          # an assembly is not a part of itself
            pe = resolve(c, "part", key, p["part_number"] or p["manufacturer_part_number"] or p["name"], now)
            ev = dict(document_id=doc_id, part_id=p["id"], page=p["page"], evidence=p["evidence"])
            facts.append(Fact(d, "mentions", pe, t, **ev))
            if p["manufacturer"]:
                org = resolve(c, "org", org_key(p["manufacturer"]), p["manufacturer"], now)
                facts.append(Fact(pe, "made_by", org, t, props=json.dumps({"mpn": p["manufacturer_part_number"]}), **ev))

        live = c.execute("SELECT * FROM links WHERE document_id=? AND rel IN ('about','mentions','made_by') "
                         "AND retracted_at IS NULL", (doc_id,)).fetchall()
        added, retracted = _reconcile(c, live, facts, now, arrival)
        for s in {subject} | {r["dst"] for r in live if r["rel"] == "about"} - {None}:
            rebuild_uses(c, s, now, arrival)      # parts lists of every subject this document touches
```

<br>

### Parts lists as snapshots

<br>

- The `uses` relation is the most interesting derivation, because no single document asserts it alone.
- A bill of materials says *"as of this date, these are all the parts"*, which means:

1️⃣ A part on the list is used from that date.
2️⃣ A part that disappears from the next list stopped being used on the next list's date.
3️⃣ A changed quantity closes one interval and opens another.

<br>

- So `uses` is rebuilt per assembly from **all** of its parts lists, ordered by effective date, and then reconciled:

```python
def rebuild_uses(c, subject: int, now: float, arrival_id: int) -> tuple[int, int]:
    key = c.execute("SELECT key FROM entities WHERE id=?", (subject,)).fetchone()["key"]
    snapshots = c.execute(
        "SELECT * FROM documents WHERE subject_key=? AND is_parts_list=1 AND status='done'"
        " ORDER BY COALESCE(effective_date, date(created_at, 'unixepoch')), created_at", (key,)).fetchall()

    open_: dict[int, Fact] = {}        # part entity -> interval still open
    desired: list[Fact] = []
    for doc in snapshots:
        t = _effective(doc)
        current = {part: fact for part, fact in parts_on(c, doc, subject, t)}   # this list's parts, as Facts
        for part, f in list(open_.items()):
            if part not in current or current[part].props != f.props:   # removed, or quantity changed
                if f.valid_from < t:
                    desired.append(replace(f, valid_to=t))
                del open_[part]
        for part, f in current.items():
            open_.setdefault(part, f)  # unchanged parts keep their original start and evidence
    desired.extend(open_.values())

    live = c.execute("SELECT * FROM links WHERE src=? AND rel='uses' AND retracted_at IS NULL", (subject,)).fetchall()
    return _reconcile(c, live, desired, now, arrival_id)
```

<br>

- This one function quietly handles a lot of real-world mess, and every case below has a test:

1️⃣ **In-order arrivals**: rev A, then the change order: the Voltaris interval closes on 2025-01-12 and the Kestrel Energy one opens.
2️⃣ **Out-of-order arrivals**: the change order arrives first, rev A a week later. The snapshots are sorted by *effective* date, so the history comes out identical.
3️⃣ **Reprocessing** with a new prompt: the projection is recomputed; rows that didn't change are left alone, and only the differences are retracted and recorded.
4️⃣ **Deletion**: deleting the change order retracts what it said *from now on* (rev A becomes the latest list again), while a query at an earlier `known_at` still shows the Kestrel Energy cells.
5️⃣ **Unchanged parts** keep a single interval from their first list, with that list as evidence, instead of being restarted by every revision.

<br>

> 💡 *This is the same shape as a slowly changing dimension (type 2) in a warehouse, with one important difference: SCD2 usually overwrites the end date of the previous row. Here, even that end date is a new row, so transaction time survives.*

<br>

### The memory tools

<br>

- Three read operations sit on top of the table, and they become the agent's memory tools:

- `walk(entity, as_of, known_at)`: every fact about an entity that was true on `as_of`, as known at `known_at`;
- `timeline(entity)`: every fact starting and ending, in order;
- `evidence(link)`: the part row, the page text, and the arrival (model and prompt version) behind a fact.

- `walk` is a single query, and it reads like the definition of bitemporality:

```sql
SELECT l.*, s.name AS src_name, d.name AS dst_name, doc.filename
FROM links l
JOIN entities s ON s.id = l.src
JOIN entities d ON d.id = l.dst
LEFT JOIN documents doc ON doc.id = l.document_id
WHERE (l.src = :entity OR l.dst = :entity)
  AND l.valid_from <= :as_of AND (l.valid_to IS NULL OR l.valid_to > :as_of)          -- valid time
  AND l.recorded_at <= :known_at AND (l.retracted_at IS NULL OR l.retracted_at > :known_at)  -- transaction time
ORDER BY l.rel, l.valid_from;
```

<br>

- Here is the headline question, answered end to end through MCP by the demo client (`make demo-offline`, trimmed):

```
--- Whose cells were inside BP-7 when the incident report arrived? ---
  2024-01-08  starts battery-bp7-bom.pdf -about-> BP-7
  2024-01-08  starts BP-7 -uses-> CEL-21700-50V
  2024-01-08  starts BP-7 -uses-> THM-NTC-10K
  2025-01-12  ends   BP-7 -uses-> CEL-21700-50V
  2025-01-12  ends   BP-7 -uses-> THM-NTC-10K
  2025-01-12  starts battery-bp7-eco23.pdf -about-> BP-7
  2025-01-12  starts BP-7 -uses-> CEL-21700-50K
  2025-01-12  starts BP-7 -uses-> THM-NTC-10K
  2025-02-14  starts incident-report-ir88.txt -about-> BP-7

  On 2025-02-14: CEL-21700-50K (x16.0), made by Kestrel Energy
  evidence: battery-bp7-eco23.pdf p.1: 1 | CEL-21700-50K | Li-ion cell 21700, 5.0 Ah, NMC | Kestrel Energy | KE-2170-50 | 16
  recorded 2026-12-13T00:46:25+00:00 by model stub, prompt 2026-12-12.2
```

<br>

- Two details are worth pausing on:

1️⃣ The thermistor's interval *ends and restarts* on the same day, because the change order raised the count from 6 to 8: a naive "latest document wins" store would have erased the fact that the pack ran for a year with six sensors.
2️⃣ The incident report itself mentions `BMS-16S-V3` and a thermal limit that "had not been updated after the cell change". The data layer can show that the battery management board was *unchanged* across the two revisions while the cells beneath it were not, which is precisely the kind of evidence an investigation needs, and precisely what a pile of retrieved chunks cannot show.

<br>

![](/blog/assets/adl_memory.webp)

<br>

---

## 🦑 Search That Respects Identifiers

<br>

- Semantic search alone is terrible at identifiers: `CEL-21700-50V` and `CEL-21700-50K` are nearly identical embeddings and cells from two different suppliers, which is exactly the difference an incident investigation hinges on.
- Search therefore runs three rankers and fuses them:

1️⃣ **Exact part number**: normalize the query and both number columns (lowercase, no punctuation or spaces) and compare. Weighted 10×.
2️⃣ **BM25 over FTS5**: every word becomes a quoted prefix term (which also makes arbitrary user input safe to pass to `MATCH`), and code-like tokens are matched, punctuation-free, against a dedicated `numbers` column. Column weights favor part numbers over descriptions.
3️⃣ **Cosine similarity** over the embeddings, when enabled.

<br>

```python
def fts_query(query: str) -> str | None:
    terms = []
    for w in _WORD.findall(query):
        for piece in re.split(r"[\-./]+", w):
            terms.append(f'"{piece.replace(chr(34), "")}"*')
        n = normalize_code(w)                       # "21700-50K" -> "2170050k"
        if len(n) >= 2 and re.search(r"\d", n):
            terms.append(f'numbers:"{n}"*')
    return " OR ".join(dict.fromkeys(terms)) or None

rows = c.execute(
    """SELECT p.*, d.filename FROM parts_fts f
       JOIN parts p ON p.id = f.rowid JOIN documents d ON d.id = p.document_id
       WHERE parts_fts MATCH ?
       ORDER BY bm25(parts_fts, 10.0, 4.0, 1.5, 2.0, 8.0, 1.0, 8.0) LIMIT ?""", (q, limit * 5))
```

<br>

- The three lists are combined with **[reciprocal rank fusion](https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf)**.
- A result scores `weight / (60 + rank)` in every list it appears in, and the scores add up.
- RRF needs no calibration between rankers (BM25 scores and cosines live on different planets).
- Every result keeps a `matched_on` list (`exact part number`, `text`, `semantic`) so an agent knows *why* it got a hit.

<br>

---

## 🦑 MCP: The Agent's Contract

<br>

- The MCP server is the part agents see, so it gets the most care per line of code.
- It exposes nine tools in two groups:

| Tool | What it is for |
| :--- | :--- |
| `search_parts(query, document_id?, limit?)` | the front door: numbers, names, specs, manufacturers |
| `get_part(part_id)` | every field of one extracted part, with its evidence |
| `list_documents()` / `get_document_parts(id, limit?, offset?)` | what exists; a whole parts list, paged with `has_more` |
| `search_document_text(query, …)` | passages, for context that never became a record |
| `find_entities(query)` | resolve a name or code to entity ids |
| `walk(entity_id, as_of?, known_at?, rels?)` | the facts true on a date, as known at a moment |
| `timeline(entity_id, known_at?)` | facts starting and ending, oldest first |
| `get_evidence(link_id)` | the part row, page text, model and prompt version behind a fact |

<br>

- A memory tool is a thin, well-documented wrapper.
- The docstring *is* the prompt the agent reads, so it explains the two clocks in one line each:

```python
@mcp.tool()
def walk(entity_id: int, as_of: str | None = None, known_at: str | None = None,
         rels: list[str] | None = None) -> dict[str, Any]:
    """Every fact about an entity that was true on a date, as the data layer knew it at a moment.

    Args:
        entity_id: from find_entities.
        as_of: valid time, YYYY-MM-DD (default today): "what was true then?"
        known_at: transaction time, YYYY-MM-DD or ISO timestamp (default now): "what did we believe then?"
        rels: only these relations: uses, about, mentions, made_by.
    Each link carries its evidence (document, page, snippet) and its id for get_evidence.
    """
    return layer.walk(store, entity_id, as_of=as_of, known_at=layer.parse_known_at(known_at), rels=rels)
```

<br>

- Design:

1️⃣ **Few, task-shaped tools beat a mirror of your schema.** Each tool answers a question an agent actually has. There are no write tools: the data layer is derived, and an agent "fixing" a fact would be undone by the next projection (corrections belong in a review queue, recorded with `method = 'person'`).
2️⃣ **The server's `instructions` teach the workflow**: resolve an entity, read its timeline to find the date that matters, `walk` as of that date, check `get_evidence` before relying on a link, and always cite document and page.
3️⃣ **Every result is citable**: document, page or locator, snippet, and stable ids.
4️⃣ **Slim payloads.** Empty fields are dropped and long lists are paged. Context is the scarcest resource an agent has, and every field you return competes with the agent's own reasoning.
5️⃣ **Errors are tool errors**: an unknown id comes back with `isError`, so the agent can recover, instead of an empty success.

<br>

- Two transports, same tools:

1️⃣ **stdio** for local MCP clients (desktop assistants, IDEs, agent frameworks), configured with the usual `mcpServers` entry pointing at `.venv/bin/adl-mcp`.
2️⃣ **streamable HTTP** for remote agents.
3️⃣ The HTTP side needs two things done right: DNS-rebinding protection (accept only the `Host` headers you expect, which matters as soon as you bind to `0.0.0.0` behind a load balancer) and authentication.
4️⃣ The PoC ships an optional bearer token, checked in constant time by a tiny ASGI middleware:

<br>

```python
class _BearerAuth:
    """Requires 'Authorization: Bearer <ADL_MCP_TOKEN>' on every HTTP request."""

    def __init__(self, app, token: str):
        self.app, self.expected = app, f"Bearer {token}".encode()

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and not hmac.compare_digest(
                dict(scope.get("headers") or []).get(b"authorization", b""), self.expected):
            await send({"type": "http.response.start", "status": 401,
                        "headers": [(b"content-type", b"text/plain"), (b"www-authenticate", b"Bearer")]})
            await send({"type": "http.response.body", "body": b"unauthorized"})
            return
        await self.app(scope, receive, send)
```

- In production, put it behind TLS and a real identity provider, and scope what each caller can `walk`.

<br>

---

## 🦑 Testing an LLM Pipeline Without Calling the LLM

<br>

- The test suite fakes Bedrock **at the client boundary** and runs everything else for real: loaders on real files, the pipeline, the SQLite schema, the projections, the HTTP API, and the MCP server over stdio.
- The fake answers `converse` the way Bedrock does, including the failure mode that matters most:

```python
class FakeBedrock:
    """Answers Converse like Bedrock does; truncates any request covering more than `max_pages` PDF pages."""

    def converse(self, **req):
        self.calls.append(copy.deepcopy(req))
        first, last = pages_in(req["messages"][0]["content"][-1]["text"])
        if last - first + 1 > self.max_pages:   # cut off mid tool call: no complete toolUse block
            return {"stopReason": "max_tokens", "output": {"message": {"role": "assistant", "content": [{"text": "…"}]}}}
        parts = [p for pg in range(first, last + 1) for p in self.parts_by_page.get(pg, [])]
        return {"stopReason": "tool_use", "output": {"message": {"role": "assistant", "content": [
            {"toolUse": {"toolUseId": "t1", "name": "record_parts", "input": {"parts": parts}}}]}}}
```

<br>

- And the data layer is tested on behavior, not implementation.
- The bitemporal test reads almost like the definition:

```python
def test_two_clocks(pipe, samples):
    ingest(pipe, samples / "battery-bp7-bom.pdf")
    before_eco = time.time()
    ingest(pipe, samples / "battery-bp7-eco23.pdf")
    s, a = pipe.store, bp7(pipe.store)

    assert uses(s, a, "2024-06-01")["CEL-21700-50V"] == 16.0             # valid time
    assert "CEL-21700-50K" in uses(s, a, "2025-02-14")
    believed = uses(s, a, "2025-02-14", known_at=before_eco)            # transaction time
    assert "CEL-21700-50V" in believed and "CEL-21700-50K" not in believed
```

- There is also a heuristic offline extractor, so the whole flow (and `make demo-offline`) runs with no AWS account at all.
- It is much rougher than Bedrock, and it is only there to make the system easy to try.

<br>

---

## 🦑 The Production Shape

<br>

![](/blog/assets/adl_production.webp)

<br>

- A real deployment keeps the same steps, decoupled:

1️⃣ **Edge**: the browser `PUT`s straight to S3 under a dated key (`uploads/2026-12-10/093015-a1b2c3-bom.pdf`), so the app never proxies bytes.
2️⃣ **Queue**: an S3 event notification lands on **SQS**, with a **dead-letter queue** for poison files. Retries become free, and a broken PDF parks itself instead of blocking the line.
3️⃣ **Workers**: an orchestrator (a sensor that drains the queue, or plain SQS consumers) parses and chunks. Partition work by load day or batch, **not per document**: per-document partitions do not survive millions of documents.
4️⃣ **Bronze**: originals in S3, plus raw tables in **[Apache Iceberg](https://iceberg.apache.org/)** (for example on S3 Tables), each load recorded in a ledger. The `arrivals` table *is* that ledger.
5️⃣ **Silver**: **[dbt](https://www.getdbt.com/)** types, conforms and joins, and this is where entity resolution against registries lives.
6️⃣ **Enrich**: Bedrock writes one structured record per document (on demand for new files, batch for backfills).
7️⃣ **Facts**: the link table, with exactly the schema above, as an Iceberg table. Iceberg's own snapshots give you a third, physical clock for free.
8️⃣ **Gold**: marts copied into a serving store (Postgres for rows and the link table's current slice, OpenSearch for hybrid search).
9️⃣ **Data API**: the only door agents use, and the **privacy boundary**: identities leave as HMACs, errors as a class, and raw text only where the caller is allowed to see it.

<br>

:::ps
👾 A war story from building this shape: on Postgres, dbt replaces a model by renaming it away and running `drop ... cascade`, which locks every downstream view. Two dbt threads doing that for models that share a downstream view can **deadlock** each other. The fix I liked best was surgical: read `run_results.json` after the build and retry the step only when the failure is a deadlock (twice, 30 seconds apart), instead of turning concurrency down for everyone.
:::

<br>

> What breaks first at scale is rarely the model call. One serial call per document is months per million documents; writing results only at the end of a run means a crash loses work you already paid for; and no agent can scan a million records, so retrieval must be search and walks, never listing. The thread that ties it all together is **one correlation id from the edge to the citation**: the S3 PUT, the queue message, the run, the arrival, the link, and the agent run that cites it.

<br>

---

## 🦑 Agent Memory on Top

<br>

> With a data layer in place, agent memory becomes a much smaller and safer thing: a **read model** over facts that already have identity, time, and evidence, plus what agents add themselves.

<br>

### Runs become memory

<br>

- The most underrated source of memory is the agent's own work.
- If every agent run, its steps, its verdicts and what it is `waiting_on` are recorded in a **run ledger**, and that ledger flows into the lakehouse like any other source (hourly, through the data API, with identities hashed), memory gets new kinds of links for free:

- a run **is about** an entity (resolved to its opaque id, behind row-level access control);
- a run **cited** a link, which leads to a document and a page;
- a person's **verdict supersedes** a model-extracted fact, recorded with `method = 'person'`;
- a `waiting_on` becomes an event on the entity's timeline.

- Each system stays the authority for its own data; memory only reads it.
- And because ledgers are best-effort, anything built on them should carry a `may_undercount` flag rather than pretend to be exact.

<br>

### Ideas worth borrowing from memory systems

<br>

- You don't need to adopt any memory product to build this, but each system I reviewed in **[A Ride Through AI Agentic Memory](https://marina.nullstar.fun/blog/report_memory.html)** has one idea worth stealing:

| System | Memory model | Time | LoCoMo / LongMemEval † | The idea to reuse |
| :--- | :--- | :--- | :--- | :--- |
| **[Mem0](https://github.com/mem0ai/mem0)** | vector + graph + KV, scoped | basic filters | 92.5 / 94.4 | add / update / delete facts on every arrival |
| **[Zep / Graphiti](https://github.com/getzep/graphiti)** | temporal KG + vectors | validity dates | 94.7 / 90.2 | two-clock edges |
| **[Cognee](https://github.com/topoteretes/cognee)** | graph + vector + relational | validity-aware | BEAM 0.79 | extract → cognify → load as a pipeline |
| **[Letta](https://github.com/letta-ai/letta)** | core + archival tiers | limited | 74.0 (files) | a small entity brief always in context |
| **[LangMem](https://github.com/langchain-ai/langmem)** | managers over a store | limited | 58–60 / — | memory as tools the agent calls |
| **[Hindsight](https://github.com/vectorize-io/hindsight)** | four epistemic networks | evolving facts | — | evidence stored apart from conclusions |
| **[Supermemory](https://github.com/supermemoryai/supermemory)** | vectors, chunks, profiles | benchmarked only | partial | a profile per entity |
| **[Honcho](https://github.com/plastic-labs/honcho)** | peer graphs, summaries | change over time | — | a model per person |
| **[OpenViking](https://github.com/volcengine/OpenViking)** | L0 / L1 / L2 filesystem | events, history | 80–83 | progressive loading: card, then summary, then chunks |

<br>

*† These benchmarks measure conversational memory, not facts about assets or projects, so treat them as a sanity check, not a ranking.*

<br>

- Mapped onto this project: the `arrivals` table is the episode log; `_reconcile` is add / update / supersede; `walk` and `timeline` are memory-as-tools; `get_evidence` keeps evidence apart from conclusions; and the next steps are an **entity brief** (a short, regenerated summary per entity, kept in the agent's context) and **progressive loading** (L0 record, L1 summary, L2 page text).

<br>

> 💡 *A useful control experiment, from **[the bitter lesson for agent memory](https://hatchery.build/blog/the-bitter-lesson-for-agent-memory)**: an agent with plain SQL and full-text search over an immutable log, deferring all compression to query time, matched or beat specialized memory systems. Whatever you build should beat that baseline on your own graded questions, or it is not worth its complexity. (Notice that an append-only link table with good tools is very close to that baseline, which is part of why I like it.)*

<br>

---

## 🦑 Five Ways to Build It, and How to Choose

<br>

- There is no single right stack, so here are the paths I'd compare, with rough one-time costs for 100k documents (fixed monthly costs depend on your environment, so I left them out):

| Path | How data gets in | Stores | Retrieval | Time model | Trade-off |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Postgres-native** | dbt writes link rows; a job embeds new chunks | pgvector, `tsvector`, the link table | GIN full-text, k-NN, recursive SQL | bitemporal columns, hand-built | ≈ $1k + a bigger instance; one database's limits |
| **AWS-native** | the pipeline pushes chunks and edges after each load | S3 Vectors, OpenSearch, Neptune Analytics | hybrid BM25 + k-NN; openCypher | hand-built on edges | ≈ $1k + 2–3 managed services |
| **Temporal KG engine** | each arrival sent as an episode; an LLM extracts | Graphiti on Neo4j, FalkorDB or Kuzu | semantic + keyword + graph walk | bi-temporal edges, built in | ≈ $3k (an LLM call per write) + a graph DB; young libraries |
| **In-house (this PoC)** | arrival → extract → resolve → project | your tables on either of the first two | memory tools: find, walk, timeline, evidence | episodes + two-clock links | $1–3k + infra; the most to build, no lock-in |
| **Managed retrieval** | a Bedrock Knowledge Base syncs an S3 prefix | Bedrock KB on S3 Vectors or OpenSearch | top-k retrieval, optional graph | none | ≈ $1k + a vector store; RAG-shaped, no time |

<br>

- Unit costs behind those numbers: structured records at $0.005–0.009 per document (batch to on-demand), a vision pass at about $0.006 per page, embeddings under $0.0001 per document, LLM fact extraction at about $0.02 per document, and about $0.20 per agent question.

<br>

### Measure every path the same way

<br>

- The only honest way to choose is one **graded question set** (questions with known answers *and* known evidence), run against every path with the same metrics:

- **recall@10** of the right evidence;
- **citation correctness**: does the cited page actually say it?
- **graded answer accuracy**, including temporal questions ("as of", "before the change");
- **p95 latency**;
- **cost and number of tool calls per question**.

<br>

> And before any large run, an **extraction eval**: document-type accuracy, subject and effective-date accuracy, and part recall and precision per document. A million wrong records is an expensive way to find a prompt bug, and with `PROMPT_VERSION` on every arrival you know exactly which records to rebuild once it's fixed.

<br>

### A phased plan

<br>

| Phase | Build | Done when |
| :--- | :--- | :--- |
| **1 · Ingestion** | connectors to where documents already live, a vision pass, legacy formats, batch extraction | ≥ 95% of files parsed; ≤ 15 min p95 from upload to queryable |
| **2 · Links** | the link table; registries and a human review queue for resolution | link precision ≥ 0.9 on a graded set |
| **3 · Agentic search** | hybrid index, walk / timeline / evidence tools, an entity agent | graded accuracy with correct citations, including temporal questions |
| **4 · One layer** | shared glossary, episodes + facts, memory tiers, entity briefs | the same gold tables serve every product and every agent |

<br>

---

## 🦑 Open Questions

<br>

- Not plain RAG, but search plus links: is a **temporal property graph**, a **hypergraph**, or **plain link tables in SQL** the right long-term shape?
- How do you keep walks fast at tens of millions of edges? Partial indexes on current beliefs get you far; materialized "current slice" tables get you further.
- Which facts deserve **snapshot semantics** (like parts lists), which are **events** (like reports), and which are **states that change** (like an owner)? Each needs a different projection.
- How should **confidence** flow through a walk, when a link derived from a scanned page is less certain than one from a spreadsheet?
- Where does the **privacy boundary** sit when an agent's memory of a run references an entity the next user isn't allowed to see?

<br>

---

## 🦑 Running It

<br>

```bash
git clone https://github.com/future-ai-org/data-layer-for-agent-memory
cd data-layer-for-agent-memory
make test
make demo-offline
cp .env.example .env && make demo
```

<br>

1️⃣ `make test` installs everything into `.venv` and runs the tests (Bedrock is faked).
2️⃣ `make demo-offline` runs the whole flow with no AWS: samples → stub → data layer → MCP.
3️⃣ `cp .env.example .env && make demo` runs the same flow on Bedrock.

<br>

> `infra/main.tf` creates a private, encrypted uploads bucket and the IAM policy above, and prints the `.env` lines to use. Model access itself is enabled once per account in the Bedrock console.

<br>

---

#### ⬛️
