# AD331 Tech Interview Prep — 전체 과제 본문

수집 출처: https://canvas.seattlecolleges.edu/courses/46129/assignments
수집일: 2026-12-14 (ego-lite 로그인 세션)
용도: 나중에 숙제·복습용

1. [Tech Interview Prep: Core LLM Foundations & Systems Architecture](https://canvas.seattlecolleges.edu/courses/46129/assignments/1033331) — Due: Sun Oct 18, 2026 11:59pm
2. [Tech Interview Prep: Guaranteed Structured Outputs & Production Schema Remediati](https://canvas.seattlecolleges.edu/courses/46129/assignments/1033332) — Due: Sun Oct 25, 2026 11:59pm
3. [Tech Interview Prep: Approximate Nearest Neighbor (ANN) Mechanics & Strategic Ch](https://canvas.seattlecolleges.edu/courses/46129/assignments/1033336) — Due: Sun Nov 1, 2026 11:59pm
4. [Tech Interview Prep: Solving the "Lost in the Middle" Phenomenon & Advanced Re-R](https://canvas.seattlecolleges.edu/courses/46129/assignments/1033337) — Due: Sun Nov 8, 2026 11:59pm
5. [Tech Interview Prep: Tool Use Mechanics, Function Calling Protocols & The Client](https://canvas.seattlecolleges.edu/courses/46129/assignments/1033338) — Due: Sun Nov 15, 2026 11:59pm
6. [Tech Interview Prep: ReAct Loop Limitations, State Machines & Cycle Bounding](https://canvas.seattlecolleges.edu/courses/46129/assignments/1033339) — Due: Sun Nov 22, 2026 11:59pm
7. [Tech Interview Prep: Multi-Agent Architecture & Context-Efficient State Orchestr](https://canvas.seattlecolleges.edu/courses/46129/assignments/1033340) — Due: Sun Nov 29, 2026 11:59pm
8. [Tech Interview Prep: Vision-Language Model Tokenization & Real-Time Speech-to-Sp](https://canvas.seattlecolleges.edu/courses/46129/assignments/1033341) — Due: Sun Dec 6, 2026 11:59pm
9. [Tech Interview Prep: Evaluating Non-Deterministic Systems & LLM-as-a-Judge Failu](https://canvas.seattlecolleges.edu/courses/46129/assignments/1033342) — Due: Sun Dec 13, 2026 11:59pm
10. [Tech Interview Prep: Enterprise LLM Gateway Architecture — Rate Limiting, Semant](https://canvas.seattlecolleges.edu/courses/46129/assignments/1033343) — Due: Sun Dec 13, 2026 11:59pm

---

## 1033331 — Tech Interview Prep: Core LLM Foundations & Systems Architecture

- Canvas: https://canvas.seattlecolleges.edu/courses/46129/assignments/1033331
- Due: Sun Oct 18, 2026 11:59pm
- Available: Sep 28, 2026 12:00am until Dec 13, 2026 11:59pm
- Missing 

1. Context

In technical interviews for AI Engineering, Agentic Systems, and Applied LLM roles, hiring managers rarely ask you to recite textbook definitions. Instead, they probe whether you understand the low-level systems realities of how Large Language Models (LLMs) operate and how those realities impact production software architecture.

Engineers who treat models as black-box magic hit hard roadblocks when designing production-grade systems:

They fail to anticipate input token truncation and token-budget blowups.
They design fragile downstream parsers that break when non-deterministic outputs shift across requests.
They misuse prompt caching or miscalculate Time-to-First-Token (TTFT) and memory overhead due to a shallow grasp of context window scaling and the Key-Value (KV) cache.

This assignment challenges you to step into the role of a Senior AI Systems Engineer answering a multi-part architectural interview question with technical clarity, rigorous systems thinking, and clean visual representations.

2. Objective

Demonstrate mastery of core LLM foundational mechanisms and their direct architectural consequences by:

Explaining the end-to-end mechanics of subword tokenization (Byte-Pair Encoding, vocabulary mapping, whitespace/byte handling) and how it dictates prompt economics, latency, and model edge cases.
Breaking down the computational and memory reality of context window limits, contrasting O(N2) self-attention with O(N) inference KV cache growth, and detailing production patterns used to handle finite windows (sliding windows, chunked retrieval, hierarchical summarization, and prefix caching).
Analyzing the root causes of non-deterministic behavior at both the algorithmic layer (sampling methods: temperature, top-p, top-k) and the hardware/systems layer (floating-point non-associativity in parallel GPU reductions like CUDA batched GEMM), explaining how to architect defensive resilience into downstream software.
3. Deliverables

Students must submit the following artifacts to the course portal by the deadline:

Video Submission (YouTube Link): An unlisted or public YouTube link to your presentation recording.
Slide Deck Artifact (PDF): A single PDF export of your presentation slides (created via Google Slides, PowerPoint, Keynote, Pitch, Canva, etc.).
Self-Authored Technical Diagrams: Clean, original system diagrams embedded directly inside your slide deck (authored using tools like Excalidraw, Draw.io, Mermaid.js, Lucidchart, etc.). Generic stock art, uncredited screenshots from blog posts, or copied documentation graphics are strictly prohibited.
4. Video & Recording Specifications
Simultaneous Face + Screen: Both your presentation slides and your webcam feed must be clearly visible throughout the entire duration of the recording (e.g., recorded via Loom, OBS Studio, Zoom local recording, or Panopto). Ensure your camera overlay does not obscure slide text, equations, or diagrams.
Strict Timing Window (5:00 to 7:00 minutes):
Presentations under 5:00 will be penalized for lacking sufficient technical depth.
Presentations exceeding 7:00 will receive an automatic timing penalty (-5 points per 30 seconds over 7:00; cutoff at 8:00).
Professional Delivery: Present as a Senior AI/Foundations Engineer addressing a systems design interview loop or architecture review committee.
Maintain consistent camera eye contact.
Speak clearly, precisely, and with authority.
Use your visual diagrams as anchors to walk through workflows rather than reading bullet points off your slides.
5. Presentation Prompt & Recommended Slide Structure
Interview Prompt:

"Explain how tokenization works, how context window limits affect application architecture, and why Large Language Models exhibit non-deterministic behavior."

Recommended Slide Structure (5–6 Slides Total):
Slide 1: Title & Architectural Roadmap (~0:30)
Title: Deconstructing the LLM Runtime: Tokenization, Context Scaling, and Determinism.
Speaker Info: Name, role/course, date.
Agenda: High-level roadmap framing the three architectural pillars: Tokenization Mechanics Context Window Memory & Throughput Algorithmic vs. Hardware Non-Determinism.
Slide 2: Deep-Dive: Tokenization Under the Hood (~1:30)
Technical Depth:
Explain Byte-Pair Encoding (BPE) / WordPiece algorithms: from raw Unicode text to byte-level representations, iteratively merging frequent byte pairs to form subwords.
Explain vocabulary mapping: assigning token IDs, the embedding lookup table ($E \in \mathbb{R}^{\vert{}V\vert{} \times d}$), and decoding back to string characters.
Architectural implications: Explain why tokenization causes the "strawberry" counting problem, arithmetic failures, multilingual tax (non-Latin scripts requiring 2–4× more tokens per word), whitespace sensitivity, and prompt-injection delimiter confusion.
Required Visual Anchor: A self-authored diagram tracing a string of text through character splitting, BPE merge iterations, token ID lookup table, and vector embedding assignment.
Slide 3: Context Windows: Computational Bounds & Memory Scaling (~1:30)
Technical Depth:
Contrast pre-training attention complexity with inference runtime scaling:
Standard scaled dot-product attention compute: O(N2) where N is sequence length.
KV Cache memory footprint: linear growth O(N) with batch size, layer count, head count, and sequence length (22nlayersnheadsdheadN bytes per request in FP16).
System trade-offs: Memory bandwidth saturation, high Time-to-First-Token (TTFT) for large prompts, and Inter-Token Latency (ITL) degradation as the context fills up.
Required Visual Anchor: A dual-part systems diagram showing (a) self-attention matrix scaling vs. (b) GPU VRAM allocation showing KV cache expansion alongside model weights during autoregressive generation.
Slide 4: Application Architecture for Finite & Large Contexts (~1:30)
Technical Depth:
How software engineers circumvent context limitations:
Chunking & Semantic Retrieval (RAG): Embedding search, top-k context packing, and lost-in-the-middle positioning.
State Management: Rolling sliding windows, recursive summarization graphs, and conversation buffer pruning.
Prefix / KV Caching: Reusing computed prompt KV tensors across API requests to reduce latency and infrastructure cost.
Required Visual Anchor: An architectural data-flow diagram comparing an unbounded naive prompt pipeline against a production-hardened context manager (incorporating chunking, prefix caching, and compaction).
Slide 5: Deconstructing Non-Determinism: Algorithmic & Hardware Layers (~1:15)
Technical Depth:
Algorithmic Layer: Autoregressive next-token probability distribution (zi=softmax(li/T)), the impact of Temperature (T), top-k truncation, and top-p (nucleus) cumulative mass filtering. Explain what setting T=0 (greedy decoding) actually guarantees.
Hardware/Systems Layer: Explain why T=0 does not guarantee 100% bitwise determinism in production clusters:
Floating-point non-associativity: (a+b)+ca+(b+c) in IEEE 754 floating-point arithmetic.
GPU concurrency: Non-deterministic thread scheduling, atomic adds, dynamic CUDA core allocation, and batched matrix multiplications across tensor cores (e.g., cuBLAS/Triton kernels).
Multi-GPU pipeline/tensor parallelism and dynamic request batching (e.g., continuous batching in vLLM/TGI).
Downstream Mitigation: Defensive parsing, structured schema validation (JSON Schema/Pydantic via constrained decoding), and retry logic.
Required Visual Anchor: A comparative visual contrasting (1) probability distribution flattening/sharpening via temperature with (2) parallel GPU warp accumulation order differences leading to alternate greedy argmax picks.
Slide 6: Summary & Systems Engineering Takeaways (~0:30)
Key Takeaways: 3 concise bullet points summarizing how token economics, KV cache profiling, and defensive software patterns define modern AI engineering.
Q&A / Closing: Professional sign-off.
6. Grading Rubric (100 Points Total)

Category

	

Criteria & Performance Indicators

	

Points




1. Tokenization Mechanics & Systems Impact

	

• Clear, step-by-step technical explanation of subword tokenization (BPE/WordPiece, byte merges, vocabulary IDs, embedding matrix lookups).




• Articulates real-world implications: multi-lingual token bloat, arithmetic/character failure modes, and prompt-cost/token-budget predictability.

	

20 pts




2. Context Window Limits & Memory Architecture

	

• Mathematically and architecturally distinguishes between attention compute complexity (O(N2)) and KV Cache memory footprint (O(N) linear scaling).




• Details hardware impacts on GPU VRAM, Time-to-First-Token (TTFT), and throughput bottlenecks under large contexts.

	

20 pts




3. Non-Determinism: Algorithmic & Hardware Layers

	

• Accurately details sampling mechanics (Softmax, Temperature, Top-p, Top-k, Greedy decoding).




• Correctly explains the root causes of hardware non-determinism under T=0 (floating-point non-associativity, asynchronous GPU thread reduction order, batched GEMM kernels, distributed inference).




• Identifies downstream architectural mitigations (constrained decoding, schema enforcement, retry handling).

	

20 pts




4. Architectural Strategies & Production Patterns

	

• Proposes concrete architectural designs to mitigate context limitations (KV/prefix caching, sliding-window management, recursive compaction, hierarchical RAG).




• Connects low-level model mechanics directly to high-level system reliability and cost optimization.

	

15 pts




5. Technical Diagrams & Artifact Quality

	

• Slide deck is polished, readable, professional, and submitted as a PDF.




• Includes at least 2–3 self-authored, high-clarity technical diagrams (Excalidraw, Draw.io, Mermaid, etc.) that anchor the discussion.




• No uncredited internet screenshots, blurry graphics, or generic clipart.

	

15 pts




6. Professional Delivery & Strict Video Execution

	

• Adheres strictly to the 5:00 to 7:00 minute runtime window.




• Simultaneous screen share and webcam feed active throughout.




• Articulate, confident delivery simulating an engineering leadership presentation; maintains camera engagement without reading verbatim from slides.

	

10 pts




Total

		

100 pts

7. Submission Checklist Before Uploading
[ ] My video length is between 5:00 and 7:00 minutes (verified before uploading).
[ ] Both my face/webcam and my slides/screen are visible simultaneously throughout the entire video.
[ ] My YouTube video privacy setting is set to Unlisted or Public (not Private).
[ ] My slide deck is exported and uploaded as a clean PDF.
[ ] All architectural diagrams are original, self-authored, and properly labeled.
[ ] I demonstrated both the algorithmic (T, top-p) and hardware/floating-point reasons for non-determinism.
Availability Dates
Sep 28 to Dec 13
Sep 28 to Dec 13
Previous Module

---

## 1033332 — Tech Interview Prep: Guaranteed Structured Outputs & Production Schema Remediation

- Canvas: https://canvas.seattlecolleges.edu/courses/46129/assignments/1033332
- Due: Sun Oct 25, 2026 11:59pm
- Available: Sep 28, 2026 12:00am until Dec 13, 2026 11:59pm
- Missing 

1. Context

In production AI engineering, an LLM is rarely just a chat interface; it functions as a non-deterministic RPC service driving relational databases, message queues, payment processors, and downstream microservices. Downstream software architectures require deterministic, strongly typed contracts. When an LLM outputs malformed syntax (e.g., unescaped quotes, trailing commas, markdown fences) or hallucinates field names and enum values, downstream deserializers crash, causing pipeline deadlocks and data corruption.

Furthermore, production systems suffer from schema drift caused by model version updates, fine-tuning adjustments, shifting system prompts, and edge-case user inputs. Simply hoping the model "follows instructions" by adding "Respond in JSON" to the prompt is an anti-pattern that fails under real-world traffic.

This assignment prepares you to answer an architectural interview question on bridging the gap between probabilistic generative outputs and deterministic data pipelines with production-grade reliability.

2. Objective

Demonstrate mastery of programmatic LLM integration and robust schema engineering by:

Contrasting prompt-level generation (unconstrained generation + regex/repair) with grammar-constrained decoding (CFGs, pushdown automata/DFAs, and token logit masking via Outlines, XGrammar, or native API JSON schema constraints).
Designing a resilient validation and self-correction pipeline leveraging runtime type-enforcement libraries (e.g., Pydantic, Instructor) with structured error feedback and validation reflection loops.
Formulating an enterprise schema governance and remediation strategy to detect, version, and mitigate schema drift in production (e.g., semantic versioning of schemas, dead-letter queues, backward-compatible migrations, and shadow evals).
3. Deliverables

Students must submit the following artifacts to the course portal by the deadline:

Video Submission (YouTube Link): An unlisted or public YouTube link to your presentation recording.
Slide Deck Artifact (PDF): A single PDF export of your presentation slides (created via Google Slides, PowerPoint, Keynote, Pitch, Canva, etc.).
Self-Authored Technical Diagrams: Clean, original system architecture diagrams embedded directly inside your slide deck (authored using tools like Excalidraw, Draw.io, Mermaid.js, Lucidchart, etc.). Generic stock art, uncredited screenshots from blog posts, or copied documentation graphics are strictly prohibited.
4. Video & Recording Specifications
Simultaneous Face + Screen: Both your presentation slides and your webcam feed must be clearly visible throughout the entire duration of the recording (e.g., recorded via Loom, OBS Studio, Zoom local recording, or Panopto). Ensure your camera overlay does not obscure slide text, schemas, or diagrams.
Strict Timing Window (5:00 to 7:00 minutes):
Presentations under 5:00 will be penalized for lacking sufficient technical depth.
Presentations exceeding 7:00 will receive an automatic timing penalty (-5 points per 30 seconds over 7:00; cutoff at 8:00).
Professional Delivery: Present as an Engineering Lead pitching a data persistence and API contract strategy to an architecture review board.
Maintain consistent camera eye contact and project your voice clearly.
Walk through system flows using diagrams as visual anchors rather than reading text off slides.
5. Presentation Prompt & Recommended Slide Structure
Interview Prompt:

"How do you guarantee that an LLM outputs parseable JSON for downstream services, and how do you remediate schema drifting in production?"

Recommended Slide Structure (5–6 Slides Total):
Slide 1: Title & The Contract Dilemma (~0:30)
Title: Deterministic Contracts from Probabilistic Models: Constrained Decoding & Schema Governance.
Speaker Info: Name, role/course, date.
The Core Problem: The tension between non-deterministic token prediction and strict downstream API schemas (Pydantic/Postgres/Protobuf). Framing the two pillars: Generation Guarantees vs. Production Remediation.
Slide 2: Enforcement Mechanisms: Token-Level Constrained Decoding (~1:30)
Technical Depth:
Explain why prompt engineering alone (e.g., "return only valid JSON") yields an unavoidable 1–5% failure rate at scale.
Deep-dive into Constrained Decoding & Grammar Masking:
How a JSON Schema or Context-Free Grammar (CFG/GBNF) is compiled into a Deterministic Finite Automaton (DFA) or Pushdown Automaton.
The token-masking mechanics: At each autoregressive step, the grammar engine identifies all valid continuation tokens in the vocabulary and sets invalid token logits to - before the Softmax sampling step.
Engine implementations (e.g., XGrammar in vLLM/SGLang, Outlines, OpenAI response_format: json_schema).
Trade-off analysis: Syntax guarantees vs. reasoning suppression (why forcing early keys like {"answer": int} without a <thinking> or reasoning: str field impairs model accuracy).
Required Visual Anchor: A low-level diagram showing the model logit distribution passing through a dynamic token mask filter driven by an active grammar state machine before sampling.
Slide 3: Application-Layer Validation & Self-Correction Loops (~1:30)
Technical Depth:
Differentiate between syntactic validity (valid JSON syntax) and semantic/schema conformance (valid types, value ranges, business rules).
Runtime validation using Pydantic / Zod / Instructor:
Field validators, regex patterns, custom bounds, and cross-field dependency validation.
The Reflective Repair Loop:
When ValidationError is raised, capturing the raw JSON and the exact Pydantic/Zod error trace (loc, msg, type).
Re-prompting the model with the failure diff for self-correction (with backoff and max retry limits) vs. programmatic fallback parsers (e.g., dirtyjson, json_repair).
Required Visual Anchor: A sequence or state diagram illustrating the validation and self-correction loop: Raw LLM Output Pydantic Validator [Pass: Downstream Service] or [Fail: Error Payload Extraction Reflection Re-prompt Retry Limit Check Dead-Letter Queue].
Slide 4: Schema Drifting in Production: Detection & Root Causes (~1:15)
Technical Depth:
Define Schema Drift in generative pipelines:
Subtle behavioral shifts after upstream model deprecations/updates (e.g., migrating from one model snapshot to another).
Prompt or tool changes causing output distribution drift (e.g., missing optional fields, hallucinated enum values, altered date/time string formats).
Failure taxonomy: Truncation from max_tokens, enum violations, type coercion failures (returning "100" instead of 100), and semantic key drift (user_id vs userId).
Telemetry and monitoring: Tracking schema failure rates, field nullability spikes, and latency deltas in observability platforms (e.g., Langfuse, Arize, Datadog).
Required Visual Anchor: A breakdown diagram or taxonomy of schema drift modes (Syntactic Truncation, Semantic Key Hallucination, Enum Drift, Type Coercion) mapped to their detection monitors.
Slide 5: Production Remediation & Architectural Resilience (~1:00)
Technical Depth:
Architectural strategies for live systems:
Schema Versioning & Compatibility: Treating LLM schemas like versioned REST/gRPC contracts (OrderSchema_v1, OrderSchema_v2) with backward compatibility policies.
Dead-Letter Queues (DLQ) & Human-in-the-Loop Fallbacks: Routing unrepairable malformed payloads to asynchronous review queues rather than dropping transactional requests.
Shadow Deployments & Golden Evals: Running candidate prompts and models through offline golden test suites asserting 100% schema compliance before swapping production traffic.
Required Visual Anchor: An end-to-end enterprise integration architecture showing the API gateway, versioned schema registry, LLM inference cluster with constrained decoding, validation gate, primary downstream sink, and DLQ/alerting pipeline.
Slide 6: Summary & Systems Engineering Takeaways (~0:30)
Key Takeaways: 3 core principles (e.g., "Constrain at the token level, validate at the application level, version at the architecture level").
Q&A / Closing: Professional sign-off.
6. Grading Rubric (100 Points Total)

Category

	

Criteria & Performance Indicators

	

Points




1. Token-Level Constrained Decoding Mechanics

	

• Explains the mechanics of grammar-based constrained decoding (CFGs, DFAs, logit masking to -).




• Contrasts token-level constraints with naive prompt instructions.




• Identifies performance and accuracy trade-offs (e.g., masking latency vs. reasoning suppression).

	

20 pts




2. Application-Layer Validation & Self-Correction

	

• Differentiates between syntactic validity (JSON parse) and semantic contract adherence (Pydantic/Zod schemas).




• Details an architectural reflection/retry pattern using structured validation error traces.




• Articulates finite retry limits and deterministic fallback paths.

	

20 pts




3. Schema Drift Analysis & Failure Taxonomy

	

• Concretely defines schema drift and identifies root causes (model updates, prompt updates, edge-case data distribution shifts).




• Details specific failure modes (truncation, enum hallucination, type coercion, key aliasing).




• Details observability strategies (monitoring schema validation pass rates and field distribution drift).

	

20 pts




4. Enterprise Remediation & Resilience Strategy

	

• Proposes production-grade governance (schema versioning, backward compatibility, dead-letter queues).




• Integrates shadow deployments, CI/CD eval assertions, and automated regression testing before deploying model or prompt changes.

	

15 pts




5. Technical Diagrams & Artifact Quality

	

• Slide deck is polished, readable, professional, and submitted as a PDF.




• Includes at least 2–3 self-authored, high-clarity technical diagrams (token masking DFA flow, validation reflection loop, enterprise architecture).




• No uncredited internet screenshots, blurry graphics, or generic clipart.

	

15 pts




6. Professional Delivery & Strict Video Execution

	

• Adheres strictly to the 5:00 to 7:00 minute runtime window.




• Simultaneous screen share and webcam feed active throughout.




• Articulate, confident delivery simulating an engineering leadership presentation; maintains camera engagement without reading verbatim from slides.

	

10 pts




Total

		

100 pts

7. Submission Checklist Before Uploading
[ ] My video length is between 5:00 and 7:00 minutes (verified before uploading).
[ ] Both my face/webcam and my slides/screen are visible simultaneously throughout the entire video.
[ ] My YouTube video privacy setting is set to Unlisted or Public (not Private).
[ ] My slide deck is exported and uploaded as a clean PDF.
[ ] All architectural diagrams are original, self-authored, and properly labeled.
[ ] I covered both token-level constrained decoding (CFGs/logit masking) and application-layer validation/remediation (Pydantic/DLQs/schema versioning).
Availability Dates
Sep 28 to Dec 13
Sep 28 to Dec 13
Previous Module

---

## 1033336 — Tech Interview Prep: Approximate Nearest Neighbor (ANN) Mechanics & Strategic Chunking Architecture

- Canvas: https://canvas.seattlecolleges.edu/courses/46129/assignments/1033336
- Due: Sun Nov 1, 2026 11:59pm
- Available: Sep 28, 2026 12:00am until Dec 13, 2026 11:59pm
- Missing 

1. Context

In enterprise AI engineering, vector databases and retrieval-augmented generation (RAG) are foundational infrastructure components. However, treating vector search as a black box leads to disastrous production bottlenecks:

Uncalibrated index choices create severe memory bloat, high latency, and degraded tail recall.
Naive document-splitting strategies trigger the two classic RAG failure modes: semantic fragmentation (chunk is too small, stripping critical context) or vector dilution (chunk is too large, burying the specific needle in irrelevant noise).

In a technical interview for an AI Systems Architect, Senior RAG Engineer, or Applied AI Lead role, candidates must demonstrate a deep understanding of the mathematical and algorithmic foundations of Approximate Nearest Neighbor (ANN) search (navigating the recall vs. latency Pareto frontier) and the engineering heuristics behind semantic chunking strategies across diverse document corpuses.

2. Objective

Demonstrate technical mastery of vector retrieval systems and ingestion pipelines by:

Deconstructing the algorithmic mechanics of Approximate Nearest Neighbor (ANN) search, contrasting exact k-Nearest Neighbors (O(Nd) brute-force compute) with graph-based indexing (Hierarchical Navigable Small World / HNSW) and cluster-based indexing (Inverted File with Product Quantization / IVF-PQ).
Explaining the indexing trade-offs between memory footprint, index build time, throughput (QPS), and recall tuning parameters (e.g., M, efConstruction, and efSearch in HNSW).
Establishing a rigorous architectural framework for selecting optimal chunk sizes and splitting strategies across contrasting document typologies: dense technical/API documentation versus long-form narrative/case-law documents.
Designing advanced mitigation patterns (hierarchical parent-child retrieval, contextual prefixing, and hybrid sparse-dense reranking) to bridge the tension between retrieval precision and generation context.
3. Deliverables

Students must submit the following artifacts to the course portal by the deadline:

Video Submission (YouTube Link): An unlisted or public YouTube link to your presentation recording.
Slide Deck Artifact (PDF): A single PDF export of your presentation slides (created via Google Slides, PowerPoint, Keynote, Pitch, Canva, etc.).
Self-Authored Technical Diagrams: Clean, original system and algorithmic diagrams embedded directly inside your slide deck (authored using tools like Excalidraw, Draw.io, Mermaid.js, Lucidchart, etc.). Generic stock art, uncredited screenshots from blog posts, or copied documentation graphics are strictly prohibited.
4. Video & Recording Specifications
Simultaneous Face + Screen: Both your presentation slides and your webcam feed must be clearly visible throughout the entire duration of the recording (e.g., recorded via Loom, OBS Studio, Zoom local recording, or Panopto). Ensure your camera overlay does not obscure slide text, equations, or diagrams.
Strict Timing Window (5:00 to 7:00 minutes):
Presentations under 5:00 will be penalized for lacking sufficient technical depth.
Presentations exceeding 7:00 will receive an automatic timing penalty (-5 points per 30 seconds over 7:00; cutoff at 8:00).
Professional Delivery: Present as an Engineering Lead pitching a data persistence and vector retrieval strategy to an enterprise architecture review board.
Maintain consistent camera eye contact and project your voice clearly.
Use your visual diagrams as architectural anchors rather than reading text off slides.
5. Presentation Prompt & Recommended Slide Structure
Interview Prompt:

"How does an approximate nearest neighbor (ANN) search work, and how do you choose optimal chunk sizes for technical versus narrative documentation?"

Recommended Slide Structure (5–6 Slides Total):
Slide 1: Title & Architectural Overview (~0:30)
Title: Vector Retrieval at Scale: ANN Mechanics, Graph Traversal & Corpus-Aware Chunking.
Speaker Info: Name, role/course, date.
Roadmap: Framing the dual-pillar discussion:
The Mathematical & Algorithmic Mechanics of ANN (HNSW & IVF-PQ).
The Recall-Latency-Memory Trade-off Frontier.
Strategic Chunking Architectures: Technical APIs vs. Narrative Prose.
Advanced Production Patterns (Parent-Child & Contextual Ingestion).
Slide 2: Deep-Dive: ANN Search Mechanics (HNSW vs. IVF-PQ) (~1:30)
Technical Depth:
The Problem: Exact k-NN requires exhaustive linear scanning with time complexity O(Nd), which collapses when searching millions of high-dimensional vectors (d=1536 or 3072) under sub-20ms SLAs.
HNSW (Graph-Based ANNS):
Multi-layer proximity graph inspired by Skip-Lists.
Top layers contain sparse nodes with long-range edges for rapid spatial greedy routing; bottom layer (Layer 0) contains all vectors with short-range edges for fine-grained local clustering.
Traversal mechanics: Entry at the top layer greedy local exploration drop down a layer upon reaching local minima beam search in Layer 0 bounded by candidate priority queue size (efSearch).
IVF-PQ (Cluster & Quantization-Based):
Voronoi partitioning (Inverted File Index) via k-means centroids (nlist) to prune search space.
Vector compression using Product Quantization (splitting high-dimensional vectors into m sub-vectors and mapping to centroid codebooks via asymmetric distance computation / ADC).
Required Visual Anchor: A self-authored architectural diagram contrasting multi-layer HNSW graph traversal with an IVF Voronoi cell space and PQ sub-vector quantization table.
Slide 3: The Production Trade-Off Frontier: Memory, Recall & Tuning (~1:15)
Technical Depth:
Recall vs. Latency Curve: Explain the inverse relationship between search quality (recall@k) and query latency.
Key HNSW Tuning Hyperparameters:
M (max connections per node): Higher M increases recall and graph resilience at the cost of exponential RAM usage and index build times.
efConstruction: Priority queue size during graph building; dictates build time vs. graph quality.
efSearch: Priority queue size during inference; directly throttles the real-time latency vs. recall slider.
Memory Footprints & Hardware Realities:
HNSW graphs must reside in RAM, creating severe multi-gigabyte memory overhead (O(NM) graph edges + raw vectors).
IVF-PQ sacrifices a small percentage of recall to compress vector footprints by 80–95%, enabling SSD/disk caching and massive scale.
Required Visual Anchor: A Pareto frontier graph plotting Recall@K on the Y-axis against Query Latency (ms) / QPS on the X-axis, illustrating the impact of scaling efSearch and M alongside memory consumption bars.
Slide 4: Strategic Chunking: Technical vs. Narrative Documentation (~1:30)
Technical Depth:
The Core Chunking Dilemma:
Too small (<200 tokens): High retrieval precision, but causes semantic fragmentation (loss of antecedent referents, missing execution context).
Too large (>1000 tokens): Complete narrative context, but causes vector dilution (cosine similarity averages out specific facts) and wastes LLM generation budget.
Corpus Profiling:
Technical Documentation (APIs, Codebases, System Specs):
Characteristics: High semantic density, steep topic transition boundaries, structured syntax, and localized factual queries.
Strategy: Small, deterministic chunks (256–512 tokens) using recursive syntax-aware or AST-based splitting (respecting markdown headers, code blocks, parameter tables) with 10–15% overlap.
Narrative Documentation (Legal Contracts, Policy Docs, Financial Filings, Historical Texts):
Characteristics: Diffuse semantic distribution, long-range causal dependencies, anaphoric references, and thematic cross-references.
Strategy: Larger semantic units (512–1024+ tokens) using semantic boundary splitting (measuring embedding distance shifts between sliding sentence windows) or section-level chunking.
Required Visual Anchor: A comparative visual matrix showing how an API reference document is split via AST/Markdown structural boundaries (producing modular, high-precision snippets) vs. how a legal contract/narrative document is segmented via semantic shift thresholds.
Slide 5: Advanced Mitigations: Decoupling Retrieval from Context (~1:00)
Technical Depth:
How enterprise architectures bypass the chunk-size trade-off:
Parent-Document / Hierarchical Chunking: Index small child chunks (128–256 tokens) for high-precision ANN vector matching, but return the enclosing parent chunk (1024–2048 tokens) or whole document section to the LLM context window.
Contextual Prefixing: Dynamically prepending document-level title and hierarchy breadcrumbs to small chunks before embedding to prevent orphan retrieval.
Hybrid Search & Cross-Encoder Reranking: Combining dense ANN (HNSW) with sparse BM25/Splade keyword search via Reciprocal Rank Fusion (RRF), passed into a cross-encoder reranker (e.g., Cohere, BGE) to filter vector noise.
Required Visual Anchor: An end-to-end ingestion and query pipeline diagram showing Child Vector Search (High Precision) Parent Document Pointer Resolution Re-ranker LLM Synthesis.
Slide 6: Summary & Systems Architecture Takeaways (~0:30)
Key Takeaways: 3 core takeaways (e.g., "Tune efSearch to your latency budget; never chunk without profiling data topology; decouple the vector you match from the text you pass to the generator").
Q&A / Closing: Professional sign-off.
6. Grading Rubric (100 Points Total)

Category

	

Criteria & Performance Indicators

	

Points




1. ANN Algorithmic Mechanics (HNSW & IVF-PQ)

	

• Clear technical explanation of why exact k-NN (O(Nd)) fails at scale.




• Deconstructs HNSW mechanics: skip-list hierarchy, layer-by-layer greedy search, and Layer 0 local exploration.




• Accurately details IVF clustering and Product Quantization (PQ) compression mechanics.

	

20 pts




2. Production Trade-offs & Index Hyperparameters

	

• Articulates the Recall-Latency-Memory Pareto frontier.




• Correctly explains index parameters (M, efConstruction, efSearch, nlist, nprobe) and how adjusting them shifts throughput vs. recall.




• Explains RAM requirements and memory-bandwidth bottlenecks in production vector serving.

	

20 pts




3. Strategic Chunking Architecture (Technical vs. Narrative)

	

• Clearly defines the dual failure modes: semantic fragmentation vs. vector dilution.




• Justifies specific token sizes (e.g., 256–512 vs. 512–1024) based on document structural density and query intent.




• Differentiates splitting methods (AST/Markdown structural splitting vs. semantic window shift splitting).

	

20 pts




4. Advanced Enterprise Retrieval Patterns

	

• Proposes concrete architectural mitigations to decouple retrieval from generation (Hierarchical Parent-Child retrieval, contextual chunk enrichment).




• Integrates hybrid search (dense + sparse BM25) and two-stage cross-encoder reranking to ensure high precision.

	

15 pts




5. Technical Diagrams & Artifact Quality

	

• Slide deck is polished, readable, professional, and submitted as a PDF.




• Includes at least 2–3 self-authored, high-clarity technical diagrams (HNSW graph traversal, Recall-Latency curve, Parent-Child RAG pipeline).




• No uncredited internet screenshots, blurry graphics, or generic clipart.

	

15 pts




6. Professional Delivery & Strict Video Execution

	

• Adheres strictly to the 5:00 to 7:00 minute runtime window.




• Simultaneous screen share and webcam feed active throughout.




• Articulate, confident delivery simulating an engineering leadership presentation; maintains camera engagement without reading verbatim from slides.

	

10 pts




Total

		

100 pts

7. Submission Checklist Before Uploading
[ ] My video length is between 5:00 and 7:00 minutes (verified before uploading).
[ ] Both my face/webcam and my slides/screen are visible simultaneously throughout the entire video.
[ ] My YouTube video privacy setting is set to Unlisted or Public (not Private).
[ ] My slide deck is exported and uploaded as a clean PDF.
[ ] All architectural diagrams are original, self-authored, and properly labeled.
[ ] I explained both HNSW graph mechanics and IVF-PQ quantization principles.
[ ] I clearly contrasted chunking strategies for technical documentation vs. narrative texts with explicit token bounds and structural justification.
Availability Dates
Sep 28 to Dec 13
Sep 28 to Dec 13
Previous Module

---

## 1033337 — Tech Interview Prep: Solving the "Lost in the Middle" Phenomenon & Advanced Re-Ranking in High-Stakes RAG

- Canvas: https://canvas.seattlecolleges.edu/courses/46129/assignments/1033337
- Due: Sun Nov 8, 2026 11:59pm
- Available: Sep 28, 2026 12:00am until Dec 13, 2026 11:59pm
- Missing 

1. Context

In mission-critical enterprise domains—such as legal discovery, clinical decision support, pharmacological compliance, and financial fraud auditing—retrieval failure carries severe liability. In these environments, naive Retrieval-Augmented Generation (RAG) pipelines fail due to two core phenomena:

The "Lost in the Middle" Phenomenon: Empirical research (Liu et al.) proves that decoder-only Transformer LLMs exhibit a U-shaped performance curve. Models access information located at the absolute beginning (primacy effect) or end (recency effect) of their context window with high fidelity, but systematically ignore, misinterpret, or hallucinate critical facts buried in the middle 40–80% of long prompt payloads.
First-Stage Semantic Smearing: Bi-encoder vector search (dense embeddings via cosine similarity) optimizes for high recall over broad collections by compressing chunks into static vectors. However, bi-encoders cannot capture cross-token interactions between the query and documents, allowing semantically adjacent but factually irrelevant or contradictory noise to crowd out the ground truth.

In a technical interview for a Senior RAG Architect or Staff AI Engineer, you are expected to explain the low-level attention mechanics driving these failures and present production-tested mitigation architectures: two-stage cross-encoder re-ranking, contextual compression, and attention-aware context placement.

2. Objective

Demonstrate technical mastery of production-grade retrieval architectures by:

Explaining the mathematical and architectural root cause of the "Lost in the Middle" problem, linking self-attention weight distribution, positional embeddings (e.g., RoPE decay, absolute positional biases), and decoder autoregressive dynamics to the U-shaped retrieval curve.
Deconstructing the difference between first-stage retrieval (bi-encoders / dense embeddings) and second-stage scoring (cross-encoders / late-interaction models like ColBERT), analyzing computational complexity, token cross-attention, and latency budgets.
Formulating an enterprise architectural strategy to mitigate context degradation in high-stakes domains through U-shaped attention packing (edge prioritization), contextual extractive compression, and hybrid dense-sparse reciprocal rank fusion (RRF).
3. Deliverables

Students must submit the following artifacts to the course portal by the deadline:

Video Submission (YouTube Link): An unlisted or public YouTube link to your presentation recording.
Slide Deck Artifact (PDF): A single PDF export of your presentation slides (created via Google Slides, PowerPoint, Keynote, Pitch, Canva, etc.).
Self-Authored Technical Diagrams: Clean, original system and architectural diagrams embedded directly inside your slide deck (authored using tools like Excalidraw, Draw.io, Mermaid.js, Lucidchart, etc.). Generic stock art, uncredited screenshots from blog posts, or copied documentation graphics are strictly prohibited.
4. Video & Recording Specifications
Simultaneous Face + Screen: Both your presentation slides and your webcam feed must be clearly visible throughout the entire recording (e.g., recorded via Loom, OBS Studio, Zoom local recording, or Panopto). Ensure your camera overlay does not obscure slide text, equations, or diagrams.
Strict Timing Window (5:00 to 7:00 minutes):
Presentations under 5:00 will be penalized for lacking sufficient technical depth.
Presentations exceeding 7:00 will receive an automatic timing penalty (-5 points per 30 seconds over 7:00; cutoff at 8:00).
Professional Delivery: Present as an Engineering Lead pitching a retrieval architecture and data persistence strategy to an enterprise architecture review board.
Maintain consistent camera eye contact and project your voice clearly.
Walk through system flows using diagrams as visual anchors rather than reading text off slides.
5. Presentation Prompt & Recommended Slide Structure
Interview Prompt:

"Walk me through how you solve the 'Lost in the Middle' problem and how re-ranking improves retrieval precision in high-stakes domain applications."

Recommended Slide Structure (5–6 Slides Total):
Slide 1: Title & Architectural Problem Statement (~0:30)
Title: Surviving the Context Window: Attention Dynamics, Cross-Encoder Re-Ranking & High-Stakes RAG.
Speaker Info: Name, role/course, date.
The High-Stakes Dilemma: Why a 95% recall metric is a failure in clinical or legal RAG. The dual bottlenecks: bi-encoder semantic smearing and LLM attention degradation in long contexts.
Slide 2: Deconstructing "Lost in the Middle": Attention Mechanics (~1:30)
Technical Depth:
Explain the empirical findings of the U-shaped recall curve (Liu et al.): High performance at the boundaries (top 10% and bottom 10% of prompt tokens), with steep drops in retrieval accuracy (often falling below 50%) for information positioned in the middle.
Deep-dive into root causes:
Self-Attention Distribution: Softmax normalization across thousands of tokens creates attention dispersion; key-value query dot-products dilute as sequence length N scales.
Positional Embeddings & Bias: RoPE (Rotary Position Embedding) base frequency decay and positional biases favor tokens proximate to system instructions (primacy) or the generation trigger tokens at the prompt tail (recency).
Autoregressive Masking: Causal decoders prioritize immediate prior context when initiating response generation.
Required Visual Anchor: A self-authored diagram plotting Retrieval Accuracy / Attention Weight on the Y-axis against Relative Document Position in Context (0% to 100%) on the X-axis, illustrating the characteristic U-curve alongside self-attention matrix heatmaps.
Slide 3: Two-Stage Retrieval: Bi-Encoders vs. Cross-Encoders (~1:30)
Technical Depth:
First-Stage Retrieval (Bi-Encoders):
Encodes Query Q and Document D independently into static vectors: u=f(Q),v=g(D).
Similarity via dot product or cosine distance: sim(u,v)=uv.
Strength: Blazing fast sub-20ms ANN vector search (O(1) with HNSW).
Weakness: Zero cross-attention between query terms and document tokens; cannot resolve negation, exact numerical conditions, or syntactic qualifiers.
Second-Stage Re-Ranking (Cross-Encoders):
Concatenates query and candidate chunk into a single sequence: [CLS]+Q+[SEP]+D+[SEP].
Full all-to-all cross-attention across every query token and document token at every transformer layer ($O((\vert{}Q\vert{} + \vert{}D\vert{})^2)$ compute).
Produces a calibrated relevance logit score (0.0 to 1.0).
Mention late-interaction alternatives (e.g., ColBERT MaxSim) as a middle ground between latency and all-to-all attention.
Required Visual Anchor: A comparative architectural diagram side-by-side: (Left) Bi-encoder architecture mapping independent embeddings into vector space vs. (Right) Cross-encoder feeding concatenated [Q,D] tokens into a unified transformer backbone with full cross-attention.
Slide 4: Production Pipeline for High-Stakes Domains (~1:15)
Technical Depth:
The Retrieve Re-Rank Compress Synthesize sequence:
Hybrid Ingestion: BM25 (exact keyword match) + Dense ANN (semantic concepts) merged via Reciprocal Rank Fusion (RRF) to retrieve top K1=50-100 candidate chunks.
Cross-Encoder Scoring: Re-ranker (e.g., BGE-Reranker-Large, Cohere Rerank v3) evaluates top candidates, filtering the set down to high-precision K2=5-10 chunks (applying a hard score threshold, e.g., >0.75).
Extractive Compression: LLMLingua or token-level selective masking to strip irrelevant filler tokens from retrieved chunks while preserving legal/clinical clauses intact.
Required Visual Anchor: An end-to-end data pipeline diagram tracing a user query through Hybrid Search RRF Fusion Cross-Encoder Model Relevance Threshold Filter Context Compressor LLM.
Slide 5: Mitigating the Middle: Contextual Placement Strategies (~1:00)
Technical Depth:
U-Shaped Layout Optimization (Edge Packing):
Instead of sorting chunks monotonically by score ([1,2,3,4,5] from top to bottom), sort them into an alternating edge-priority distribution:
Rank 1 at index 0 (top/primacy), Rank 2 at index N (bottom/recency), Rank 3 at index 1, Rank 4 at index N-1, placing lowest-ranked chunks in the dead center.
Explicit Chunk Isolation & Provenance Tagging:
Using deterministic XML delimiters (e.g., <document id="doc_1" relevance_score="0.94">) to create explicit attention boundaries.
Citation Grounding: Enforcing chain-of-thought citation verification (e.g., demanding quotes before assertions) to force attention heads back into retrieved chunk tokens.
Required Visual Anchor: A diagram showing the "U-Shaped Alternating Document Placement Algorithm," contrasting standard descending sort ([1,2,3,4,5]) with edge-optimized sorting ([1,3,5,4,2]) across the prompt context window.
Slide 6: Summary & Enterprise Systems Takeaways (~0:30)
Key Takeaways: 3 core principles (e.g., "Bi-encoders find the neighborhood, cross-encoders find the address; never place your best evidence in the center 50%; high-stakes domains require calibrated relevance thresholds over static top-k").
Q&A / Closing: Professional sign-off.
6. Grading Rubric (100 Points Total)

Category

	

Criteria & Performance Indicators

	

Points




1. "Lost in the Middle" Theoretical Mechanics

	

• Clear technical explanation of the U-shaped performance curve in long context windows.




• Grounded analysis of self-attention dispersion, positional encoding dynamics (RoPE decay / positional biases), and decoder causal masking.




• Explains why simply expanding context window sizes does not resolve retrieval degradation.

	

20 pts




2. Bi-Encoder vs. Cross-Encoder Architecture

	

• Mathematically and architecturally contrasts bi-encoder embeddings with cross-encoder full cross-attention ([CLS]+Q+[SEP]+D).




• Accurately assesses trade-offs: latency and compute complexity (O(1) vector lookup vs. O(L2) transformer forward pass).




• Explains why cross-encoders resolve semantic smearing and capture fine-grained domain constraints.

	

20 pts




3. High-Stakes Retrieval Pipeline Design

	

• Designs a production-ready multi-stage pipeline: Hybrid Search (BM25 + Dense ANN) RRF Cross-Encoder Re-Ranking Threshold Filtering.




• Discusses relevance score cutoff policies (score thresholding vs. static top-k) to prevent noisy retrieval in critical domains.

	

20 pts




4. Context Packing & Engineering Mitigations

	

• Proposes concrete architectural mitigations to counteract attention loss (U-shaped edge packing, document delimiter tags, extractive context compression).




• Integrates prompt-engineering grounding techniques (citation extraction, source verification).

	

15 pts




5. Technical Diagrams & Artifact Quality

	

• Slide deck is polished, readable, professional, and submitted as a PDF.




• Includes at least 2–3 self-authored, high-clarity technical diagrams (U-shaped attention curve, Bi- vs. Cross-Encoder mechanics, edge-packing context layout).




• No uncredited internet screenshots, blurry graphics, or generic clipart.

	

15 pts




6. Professional Delivery & Strict Video Execution

	

• Adheres strictly to the 5:00 to 7:00 minute runtime window.




• Simultaneous screen share and webcam feed active throughout.




• Articulate, confident delivery simulating an engineering leadership presentation; maintains camera engagement without reading verbatim from slides.

	

10 pts




Total

		

100 pts

7. Submission Checklist Before Uploading
[ ] My video length is between 5:00 and 7:00 minutes (verified before uploading).
[ ] Both my face/webcam and my slides/screen are visible simultaneously throughout the entire video.
[ ] My YouTube video privacy setting is set to Unlisted or Public (not Private).
[ ] My slide deck is exported and uploaded as a clean PDF.
[ ] All architectural diagrams are original, self-authored, and properly labeled.
[ ] I explained the attention-level root causes of the U-shaped recall curve.
[ ] I clearly contrasted bi-encoders and cross-encoders with concrete architectural diagrams and latency/compute trade-offs.
[ ] I detailed the U-shaped edge-packing algorithm for laying out retrieved chunks inside the prompt context.
Availability Dates
Sep 28 to Dec 13
Sep 28 to Dec 13
Previous Module

---

## 1033338 — Tech Interview Prep: Tool Use Mechanics, Function Calling Protocols & The Client-Model Interaction Loop

- Canvas: https://canvas.seattlecolleges.edu/courses/46129/assignments/1033338
- Due: Sun Nov 15, 2026 11:59pm
- Available: Sep 28, 2026 12:00am until Dec 13, 2026 11:59pm
- Missing 

1. Context

In enterprise AI engineering, static conversational models are insufficient for real-world automation. Modern systems require models that act as intelligent decision engines capable of interacting with live databases, third-party APIs, code execution sandboxes, and enterprise microservices.

However, a fundamental misconception persists among junior developers: many assume that an LLM directly reaches out over the network to execute code. In reality, an LLM is an isolated next-token prediction engine with zero network connectivity or ambient execution privileges.

Tool use and function calling are deterministic software protocols mediated entirely by an application-layer runtime or host client. When standardized frameworks like Anthropic’s Model Context Protocol (MCP) or native provider APIs (OpenAI Function Calling, Gemini Tools) are integrated, the client acts as the orchestrator, state manager, and executor. Understanding how models decide when to invoke a tool, how they emit structured arguments, and how the multi-turn interaction loop resolves is critical for anyone building resilient agentic systems.

2. Objective

Demonstrate technical mastery of function calling, tool use, and protocol-level orchestration by:

Deconstructing how an LLM decides when to call a tool, examining fine-tuned tool-trigger tokens, system prompt injection of JSON schemas, and logit probability shifts between text responses versus tool-invocation payloads.
Explaining how an LLM formats tool arguments, detailing grammar-constrained decoding against JSON schemas, parameter type coercion, and syntax validation.
Mapping out the complete client-model interaction loop, from initial user prompt and schema injection to model emission of tool_calls, client-side dispatch/execution, result re-injection, and final synthesis.
Analyzing architectural standards and security boundaries, contrasting ad-hoc API integrations with standardized client-host-server architectures like the Model Context Protocol (MCP).
3. Deliverables

Students must submit the following artifacts to the course portal by the deadline:

Video Submission (YouTube Link): An unlisted or public YouTube link to your presentation recording.
Slide Deck Artifact (PDF): A single PDF export of your presentation slides (created via Google Slides, PowerPoint, Keynote, Pitch, Canva, etc.).
Self-Authored Technical Diagrams: Clean, original sequence and system architecture diagrams embedded directly inside your slide deck (authored using tools like Excalidraw, Draw.io, Mermaid.js, Lucidchart, etc.). Generic stock art, uncredited screenshots from documentation, or web graphics are strictly prohibited.
4. Video & Recording Specifications
Simultaneous Face + Screen: Both your presentation slides and your webcam feed must be clearly visible throughout the entire recording (e.g., recorded via Loom, OBS Studio, Zoom local recording, or Panopto). Ensure your camera overlay does not obscure slide text, schemas, or diagrams.
Strict Timing Window (5:00 to 7:00 minutes):
Presentations under 5:00 will be penalized for lacking technical depth.
Presentations exceeding 7:00 will receive an automatic timing penalty (-5 points per 30 seconds over 7:00; cutoff at 8:00).
Professional Delivery: Present as an Engineering Lead pitching a tool-integration architecture to an enterprise engineering review board.
Maintain consistent camera eye contact and project your voice clearly.
Use your visual diagrams as architectural anchors rather than reading text off slides.
5. Presentation Prompt & Recommended Slide Structure
Interview Prompt:

"How does an LLM know when and how to call an external tool? Describe the client-model interaction loop during function calling."

Recommended Slide Structure (5–6 Slides Total):
Slide 1: Title & The Architectural Illusion (~0:30)
Title: Demystifying Agentic Tool Execution: Attention Triggers, Schema Constraints & The Interaction Loop.
Speaker Info: Name, role/course, date.
Core Framing: Dispelling the "active executor" myth. LLMs do not run code; they emit structured text intents. The application runtime serves as the stateful engine.
Slide 2: The "When": Intent Detection & Tool Selection Mechanics (~1:30)
Technical Depth:
Schema Injection: How tool definitions (name, description, parameter JSON schemas) are translated into the model’s context window (either via specialized system prompt formatting or dedicated reserved tokens).
Attention & Semantic Routing: How attention mechanisms map the user’s natural language intent against semantic function descriptions.
Specialized Tokenization & Logit Shifting: Modern models fine-tuned with function-calling datasets emit special boundary tokens (e.g., <tool_call>, <function=...>, or provider-specific control tokens) that signal the runtime to intercept generation.
Tool Choice Modes: Contrasting auto (model decides autonomously), required/any (forces tool execution), and none (forces conversational output).
Required Visual Anchor: A diagram showing the context window layout: System Instructions Injected Tool JSON Schemas User Message Attention Activation triggering a specialized <tool_call> token instead of normal text tokens.
Slide 3: The "How": Argument Generation & Schema Conformance (~1:15)
Technical Depth:
Parameter Extraction: How the model extracts named entities and values from the conversation history and formats them into key-value pairs matching the schema.
Grammar-Constrained Decoding: How inference engines enforce JSON syntax validity and type safety (string, integer, boolean, enum) at the token logit level during argument generation.
Handling Ambiguity & Missing Parameters: When required fields are missing from user context—differentiating between model hallucination of defaults versus conversational clarification prompts.
Required Visual Anchor: A breakdown diagram mapping a tool JSON Schema definition (types, required fields, descriptions) to the generated output payload, showing the transition from unconstrained token generation to constrained JSON decoding.
Slide 4: The Client-Model Interaction Loop: End-to-End Walkthrough (~1:45)
Technical Depth:
Step-by-step trace of the complete cycle:
Turn 1 (Prompt & Schemas): Client sends conversation history + available tool schemas to the model API.
Turn 2 (Model Emission): Model halts standard generation and returns a completion with finish_reason: "tool_calls", containing function names and serialized JSON arguments.
Turn 3 (Client Interception & Execution): The host application intercepts the payload, validates parameters against local schemas (e.g., Pydantic), checks authorization/sandboxing, and executes the actual function (e.g., querying Postgres or executing a Python script).
Turn 4 (Tool Message Injection): Client captures the execution output and appends a message with role: "tool" (referencing the matching tool_call_id) to the conversation history.
Turn 5 (Final Synthesis): Client calls the model API again with the updated message array. The model ingests the raw execution result and generates a natural-language response or initiates a secondary tool call.
Required Visual Anchor: A detailed sequence diagram (Mermaid or UML style) tracing messages between three distinct entities: User, Client Runtime / Orchestrator, and LLM Provider API, showing state transitions and payload schemas at every step.
Slide 5: Standardizing Tool Protocols: Model Context Protocol (MCP) (~1:00)
Technical Depth:
The M×N Integration Problem: Why hardcoding custom function-calling wrappers for every tool across every client creates fragile, unmaintainable architecture.
The MCP Solution: Standardizing client-server boundaries via JSON-RPC 2.0.
Host Application (Client): Orchestrates LLM context, security gates, and UI (e.g., Claude Desktop, IDE extensions, custom agent runtimes).
MCP Server: Lightweight, modular programs exposing specific capabilities through three standardized primitives: Resources (data/files), Prompts (pre-built templates), and Tools (executable functions).
Security & Zero-Trust Execution: Transport mechanisms (stdio for local sandboxes, SSE for remote services) and maintaining the authorization boundary outside model control.
Required Visual Anchor: An architectural topology diagram illustrating the MCP ecosystem: Host Client acting as the central bridge between Foundation Models and multiple isolated MCP Servers (Local Filesystem, Postgres DB, GitHub API) via standardized JSON-RPC protocols.
Slide 6: Summary & Systems Engineering Takeaways (~0:30)
Key Takeaways: 3 core architectural rules (e.g., "The model emits intent, the client exercises authority; JSON schemas are contracts, not suggestions; protocol standardization like MCP prevents custom integration sprawl").
Q&A / Closing: Professional sign-off.
6. Grading Rubric (100 Points Total)

Category

	

Criteria & Performance Indicators

	

Points




1. Intent Detection & Tool Trigger Mechanics

	

• Clearly articulates that LLMs do not execute external code, but emit structured intent payloads.




• Explains the role of system prompt schema injection, attention routing, and special control tokens.




• Distinguishes between autonomous (auto) and forced (required) tool calling modes.

	

20 pts




2. Argument Generation & Schema Validation

	

• Details how models map user input to structured parameters based on JSON schemas.




• Explains grammar-constrained decoding mechanics and type enforcement during token generation.




• Analyzes model handling of missing or ambiguous parameters (hallucination vs. clarification).

	

20 pts




3. The Client-Model Interaction Loop

	

• Provides an exact, step-by-step breakdown of the multi-turn interaction cycle.




• Details role shifts (user assistant with tool_calls tool output assistant final synthesis).




• Correctly explains the role of finish_reason and unique tool_call_id reconciliation.

	

25 pts




4. Architectural Standardization & MCP

	

• Explains the architectural problem of ad-hoc function wrappers (MN complexity).




• Accurately details the Model Context Protocol (MCP) architecture (Host, Client, Server, and primitives: Resources, Prompts, Tools).




• Identifies security, sandboxing, and execution authority boundaries.

	

15 pts




5. Technical Diagrams & Artifact Quality

	

• Slide deck is polished, readable, professional, and submitted as a PDF.




• Includes at least 2–3 self-authored, high-clarity technical diagrams (token attention trigger, multi-turn sequence diagram, MCP topology).




• No uncredited internet screenshots, blurry graphics, or generic clipart.

	

10 pts




6. Professional Delivery & Strict Video Execution

	

• Adheres strictly to the 5:00 to 7:00 minute runtime window.




• Simultaneous screen share and webcam feed active throughout.




• Articulate, authoritative presentation simulating an engineering leadership pitch; avoids reading verbatim text off slides.

	

10 pts




Total

		

100 pts

7. Submission Checklist Before Uploading
[ ] My video length is between 5:00 and 7:00 minutes (verified before uploading).
[ ] Both my face/webcam and my slides/screen are visible simultaneously throughout the entire video.
[ ] My YouTube video privacy setting is set to Unlisted or Public (not Private).
[ ] My slide deck is exported and uploaded as a clean PDF.
[ ] All architectural diagrams are original, self-authored, and properly labeled.
[ ] I walked through the exact step-by-step sequence of the client-model interaction loop, including message roles and tool IDs.
[ ] I explained how Model Context Protocol (MCP) standardizes tool and resource integrations.
Availability Dates
Sep 28 to Dec 13
Sep 28 to Dec 13
Previous Module

---

## 1033339 — Tech Interview Prep: ReAct Loop Limitations, State Machines & Cycle Bounding

- Canvas: https://canvas.seattlecolleges.edu/courses/46129/assignments/1033339
- Due: Sun Nov 22, 2026 11:59pm
- Available: Sep 28, 2026 12:00am until Dec 13, 2026 11:59pm
- Missing 

1. Context

The ReAct (Reasoning + Acting) pattern remains one of the foundational building blocks of modern agentic workflows. By interleaving chain-of-thought scratchpads with tool invocation and observation steps, ReAct enables models to tackle multi-step problems dynamically.

However, naive implementations—such as wrapping a ReAct agent in an unconstrained while True loop—break down under production workloads:

Compounding Context Exhaustion: Each cycle appends thought traces and tool outputs into an expanding prompt, accelerating token costs and degrading attention.
Semantic Goal Drift: Without deterministic state tracking, models lose focus on the original goal after unexpected tool responses.
Infinite Hallucinated Loops: Facing ambiguous errors, models frequently fall into repetitive loops, calling the same failing tool with identical arguments or rationalizing fake successes.

In a technical interview for a Senior Agentic Systems Engineer, Staff AI Architect, or Autonomous Systems Lead, candidates must demonstrate how to transition from brittle prompt-based loops to robust, deterministic state machines (such as Finite State Machines or Directed Acyclic/Cyclic State Graphs like LangGraph) equipped with strict cycle bounding and circuit breakers.

2. Objective

Demonstrate technical mastery of autonomous agent architectures, control flow stability, and failure mitigation by:

Deconstructing the architectural and cognitive limitations of standard ReAct loops (semantic drift, compounding context growth, repetitive tool hallucination, and lack of global convergence criteria).
Explaining how deterministic State Machines and State Graphs (e.g., FSMs, graph-based runtimes) replace unconstrained loops with explicit states, deterministic transitions, and global state persistence.
Formulating engineering controls to guarantee loop termination and cost containment using cycle bounds, circuit breakers, idempotency keys, and tool call payload hashing.
Designing enterprise recovery patterns, including graceful degradation, human-in-the-loop (HITL) checkpoints, and dead-letter state rollbacks.
3. Deliverables

Students must submit the following artifacts to the course portal by the deadline:

Video Submission (YouTube Link): An unlisted or public YouTube link to your presentation recording.
Slide Deck Artifact (PDF): A single PDF export of your presentation slides (created via Google Slides, PowerPoint, Keynote, Pitch, Canva, etc.).
Self-Authored Technical Diagrams: Clean, original system and state machine diagrams embedded directly inside your slide deck (authored using tools like Excalidraw, Draw.io, Mermaid.js, Lucidchart, etc.). Generic stock art, uncredited screenshots from documentation, or web graphics are strictly prohibited.
4. Video & Recording Specifications
Simultaneous Face + Screen: Both your presentation slides and your webcam feed must be clearly visible throughout the entire recording (e.g., recorded via Loom, OBS Studio, Zoom local recording, or Panopto). Ensure your camera overlay does not obscure slide text, state diagrams, or equations.
Strict Timing Window (5:00 to 7:00 minutes):
Presentations under 5:00 will be penalized for lacking technical depth.
Presentations exceeding 7:00 will receive an automatic timing penalty (-5 points per 30 seconds over 7:00; cutoff at 8:00).
Professional Delivery: Present as an Engineering Lead pitching a control flow and agent reliability architecture to an enterprise engineering review board.
Maintain consistent camera eye contact and project your voice clearly.
Use your visual diagrams as architectural anchors rather than reading text off slides.
5. Presentation Prompt & Recommended Slide Structure
Interview Prompt:

"What are the limitations of standard ReAct loops, and how do state machines and cycle bounds prevent infinite hallucinated execution paths?"

Recommended Slide Structure (5–6 Slides Total):
Slide 1: Title & The Autonomous Control Problem (~0:30)
Title: Beyond Naive ReAct: Deterministic State Machines, Cycle Bounds & Agent Containment.
Speaker Info: Name, role/course, date.
Core Problem Statement: Why unconstrained ReAct loops fail in enterprise production environments. The fundamental shift from "prompt-driven autonomy" to "state-machine-governed execution."
Slide 2: Anatomical Breakdown of Naive ReAct Failures (~1:30)
Technical Depth:
The ReAct Loop Mechanism: The cycle of Thought Action Observation.
Failure Mode 1: Context Window Bloat & Cost Compounding: Linear growth of conversational tokens per cycle causing quadratic attention overhead, latency spikes, and cache evictions.
Failure Mode 2: The Hallucinated Execution Trap: What happens when a tool returns an error code (e.g., 404 or validation failure). Instead of terminating, the model hallucinates a workaround or generates a synthetic "observation" asserting the action succeeded.
Failure Mode 3: Semantic Goal Drift: After 4–5 iterations, the model over-indexes on recent tool feedback, drifting away from the original user objective.
Required Visual Anchor: A self-authored diagram illustrating the failure dynamics of a naive ReAct while-loop: expanding context buffer, error feedback loops, and semantic drift away from the root objective.
Slide 3: Architecting Control: State Machines & Graph Runtimes (~1:30)
Technical Depth:
FSMs and State Graphs (e.g., LangGraph): Replacing open-ended string concatenation with explicit state schemas (TypedDict or Pydantic models holding current context, retry counters, and memory).
Separation of Concerns:
Nodes: Pure functions or bounded model invocations executing distinct duties (Planner, Executor, Critic, Formatter).
Edges / Conditional Routers: Programmatic, deterministic conditional branches (should_continue(), route_on_error()) that evaluate structured flags, rather than letting the LLM dictate control flow.
State Checkpointing & Durability: Persisting graph state into durable stores (Postgres, Redis) to allow time-travel debugging and pause-and-resume workflows.
Required Visual Anchor: A clean state machine / graph diagram showing distinct nodes (PLAN, EXECUTE_TOOL, EVALUATE, HUMAN_REVIEW, END) with explicit conditional edges, error fallback branches, and state persistence boundaries.
Slide 4: Deterministic Guardrails: Cycle Bounding & Loop Breaking (~1:30)
Technical Depth:
Cycle Bounding vs. Global Timeouts: Why a simple max_iterations = 10 is necessary but insufficient.
Tool Execution Fingerprinting (Payload Hashing):
Computing SHA-256 hashes of (tool_name, normalized_arguments) per call.
Maintaining a sliding window of recent tool call hashes. If the hash matches within N steps, trigger an immediate circuit-breaker trip rather than re-executing.
Semantic Loop Detection: Running lightweight embedding or heuristic checks across consecutive thoughts to flag cognitive circularity.
Velocity & Budget Circuit Breakers: Real-time token rate limits and hard session spending ceilings enforced by the execution engine, not the model.
Required Visual Anchor: A systems diagram detailing the middleware interceptor: Tool Call Event Hash Computation Cycle/Repeat Detector [Pass: Execute Tool] OR [Trip: Circuit Breaker Activated State Machine Error Transition].
Slide 5: Production Recovery & Resilient Fallback Strategies (~0:45)
Technical Depth:
Graceful Degradation: When cycle bounds are reached or circuit breakers trip, transition to a DEGRADED_COMPLETION state providing best-effort answers along with diagnostic failure metadata.
Human-in-the-Loop (HITL) Escalation: Halting the execution graph, generating an approval ticket, and surfacing the execution trace to a human operator before resuming.
Rollback & Compensating Transactions: Triggering undo actions (e.g., reverting an unfinished database draft or rolling back a branch) when an agent fails mid-workflow.
Required Visual Anchor: An architectural sequence diagram showing a tripped circuit breaker escalating to a Human Review Queue and executing compensating rollback transactions.
Slide 6: Summary & Systems Architecture Takeaways (~0:15)
Key Takeaways: 3 core architectural rules (e.g., "Never trust an LLM to manage its own while-loop; control flow belongs in code, reasoning belongs in the model; hash tool payloads to kill loops before they drain the budget").
Q&A / Closing: Professional sign-off.
6. Grading Rubric (100 Points Total)

Category

	

Criteria & Performance Indicators

	

Points




1. ReAct Limitations & Failure Mode Analysis

	

• Clearly deconstructs the mechanics of naive ReAct loops (Thought Action Observation).




• Accurately details root causes of failure: context bloat, token cost compounding, repetitive execution traps, and semantic goal drift.




• Explains why models cannot reliably self-terminate when experiencing compounding errors.

	

20 pts




2. State Machine & Graph-Based Architecture

	

• Proposes concrete architectural alternatives to open-ended while-loops (FSMs, directed state graphs).




• Clearly distinguishes between computational nodes (pure functions/LLM tasks) and programmatic conditional edges/routing.




• Explains state persistence and schema-enforced context management across transitions.

	

20 pts




3. Cycle Bounding, Hashing & Circuit Breakers

	

• Details deterministic containment strategies beyond naive iteration counts.




• Explains tool call payload hashing (SHA-256) and sliding-window repeat detection.




• Outlines token velocity limits and hard financial/session-level circuit breakers.

	

25 pts




4. Enterprise Fallback & Recovery Strategies

	

• Details production recovery patterns: graceful degradation, state rollbacks, and compensating transactions.




• Accurately integrates human-in-the-loop (HITL) pause-and-resume workflows upon circuit breaker trips.

	

15 pts




5. Technical Diagrams & Artifact Quality

	

• Slide deck is polished, readable, professional, and submitted as a PDF.




• Includes at least 2–3 self-authored, high-clarity technical diagrams (naive ReAct failure flow, state machine topology, payload-hashing circuit breaker).




• No uncredited internet screenshots, blurry graphics, or generic clipart.

	

10 pts




6. Professional Delivery & Strict Video Execution

	

• Adheres strictly to the 5:00 to 7:00 minute runtime window.




• Simultaneous screen share and webcam feed active throughout.




• Articulate, authoritative presentation simulating an engineering leadership pitch; avoids reading verbatim text off slides.

	

10 pts




Total

		

100 pts

7. Submission Checklist Before Uploading
[ ] My video length is between 5:00 and 7:00 minutes (verified before uploading).
[ ] Both my face/webcam and my slides/screen are visible simultaneously throughout the entire video.
[ ] My YouTube video privacy setting is set to Unlisted or Public (not Private).
[ ] My slide deck is exported and uploaded as a clean PDF.
[ ] All architectural diagrams are original, self-authored, and properly labeled.
[ ] I explained both the cognitive/prompt-level limitations of ReAct and the systems/runtime mitigations (state machines, tool hashing, circuit breakers).
[ ] I demonstrated how programmatic state transitions isolate errors and prevent infinite execution paths.
Availability Dates
Sep 28 to Dec 13
Sep 28 to Dec 13
Previous Module

---

## 1033340 — Tech Interview Prep: Multi-Agent Architecture & Context-Efficient State Orchestration

- Canvas: https://canvas.seattlecolleges.edu/courses/46129/assignments/1033340
- Due: Sun Nov 29, 2026 11:59pm
- Available: Sep 28, 2026 12:00am until Dec 13, 2026 11:59pm
- Missing 

1. Context

As enterprise AI systems scale beyond single-agent loops, organizations deploy specialized multi-agent systems (MAS) to resolve complex workflows like customer support escalations. In these architectures, specialized agents (e.g., Triage, Billing/Refunds, Technical Diagnostics, Tier-3 Engineering Escalation, and Customer Comms) collaborate to resolve customer issues.

However, a naive multi-agent implementation introduces severe architectural pitfalls:

Context Explosion & Quadratic Cost Scaling: Passing the raw, cumulative conversation history and complete tool execution scratchpads between every agent causes prompt tokens to compound exponentially on every hop (O(NM) token bloat).
Attention Pollution & Cognitive Distraction: Downstream specialized agents get flooded with irrelevant upstream conversational noise, increasing hallucination rates and tool invocation errors.
Loss of Global State Coherence: Without deterministic schemas, shared state becomes fragmented across agents, causing duplicated API calls, conflicting decisions, and broken user promises.

In a technical systems design interview for a Staff AI Architect or Principal Agentic Systems Engineer, candidates must demonstrate how to design an event-driven multi-agent orchestration topology that maintains strict least-privilege context isolation and uses state externalization patterns to keep token costs and latency predictable.

2. Objective

Demonstrate technical mastery of multi-agent orchestration, communication topologies, and context-efficient state management by:

Designing an enterprise-grade multi-agent architecture for customer support escalations, selecting and justifying an orchestration pattern (e.g., Hierarchical Supervisor/Orchestrator vs. Choreographed State Graph).
Deconstructing the mechanics of context explosion and presenting production-grade context-pruning patterns: blackboard architectures, state externalization with pointer references (claim-check pattern), and agent-specific projection schemas.
Specifying a deterministic global state schema that segregates ephemeral agent scratchpads from immutable transactional state and customer-facing artifacts.
Implementing operational controls: concurrency management, idempotency guarantees, rollback strategies, and human-in-the-loop (HITL) handoff protocols.
3. Deliverables

Students must submit the following artifacts to the course portal by the deadline:

Video Submission (YouTube Link): An unlisted or public YouTube link to your presentation recording.
Slide Deck Artifact (PDF): A single PDF export of your presentation slides (created via Google Slides, PowerPoint, Keynote, Pitch, Canva, etc.).
Self-Authored Technical Diagrams: Clean, original system and architectural diagrams embedded directly inside your slide deck (authored using tools like Excalidraw, Draw.io, Mermaid.js, Lucidchart, etc.). Generic stock art, uncredited screenshots from documentation, or web graphics are strictly prohibited.
4. Video & Recording Specifications
Simultaneous Face + Screen: Both your presentation slides and your webcam feed must be clearly visible throughout the entire recording (e.g., recorded via Loom, OBS Studio, Zoom local recording, or Panopto). Ensure your camera overlay does not obscure slide text, schemas, or diagrams.
Strict Timing Window (5:00 to 7:00 minutes):
Presentations under 5:00 will be penalized for lacking technical depth.
Presentations exceeding 7:00 will receive an automatic timing penalty (-5 points per 30 seconds over 7:00; cutoff at 8:00).
Professional Delivery: Present as an Engineering Lead pitching a data persistence and agent coordination strategy to an enterprise architecture review board.
Maintain consistent camera eye contact and project your voice clearly.
Use your visual diagrams as architectural anchors rather than reading text off slides.
5. Presentation Prompt & Recommended Slide Structure
Interview Prompt:

"Design a multi-agent system to automate customer support escalations. How do you pass state between agents without exploding context window costs?"

Recommended Slide Structure (5–6 Slides Total):
Slide 1: Title & Architectural Problem Framing (~0:30)
Title: Scaling Multi-Agent Systems: Context-Isolated Orchestration & Enterprise Support Escalations.
Speaker Info: Name, role/course, date.
The Core Engineering Challenge: Why naive multi-agent collaboration triggers O(NM) token compounding and attention saturation. Framing the transition from "shared conversational blobs" to "pointer-based state externalization."
Slide 2: Multi-Agent System Architecture & Orchestration Topology (~1:30)
Technical Depth:
Define the multi-agent ensemble for customer support:
Triage / Routing Agent: Intent classification, sentiment/SLA extraction, PII masking.
Billing & Account Agent: Interfaces with Stripe/Chargebee and account data stores.
Technical Diagnostics Agent: Queries system telemetry, error logs, and RAG knowledge bases.
Supervisor / Orchestrator Agent: Enforces policy, manages sub-agent delegation, and verifies resolution criteria.
Customer Comms / Synthesis Agent: Drafts unified, empathetic end-user responses.
Topological Selection: Justify choosing a Hierarchical Supervisor Pattern or a State-Graph Router over an unconstrained peer-to-peer mesh (swarm), detailing failure isolation and deterministic routing advantages.
Required Visual Anchor: A complete multi-agent system architecture diagram illustrating the agents, their specific tool boundaries, and communication paths mediated by a central Supervisor or state-graph engine.
Slide 3: The Context Explosion Dilemma & Mathematical Impact (~1:15)
Technical Depth:
The Naive Approach (Cumulative History Forwarding): Each agent appends its thoughts, intermediate tool outputs, and raw JSON payloads into a global message array passed to the next agent.
Mathematical Breakdown:
If Agent 1 produces 1,500 tokens of raw SQL logs and Agent 2 consumes 2,000 tokens analyzing error traces, Agent 3 ingests 3,500 tokens before generating its first word.
Over an 8-turn escalation loop across 4 agents, input token consumption grows super-linearly, leading to latency spikes (high TTFT), cache thrashing, and high inference costs.
Cognitive Degradation: How irrelevant raw technical traces injected into the Customer Comms Agent cause format drift, hallucinated internal jargon in user emails, and loss of empathy.
Required Visual Anchor: A comparative chart/graph contrasting token growth per turn in a naive "Cumulative Context" model (O(N2) trajectory) versus an optimized "Externalized State" model (O(1) constant context baseline).
Slide 4: Solving the Cost Trap: State Externalization & The Claim-Check Pattern (~1:30)
Technical Depth:
The Blackboard / Shared Database Pattern:
Offload bulky data (raw tool responses, SQL tables, log dumps) to an external persistence layer (e.g., Redis, PostgreSQL, or DynamoDB).
The Claim-Check Pattern (Pointer Passing):
Agents do not pass raw data to each other; they pass a lightweight pointer or session token (artifact_id: "diag_trace_98234").
Sub-agents only pull specific fields they have permissions to inspect.
Context Projection & Agent-Specific Views:
Defining strict projection schemas per agent:
Billing Agent receives: ticket_summary, customer_tier, invoice_ids.
Comms Agent receives: resolution_status, refund_amount, next_steps_summary (no raw SQL/tool logs).
Differential Context / Semantic Compaction:
Using deterministic summarization nodes or micro-SLMs to generate 3-bullet structured handoff notes rather than full scratchpad histories.
Required Visual Anchor: A systems sequence and data-flow diagram showing: Agent A generating data Persisting raw payload to Redis/Postgres Emitting lightweight metadata pointer State Manager projecting down-scoped payload Agent B consuming only its required fields.
Slide 5: Schema Design, Concurrency & Deterministic Guardrails (~1:15)
Technical Depth:
The Global State Machine Schema (e.g., Pydantic / TypedDict):
Segregating state into: shared_metadata (ticket ID, SLA tier, customer ID), agent_artifacts (structured outputs keyed by agent), and ephemeral_scratchpad (cleared on handoff).
Concurrency & Race Conditions:
Handling parallel sub-agent fan-out (e.g., Billing and Diagnostics running concurrently) using atomic state reducers or append-only event sourcing to avoid state overwriting.
Human-in-the-Loop (HITL) Handoff:
Circuit breakers triggering automated human escalations: financial thresholds (refund > $250), sentiment degradation, or unresolved loops hitting cycle limits.
Required Visual Anchor: A structured data schema diagram (Pydantic style) detailing the exact segregation of global state, showing how ephemeral scratchpads are pruned while immutable facts and pointers persist.
Slide 6: Summary & Systems Engineering Takeaways (~0:30)
Key Takeaways: 3 core architectural rules (e.g., "Pass pointers, not payloads; isolate context to maintain agent attention; manage multi-agent coordination with deterministic schemas, not open conversational prompts").
Q&A / Closing: Professional sign-off.
6. Grading Rubric (100 Points Total)

Category

	

Criteria & Performance Indicators

	

Points




1. Multi-Agent System Topology & Role Specialization

	

• Designs a production-ready multi-agent escalation architecture with well-defined agent boundaries (Triage, Billing, Diagnostics, Supervisor, Comms).




• Justifies the choice of orchestration pattern (Hierarchical Supervisor or State Graph) over uncontrolled peer swarms.




• Clearly maps out tool permissions and scopes per agent.

	

20 pts




2. Context Explosion & Cost Mechanics Analysis

	

• Accurately calculates and articulates the mechanics of context bloat and cost compounding in multi-agent handoffs.




• Connects bloated context windows to degraded model attention, increased Time-to-First-Token (TTFT), and semantic confusion.




• Quantifies the difference between cumulative history and pruned state handoffs.

	

20 pts




3. State Externalization & Context-Pruning Patterns

	

• Details the implementation of the Claim-Check Pattern / Blackboard Architecture using external persistence (Redis/Postgres).




• Proposes concrete context projection methods (passing tailored schemas/summaries instead of raw tool outputs).




• Explains ephemeral scratchpad pruning across agent handoffs.

	

25 pts




4. Schema Governance, Concurrency & Enterprise Controls

	

• Designs a strongly typed global state schema (e.g., Pydantic) with clear boundary segregation.




• Addresses concurrency risks during parallel agent execution (fan-out/fan-in, atomic reducers).




• Integrates robust Human-in-the-Loop (HITL) escalation gates and financial/security circuit breakers.

	

15 pts




5. Technical Diagrams & Artifact Quality

	

• Slide deck is polished, readable, professional, and submitted as a clean PDF.




• Includes at least 2–3 self-authored, high-clarity technical diagrams (multi-agent topology, claim-check data flow, state machine schema).




• No uncredited internet screenshots, blurry graphics, or generic clipart.

	

10 pts




6. Professional Delivery & Strict Video Execution

	

• Adheres strictly to the 5:00 to 7:00 minute runtime window.




• Simultaneous screen share and webcam feed active throughout.




• Articulate, confident delivery simulating an engineering leadership presentation; maintains camera engagement without reading verbatim from slides.

	

10 pts




Total

		

100 pts

7. Submission Checklist Before Uploading
[ ] My video length is between 5:00 and 7:00 minutes (verified before uploading).
[ ] Both my face/webcam and my slides/screen are visible simultaneously throughout the entire video.
[ ] My YouTube video privacy setting is set to Unlisted or Public (not Private).
[ ] My slide deck is exported and uploaded as a clean PDF.
[ ] All architectural diagrams are original, self-authored, and properly labeled.
[ ] I demonstrated how to pass state using pointers / the claim-check pattern rather than forwarding raw conversational histories.
[ ] I detailed a concrete global state schema and explained how to prune intermediate agent scratchpads to protect token budgets.
Availability Dates
Sep 28 to Dec 13
Sep 28 to Dec 13
Previous Module

---

## 1033341 — Tech Interview Prep: Vision-Language Model Tokenization & Real-Time Speech-to-Speech Streaming Architectures

- Canvas: https://canvas.seattlecolleges.edu/courses/46129/assignments/1033341
- Due: Sun Dec 6, 2026 11:59pm
- Available: Sep 28, 2026 12:00am until Dec 13, 2026 11:59pm
- Missing 

1. Context

Modern generative AI is transitioning from text-only interfaces toward real-time multimodal interaction. Systems must perceive visual environments (screen frames, camera feeds, documents) and converse with users across natural voice channels. However, multimodality introduces severe computational, architectural, and latency bottlenecks:

The Visual Ingestion Bottleneck: Vision models do not process images as scalar pixels; they patchify, encode, and project visual features into the language model's embedding space. A single high-resolution image or video feed can emit hundreds or thousands of visual tokens, saturating context windows, expanding the Key-Value (KV) cache, and causing Time-to-First-Token (TTFT) latency spikes.
The Speech Latency Trap: Cascaded voice pipelines—Automatic Speech Recognition (ASR) LLM generation Text-to-Speech (TTS)—compound latency across serial serialization boundaries. A 300 ms ASR delay + 800 ms LLM TTFT + 400 ms TTS synthesis yields a conversational latency exceeding 1,500 ms, destroying natural human turn-taking dynamics (which demand <300 ms responsiveness).

In technical interviews for Senior Multimodal AI Engineers, Real-Time Audio Systems Architects, and Applied AI Leads, candidates must demonstrate how Vision-Language Models (VLMs) convert continuous pixel matrices into discrete embedding tokens and how to architect end-to-end, ultra-low-latency Speech-to-Speech (S2S) streaming runtimes.

2. Objective

Demonstrate technical mastery of multimodal tokenization, cross-modal alignment, and real-time streaming architectures by:

Deconstructing the end-to-end ingestion pipeline of Vision-Language Models (VLMs): Patch extraction (PP grids), Vision Transformer (ViT) feature encoding, spatial/resampling projection layers (MLPs, Perceiver resamplers, or Cross-Attention), and token concatenation inside the decoder context window.
Analyzing computational trade-offs in visual tokenization: Token counts vs. image resolution (fixed patchification vs. dynamic tiling/AnyRes), spatial downsampling, and KV cache memory bloat.
Contrasting Cascaded Voice Architectures (Chunked ASR Streaming LLM Streaming TTS) with Native Speech-to-Speech Omni Models (audio discrete neural codec tokens, e.g., EnCodec/Mimi/SNAC, and Thinker-Talker dual-transformer architectures).
Designing an end-to-end, low-latency streaming infrastructure addressing network transport (WebRTC / bidirectional WebSockets), speculative voice generation, early interruption detection (Voice Activity Detection / VAD), and turn-taking latency budgets under 300 ms.
3. Deliverables

Students must submit the following artifacts to the course portal by the deadline:

Video Submission (YouTube Link): An unlisted or public YouTube link to your presentation recording.
Slide Deck Artifact (PDF): A single PDF export of your presentation slides (created via Google Slides, PowerPoint, Keynote, Pitch, Canva, etc.).
Self-Authored Technical Diagrams: Clean, original system and architectural diagrams embedded directly inside your slide deck (authored using tools like Excalidraw, Draw.io, Mermaid.js, Lucidchart, etc.). Generic stock art, uncredited screenshots from documentation, or web graphics are strictly prohibited.
4. Video & Recording Specifications
Simultaneous Face + Screen: Both your presentation slides and your webcam feed must be clearly visible throughout the entire duration of the recording (e.g., recorded via Loom, OBS Studio, Zoom local recording, or Panopto). Ensure your camera overlay does not obscure slide text, equations, or diagrams.
Strict Timing Window (5:00 to 7:00 minutes):
Presentations under 5:00 will be penalized for lacking technical depth.
Presentations exceeding 7:00 will receive an automatic timing penalty (-5 points per 30 seconds over 7:00; cutoff at 8:00).
Professional Delivery: Present as an Engineering Lead pitching a multimodal data ingestion and streaming audio strategy to an executive architecture review board.
Maintain consistent camera eye contact and project your voice clearly.
Walk through system flows using diagrams as visual anchors rather than reading text off slides.
5. Presentation Prompt & Recommended Slide Structure
Interview Prompt:

"How do vision-language models ingest image data alongside text tokens, and how do you optimize latency for real-time speech-to-speech workflows?"

Recommended Slide Structure (5–6 Slides Total):
Slide 1: Title & Architectural Overview (~0:30)
Title: Multimodal Systems Engineering: VLM Token Alignment & Ultra-Low-Latency Audio Streaming.
Speaker Info: Name, role/course, date.
Roadmap: Framing the dual-pillar discussion:
The VLM Ingestion Pipeline: Pixels Patches ViT Embeddings Linear/MLP Projection Text-Visual Attention.
The Speech-to-Speech Latency Challenge: The human conversational threshold (<300 ms) vs. the cascaded pipeline lag.
Architectural Solutions: Native Audio Codecs, Streaming Pipelines & Speculative Interruption Handling.
Slide 2: VLM Mechanics: From 2D Pixels to 1D Embedding Tokens (~1:30)
Technical Depth:
Patchification: Dividing an image HWC into a grid of non-overlapping patches PP (e.g., 1414 or 1616), yielding N=(HW)/P2 patches.
Vision Encoder (ViT): Flattening patches, applying linear projection, adding 2D positional embeddings, and passing through a Vision Transformer (e.g., CLIP ViT, SigLIP) to extract dense visual representations.
The Cross-Modal Projector / Connector:
Linear / Multi-Layer Perceptron (MLP): Projects visual feature dimension dv into language model embedding dimension dt (e.g., LLaVA).
Resamplers / Spatial Pooling: Downsampling token grids (e.g., 2×2 pixel unshuffle or Perceiver Resampler) to compress hundreds of patches into a compact token budget.
Unified Attention: Inserting visual tokens into the sequence with explicit delimiter tokens (e.g., <image> [visual tokens] </image>) and concatenating with tokenized text embeddings.
Required Visual Anchor: A self-authored architectural diagram tracing an image from raw RGB pixels 1414 patch grid ViT feature blocks Projection Adapter Interleaved token sequence $[w_{\text{sys}}, \text{<image>}, v_1, \dots, v_n, \text{</image>}, w_{\text{user}}]$ entering the autoregressive decoder.
Slide 3: Visual Resolution Strategies & Computational Bounds (~1:00)
Technical Depth:
Fixed Resolution vs. Dynamic Tiling (AnyRes):
Why resizing high-resolution documents to 336336 blurs text and fine detail.
Dynamic Tiling: Slicing arbitrary aspect ratios into multiple native resolution crops plus a global thumbnail overview (e.g., 4 sub-image tiles + 1 global overview = 5576 tokens).
The VRAM & TTFT Cost:
How high visual token counts explode the prefill phase (TTFT), saturate GPU memory bandwidth, and displace conversational history in the KV cache.
Mitigations: Visual token pruning, token merging (ToMe), and hierarchical vision encoders.
Required Visual Anchor: A diagram illustrating Dynamic Tiling / AnyRes (splitting a high-res document into localized grids + a downscaled global thumbnail) mapped to the resulting token budget impact.
Slide 4: Real-Time Voice: Cascaded Pipelines vs. Native S2S (~1:45)
Technical Depth:
The Conversational Latency Budget: Human conversations average a 200–300 ms response gap. A latency >500 ms feels robotic; >1000 ms leads to user collisions.
Architecture A: Cascaded Pipeline (ASR LLM TTS):
Bottlenecks: Serial latency accumulation, loss of paralinguistic tone (emotion, cadence, whisper), and text serialization boundaries.
Optimizations: Chunked streaming ASR (emitting partial transcriptions every 100 ms), early LLM speculative prefill, and sentence-boundary/token-chunk streaming to a low-latency neural TTS engine.
Architecture B: Native End-to-End Speech-to-Speech (Omni Models):
Converting raw audio waveforms into discrete acoustic/semantic tokens using Neural Audio Codecs (e.g., EnCodec, Mimi, SNAC, SoundStream).
Dual-Transformer / Thinker-Talker Architecture: A core reasoning LLM ("Thinker") predicts semantic tokens, while an autoregressive streaming decoder ("Talker") generates multi-codebook acoustic tokens in parallel, bypassing text token serialization entirely.
Required Visual Anchor: A dual-track latency and system comparison diagram: (Top) The Cascaded Pipeline with cumulative latency markers (ASR + LLM TTFT + TTS) vs. (Bottom) Native End-to-End Audio Codec Streaming (Thinker-Talker continuous audio token streaming).
Slide 5: Real-Time Streaming Infrastructure & Turn-Taking Optimization (~1:15)
Technical Depth:
Transport Layer: Why standard HTTP polling and SSE fail; using WebRTC (UDP-based RTP media streams) for raw bidirectional audio packets to avoid TCP head-of-line blocking, with WebSocket control channels.
Voice Activity Detection (VAD) & Low-Latency Interruption (Barge-In):
Running lightweight client-side or edge VAD (e.g., Silero VAD) with 20–50 ms window buffers.
Immediate cancellation: When user speech is detected mid-response, the client sends an instant abort packet, server-side inference halts, KV caches for the canceled generation are truncated, and audio playback buffers are flushed immediately.
Speculative Audio Prefill: Initiating token generation on tentative ASR outputs before final turn-end detection (endpointing).
Required Visual Anchor: An end-to-end network and event-driven runtime sequence diagram showing: User Audio Stream (WebRTC) Server VAD Streaming Model Audio Codec Synthesizer Playback Buffer, highlighting the "Barge-In Interruption Event" that halts the loop.
Slide 6: Summary & Systems Engineering Takeaways (~0:30)
Key Takeaways: 3 core architectural rules (e.g., "Visual tokens are budgeted bandwidth, not free inputs; cross-modal projection determines visual fidelity; sub-300ms voice requires native audio tokens, WebRTC transport, and aggressive barge-in interruption").
Q&A / Closing: Professional sign-off.
6. Grading Rubric (100 Points Total)

Category

	

Criteria & Performance Indicators

	

Points




1. VLM Patch Ingestion & Projection Mechanics

	

• Explains the step-by-step mathematical and architectural translation of pixels to tokens (PP patching, ViT embedding, positional encoding).




• Correctly details the role and mechanics of projection layers (Linear/MLP vs. Resamplers).




• Accurately explains how visual tokens interleave with text tokens in the decoder's unified context window.

	

20 pts




2. Visual Resolution Trade-offs & Token Budgeting

	

• Details the trade-offs between static resizing and dynamic tiling (AnyRes).




• Analyzes the architectural consequences of high visual token counts: VRAM consumption, Time-to-First-Token (TTFT) degradation, and KV cache scaling.




• Mentions spatial downsampling and token reduction strategies.

	

15 pts




3. Cascaded vs. Native Speech-to-Speech Architecture

	

• Concretely contrasts traditional cascaded pipelines (ASR LLM TTS) with native end-to-end audio models.




• Accurately explains neural audio codecs (discrete acoustic/semantic tokens) and dual-model architectures (e.g., Thinker-Talker).




• Explains why native models preserve paralinguistic nuance and eliminate text serialization boundaries.

	

20 pts




4. Real-Time Streaming Infrastructure & Turn-Taking

	

• Outlines production networking protocols (WebRTC vs. WebSockets/SSE) to prevent head-of-line blocking.




• Designs robust interruption/barge-in mechanisms (VAD, instant generation cancel, KV cache pruning, buffer flush).




• Analyzes conversational latency budgets (<300 ms SLA).

	

20 pts




5. Technical Diagrams & Artifact Quality

	

• Slide deck is polished, readable, professional, and submitted as a PDF.




• Includes at least 2–3 self-authored, high-clarity technical diagrams (VLM tokenization flow, Cascaded vs. Native S2S comparison, WebRTC barge-in state flow).




• No uncredited internet screenshots, blurry graphics, or generic clipart.

	

15 pts




6. Professional Delivery & Strict Video Execution

	

• Adheres strictly to the 5:00 to 7:00 minute runtime window.




• Simultaneous screen share and webcam feed active throughout.




• Articulate, confident delivery simulating an engineering leadership presentation; maintains camera engagement without reading verbatim from slides.

	

10 pts




Total

		

100 pts

7. Submission Checklist Before Uploading
[ ] My video length is between 5:00 and 7:00 minutes (verified before uploading).
[ ] Both my face/webcam and my slides/screen are visible simultaneously throughout the entire video.
[ ] My YouTube video privacy setting is set to Unlisted or Public (not Private).
[ ] My slide deck is exported and uploaded as a clean PDF.
[ ] All architectural diagrams are original, self-authored, and properly labeled.
[ ] I explained both the pixel-to-token VLM ingestion pipeline (ViT + Projector) and the real-time speech latency optimization strategies.
[ ] I addressed barge-in/interruption handling, audio codecs, and network transport (WebRTC) for real-time conversational agents.
Availability Dates
Sep 28 to Dec 13
Sep 28 to Dec 13
Previous Module

---

## 1033342 — Tech Interview Prep: Evaluating Non-Deterministic Systems & LLM-as-a-Judge Failure Modes

- Canvas: https://canvas.seattlecolleges.edu/courses/46129/assignments/1033342
- Due: Sun Dec 13, 2026 11:59pm
- Available: Sep 28, 2026 12:00am until Dec 13, 2026 11:59pm
- Missing 100 Points Possible

1. Context

In traditional software engineering, test suites rely on deterministic unit tests with exact assertions (assert response.status == 200, assert calculate_tax(100) == 8.25). In generative AI and agentic software, evaluation shifts from binary equality to probabilistic assessment. Many enterprise workloads—such as creative copywriting, complex multi-document summarization, conversational support, open-ended code generation, and multi-step reasoning—have no single deterministic "ground truth" answer. Two completely different textual responses can both be correct, high quality, and contextually aligned.

To evaluate non-deterministic tasks at scale without the latency and cost of human annotators, the industry has widely adopted LLM-as-a-Judge architectures. In this paradigm, an automated pipeline routes production outputs to a secondary evaluator model (often a frontier model) guided by an evaluation rubric.

However, LLM-as-a-Judge systems introduce systematic vulnerabilities:

Position Bias: In pairwise comparisons, judges systematically favor whichever candidate appears first (or last) in the prompt, independent of quality.
Verbosity Bias: Evaluator models heavily favor longer, elaborately padded responses over concise, accurate ones.
Self-Enhancement / Egocentric Bias: Models systematically rate outputs generated by their own model family higher than outputs from competing models.
Alignment Calibration & Drift: The judge model itself can drift across versions, experience cognitive fatigue across long context windows, and suffer from prompt-injection vulnerabilities inside the evaluation loop.

In technical interviews for Senior AI Reliability Engineers, LLMOps Architects, and Applied AI Leads, candidates must demonstrate how to construct multi-layered evaluation harnesses that combine reference-free heuristics, component-level assertions, rubric-constrained LLM judges, and statistical debiasing techniques.

2. Objective

Demonstrate technical mastery of non-deterministic LLM evaluation architectures and automated judge calibration by:

Formulating a comprehensive evaluation strategy for open-ended, non-deterministic tasks lacking ground truth, establishing the Triad of Evaluation: Deterministic Assertions (syntax, schemas, length), Reference-Free Heuristics (semantic similarity, toxicity, readability), and Model-Based Judging.
Deconstructing the algorithmic and behavioral failure modes of LLM-as-a-Judge: Position Bias, Verbosity Bias, Self-Preference/Egocentric Bias, and Authority/Tone Bias.
Designing concrete engineering mitigations to debias automated judges: pairwise position swapping (A/B and B/A calibration), few-shot rubric-anchored scorecards, multi-judge ensembles, and Chain-of-Thought (CoT) pre-scoring justification.
Establishing continuous validation frameworks: tracking human-to-judge correlation metrics (Cohen’s , Spearman’s , Gwet’s AC1) and integrating synthetic evaluation gates into automated CI/CD pipelines.
3. Deliverables

Students must submit the following artifacts to the course portal by the deadline:

Video Submission (YouTube Link): An unlisted or public YouTube link to your presentation recording.
Slide Deck Artifact (PDF): A single PDF export of your presentation slides (created via Google Slides, PowerPoint, Keynote, Pitch, Canva, etc.).
Self-Authored Technical Diagrams: Clean, original evaluation pipeline and data-flow diagrams embedded directly inside your slide deck (authored using tools like Excalidraw, Draw.io, Mermaid.js, Lucidchart, etc.). Generic stock art, uncredited screenshots from documentation, or web graphics are strictly prohibited.
4. Video & Recording Specifications
Simultaneous Face + Screen: Both your presentation slides and your webcam feed must be clearly visible throughout the entire duration of the recording (e.g., recorded via Loom, OBS Studio, Zoom local recording, or Panopto). Ensure your camera overlay does not obscure slide text, rubrics, or diagrams.
Strict Timing Window (5:00 to 7:00 minutes):
Presentations under 5:00 will be penalized for lacking technical depth.
Presentations exceeding 7:00 will receive an automatic timing penalty (-5 points per 30 seconds over 7:00; cutoff at 8:00).
Professional Delivery: Present as an Engineering Lead pitching an evaluation harness and quality-assurance strategy to an enterprise AI architecture review board.
Maintain consistent camera eye contact and project your voice clearly.
Use your visual diagrams as architectural anchors rather than reading text off slides.
5. Presentation Prompt & Recommended Slide Structure
Interview Prompt:

"How do you evaluate an LLM application where there is no single deterministic 'ground truth' answer? Explain the risks of using LLM-as-a-judge."

Recommended Slide Structure (5–6 Slides Total):
Slide 1: Title & The Non-Deterministic Testing Dilemma (~0:30)
Title: Testing the Probabilistic: Evaluation Frameworks & LLM-as-a-Judge Mechanics.
Speaker Info: Name, role/course, date.
The Core Problem: The breakdown of deterministic assertion testing in open-ended LLM systems. Framing the solution: layered evaluation pyramids and the risks of treating models as infallible judges.
Slide 2: Evaluation Without Ground Truth: The Layered Testing Pyramid (~1:30)
Technical Depth:
Level 1: Deterministic & Schema Assertions:
Syntax validity, JSON Schema adherence, length constraints, regex matching for critical entities (order numbers, phone numbers), and banned-phrase filters.
Level 2: Reference-Free Statistical & Semantic Heuristics:
Embedding Distance & Semantic Drift: Measuring cosine similarity against prompt instructions.
Safety & Tone Classifiers: Specialized lightweight classifiers for toxicity, PII leakage, and sentiment.
RAG Triad Metrics (e.g., Ragas/TruLens): Context Relevance (did retrieval grab noise?), Groundedness / Faithfulness (is the answer derived strictly from context?), and Answer Relevance (did the output answer the user's prompt?).
Level 3: Model-Based Evaluation (LLM-as-a-Judge):
Pointwise scoring (evaluating a single response against a calibrated rubric on a 1–5 scale) vs. Pairwise comparison (evaluating Response A vs. Response B for relative preference).
Required Visual Anchor: A self-authored architectural diagram of the "LLM Evaluation Pyramid" showing deterministic tests at the base, statistical/semantic filters in the middle tier, and rubric-anchored LLM judges at the apex.
Slide 3: Deconstructing LLM-as-a-Judge: The Bias Taxonomy (~1:30)
Technical Depth:
Position Bias:
When presented with two candidate answers (A and B), LLMs exhibit order sensitivity, frequently favoring Option A regardless of content. In complex prompts, reversing the order of candidates flips the winner up to 20–30% of the time.
Verbosity Bias:
Autoregressive models confuse length, rhetorical structure, and formatting with factual accuracy. A padded, circular 500-word response often outscores a crisp, 50-word correct answer.
Self-Enhancement / Egocentric Bias:
Evaluators systematically prefer outputs produced by their own model family or fine-tuning lineage (e.g., a GPT-4 judge favoring GPT-4 outputs over Claude or Llama, driven by lower perplexity and familiar token probability distributions).
Fallacy Oversight & Tone Seduction:
Models are easily swayed by authoritative tone, professional diction, or complex markdown formatting, often overlooking subtle factual hallucinations or flawed logical steps.
Required Visual Anchor: A comparative matrix or infographic detailing the 4 major judge biases (Position, Verbosity, Self-Enhancement, Tone/Authority), illustrating an example input and the resulting biased failure mode for each.
Slide 4: Engineering Mitigations: Calibrating & Hardening the Judge (~1:30)
Technical Depth:
Position Calibration (Order Swapping):
Running pairwise evaluations twice with swapped orders: (A,B) and (B,A). Only declare a winner if the model consistently picks the candidate across both configurations; otherwise, flag as a tie or ambiguous conflict.
Rubric Decomposition & Discrete Scoring Scales:
Moving from vague holistic scoring (e.g., "Rate 1 to 5") to explicit Likert rubrics with discrete behavioral anchors:
1 = Factually incorrect or hallucinations present.
3 = Factually correct but includes unnecessary filler.
5 = Factually correct, concise, and cites verified sources.
Chain-of-Thought (CoT) Justification First:
Forcing the judge to generate detailed diagnostic reasoning before outputting the final numerical score: <reasoning> ... </reasoning> <score>4</score>. Generating reasoning tokens conditions the attention mechanism on factual evidence rather than greedy score emission.
Multi-Judge Panel & Model Ensembling:
Running an ensemble of diverse judge models (e.g., Claude 3.5 Sonnet + GPT-4o + Llama 3.3 70B) to cancel out family-specific self-enhancement biases.
Required Visual Anchor: A systems pipeline diagram showing the "Hardened Judge Execution Flow": Swapped Prompt Permutation CoT Reasoning Generator Rubric Feature Extractor Dual-Score Reconciler Calibrated Final Verdict.
Slide 5: Production Governance: Human-in-the-Loop & CI/CD Gates (~0:45)
Technical Depth:
Calibrating Against Human Consensus:
Computing inter-rater reliability metrics between automated judges and expert human annotators using Spearman’s Rank Correlation () or Cohen’s Kappa (). Maintaining a baseline target (e.g., >0.80).
Golden Evaluation Sets & Regression Gates:
Running candidate model/prompt releases against a curated "Golden Set" of 500+ diverse production queries with known failure edge cases.
Integrating eval assertions directly into GitHub Actions / CI/CD: blocking deployments if faithfulness or tone scores regress by more than 2%.
Required Visual Anchor: A CI/CD integration diagram showing: Git Push (Prompt/Model Change) Automated Eval Pipeline Golden Dataset Evaluation Inter-Rater Reliability Check [Pass: Deploy to Production] / [Fail: Regression Alert & Pull Request Blocked].
Slide 6: Summary & Systems Architecture Takeaways (~0:15)
Key Takeaways: 3 core architectural rules (e.g., "Never evaluate non-deterministic systems with a single metric; an uncalibrated LLM judge measures style over substance; always swap positions and demand reasoning before scores").
Q&A / Closing: Professional sign-off.
6. Grading Rubric (100 Points Total)

Category

	

Criteria & Performance Indicators

	

Points




1. Ground Truth-Free Evaluation Frameworks

	

• Clearly articulates the architectural challenges of evaluating non-deterministic tasks lacking ground truth.




• Proposes a multi-tiered evaluation strategy (deterministic checks, statistical/embedding heuristics, and LLM-as-a-judge).




• Accurately details reference-free metrics (e.g., RAG Triad: Context Relevance, Groundedness/Faithfulness, Answer Relevance).

	

20 pts




2. LLM-as-a-Judge Bias Taxonomy & Mechanics

	

• Deeply analyzes the primary biases of automated judges: Position Bias, Verbosity Bias, Self-Enhancement Bias, and Authority/Tone Bias.




• Explains the underlying mechanics (e.g., why perplexity alignment drives self-preference, how length acts as a proxy for completeness).

	

20 pts




3. Engineering Mitigations & Judge Hardening

	

• Proposes concrete architectural mitigations: pairwise position swapping (A/B and B/A calibration), multi-judge ensembling, and chain-of-thought justification prior to score emission.




• Details explicit rubric engineering (behaviorally anchored Likert scales vs. open-ended scoring).

	

25 pts




4. Calibration, Telemetry & CI/CD Integration

	

• Explains methods for calibrating judges against human ground truth (Cohen's Kappa, Spearman's rank correlation).




• Details how to integrate evaluation suites into automated CI/CD pipelines (Golden Datasets, regression gates, deployment blocking).

	

15 pts




5. Technical Diagrams & Artifact Quality

	

• Slide deck is polished, readable, professional, and submitted as a PDF.




• Includes at least 2–3 self-authored, high-clarity technical diagrams (Evaluation Pyramid, Bias Matrix, Hardened Judge Execution Flow).




• No uncredited internet screenshots, blurry graphics, or generic clipart.

	

10 pts




6. Professional Delivery & Strict Video Execution

	

• Adheres strictly to the 5:00 to 7:00 minute runtime window.




• Simultaneous screen share and webcam feed active throughout.




• Articulate, confident delivery simulating an engineering leadership presentation; maintains camera engagement without reading verbatim from slides.

	

10 pts




Total

		

100 pts

7. Submission Checklist Before Uploading
[ ] My video length is between 5:00 and 7:00 minutes (verified before uploading).
[ ] Both my face/webcam and my slides/screen are visible simultaneously throughout the entire video.
[ ] My YouTube video privacy setting is set to Unlisted or Public (not Private).
[ ] My slide deck is exported and uploaded as a clean PDF.
[ ] All architectural diagrams are original, self-authored, and properly labeled.
[ ] I explained how to evaluate systems without deterministic ground truth using a layered testing strategy.
[ ] I broke down at least three major LLM-as-a-judge biases (Position, Verbosity, Self-Enhancement) and detailed concrete technical mitigations (order-swapping, CoT scoring, behavioral rubrics).
Availability Dates
Sep 28 to Dec 13
Sep 28 to Dec 13
Previous Module

---

## 1033343 — Tech Interview Prep: Enterprise LLM Gateway Architecture — Rate Limiting, Semantic Caching, Failover & PII Governance

- Canvas: https://canvas.seattlecolleges.edu/courses/46129/assignments/1033343
- Due: Sun Dec 13, 2026 11:59pm
- Available: Sep 28, 2026 12:00am until Dec 13, 2026 11:59pm
- Missing 100 Points Possible

1. Context

In enterprise environments, allowing individual engineering teams to make direct, unmediated client-to-API calls to foundation model providers (e.g., Anthropic, OpenAI, Google, or self-hosted vLLM clusters) introduces critical operational vulnerabilities:

Runaway Spend & Rate Limit Failures: Uncontrolled token consumption triggers vendor tier-rate limits (429 Too Many Requests), causing production outages across concurrent microservices.
Redundant Computational Waste: Thousands of identical or semantically duplicate queries (e.g., FAQ lookups, recurring classification tasks) are re-evaluated by multi-billion-parameter models repeatedly, inflating inference costs and worsening Time-to-First-Token (TTFT).
Vendor Lock-In & Unplanned Downtime: Outages, degraded performance, or regional latency spikes from a single cloud provider directly bring down user-facing features without dynamic circuit breakers.
Compliance & Data Leakage (PII/PHI): Sensitive customer data, social security numbers, API keys, or healthcare records leak into third-party cloud prompt logs without centralized, auditable redaction.

To solve these challenges, production AI engineering teams deploy a centralized Enterprise LLM Gateway (often built upon high-performance reverse proxies such as Kong, Envoy, Cloudflare AI Gateway, or LiteLLM). In technical interviews for Senior LLMOps Engineers, Principal AI Systems Architects, and Infrastructure Leads, candidates must demonstrate how to design an enterprise-grade gateway that manages traffic, optimizes economics, enforces governance, and guarantees high availability.

2. Objective

Demonstrate technical mastery of production LLMOps and distributed gateway design by:

Architecting an end-to-end Enterprise LLM Reverse Proxy Gateway that acts as the single control plane for all internal downstream microservices.
Formulating a multi-tier Rate-Limiting & Token-Budgeting Engine that regulates requests per minute (RPM) and tokens per minute (TPM) using distributed algorithms (e.g., Token Bucket or Leaky Bucket with Redis clusters).
Designing an ultra-low-latency Semantic Caching Pipeline using vector similarity search, analyzing cosine similarity thresholds, cache invalidation, and KV/prefix caching interactions.
Engineering an automated Failover & Health-Aware Routing Circuit Breaker that monitors provider health, handles rate-limit retries with exponential backoff, and falls back seamlessly across alternate providers or quantized open-weights models.
Implementing a zero-trust PII/PHI Anonymization & Deanonymization Interceptor using high-throughput NER models and deterministic token vaulting.
3. Deliverables

Students must submit the following artifacts to the course portal by the deadline:

Video Submission (YouTube Link): An unlisted or public YouTube link to your presentation recording.
Slide Deck Artifact (PDF): A single PDF export of your presentation slides (created via Google Slides, PowerPoint, Keynote, Pitch, Canva, etc.).
Self-Authored Technical Diagrams: Clean, original system and architectural data-flow diagrams embedded directly inside your slide deck (authored using tools like Excalidraw, Draw.io, Mermaid.js, Lucidchart, etc.). Generic stock art, uncredited screenshots from documentation, or web graphics are strictly prohibited.
4. Video & Recording Specifications
Simultaneous Face + Screen: Both your presentation slides and your webcam feed must be clearly visible throughout the entire duration of the recording (e.g., recorded via Loom, OBS Studio, Zoom local recording, or Panopto). Ensure your camera overlay does not obscure slide text, schemas, or architectural diagrams.
Strict Timing Window (5:00 to 7:00 minutes):
Presentations under 5:00 will be penalized for lacking technical depth.
Presentations exceeding 7:00 will receive an automatic timing penalty (-5 points per 30 seconds over 7:00; cutoff at 8:00).
Professional Delivery: Present as an Engineering Lead pitching a production infrastructure strategy to an enterprise architectural review board.
Maintain consistent camera eye contact and project your voice clearly.
Walk through system flows using diagrams as visual anchors rather than reading text off slides.
5. Presentation Prompt & Recommended Slide Structure
Interview Prompt:

"How would you design an API gateway for enterprise LLM consumption that handles rate-limiting, semantic caching, failover routing, and PII redaction?"

Recommended Slide Structure (5–6 Slides Total):
Slide 1: Title & The Enterprise Control Plane (~0:30)
Title: Engineering the Enterprise LLM Gateway: Governance, Resilience & Cost Optimization at Scale.
Speaker Info: Name, role/course, date.
The Architecture Challenge: Why direct client-to-vendor API calls fail in enterprise settings. Introducing the gateway as a unified proxy handling security, telemetry, traffic management, and cost containment.
Slide 2: End-to-End Gateway Architecture & Data Plane Flow (~1:30)
Technical Depth:
Core Topology: Position between downstream internal microservices (clients) and upstream model providers (OpenAI, Anthropic, Bedrock, internal vLLM clusters).
The Request/Response Interceptor Pipeline:
Ingestion: TLS termination, internal client authentication (mTLS / API Keys), and schema validation.
Inbound Middleware: PII Detection/Redaction RPM/TPM Rate Limiter Semantic Cache Evaluation.
Routing Engine: Model Tier Selection Health Check / Circuit Breaker Provider Dispatch.
Outbound Middleware: PII Deanonymization / Response Rehydration Cache Update Telemetry Emission (OpenTelemetry, Prometheus, Langfuse).
Required Visual Anchor: A comprehensive, self-authored system topology diagram showing the gateway interceptor pipeline, internal client services, the Redis state layer, and upstream cloud/on-prem providers.
Slide 3: Token-Aware Rate Limiting & Semantic Caching (~1:30)
Technical Depth:
Dual-Dimension Rate Limiting (RPM + TPM):
Why standard HTTP rate limiters fail: requests vary from 10 tokens to 100,000 tokens.
Implementation using distributed Redis Token Bucket or Sliding Window Log: estimating prompt tokens using lightweight BPE tokenizers before dispatch; deducting actual input + output tokens post-completion.
Multi-tier tenant quotas (e.g., Team A gets 1M tokens/hr, Team B gets 200k tokens/hr).
Semantic Caching Mechanics:
Ingestion text passes through a lightweight embedding model (e.g., text-embedding-3-small or BGE-small).
High-dimensional ANN lookup in a fast in-memory vector store (e.g., Redis VSS, Qdrant).
Setting dynamic similarity thresholds (e.g., cosine similarity 0.96 to prevent semantic false positives).
Cache invalidation strategies: TTLs, tenant namespace isolation, and prompt temperature constraints (only caching when T=0).
Required Visual Anchor: A dual-part data-flow diagram: (Left) Redis distributed token bucket verifying RPM/TPM allowances; (Right) Semantic vector similarity check routing to Cache Hit (sub-15ms return) vs. Cache Miss (upstream dispatch).
Slide 4: High-Availability Failover & Intelligent Routing (~1:15)
Technical Depth:
Circuit Breaker Mechanics (Netflix Hystrix / Envoy Pattern):
States: CLOSED (healthy), OPEN (tripped on error spikes/429s/500s), and HALF-OPEN (canary test probes).
Dynamic Fallback Matrices:
Tiered failover: Primary provider (e.g., Claude 3.5 Sonnet) Secondary fallback provider (e.g., GPT-4o) Tertiary open-weight cluster (e.g., local Llama 3.3 70B via vLLM).
Adaptive Load Balancing & Cost Routing:
Latency-weighted routing across geographical regions (e.g., US-East to US-West during regional outages).
Parameter rightsizing: routing low-complexity requests to small models and reserving frontier models for reasoning-heavy payloads.
Required Visual Anchor: A state transition diagram detailing the circuit breaker lifecycle (CLOSED OPEN HALF-OPEN) paired with a failover waterfall tree across primary, secondary, and local fallback endpoints.
Slide 5: Zero-Trust Security: PII Redaction & Rehydration (~1:00)
Technical Depth:
Detection & Masking Pipeline:
Using high-speed edge NER (Named Entity Recognition) models (e.g., Microsoft Presidio, spaCy, or specialized ONNX runtimes) combined with regex for structured PII (SSNs, credit card numbers, email addresses).
Deterministic Token Vaulting (Claim-Check Rehydration):
Sensitive entities are replaced with cryptographic surrogates before crossing the network boundary: "John Doe, SSN 000-12-3456" "<ENTITY_NAME_1>, SSN <ENTITY_SSN_1>".
Mapping table is stored in an ephemeral, isolated in-memory vault with an automatic 5-minute TTL.
When the model emits its response, the gateway intercepts the stream, replaces tokens with original values, and returns clean text to the internal client.
Required Visual Anchor: A security architecture sequence diagram illustrating: Client Prompt NER Redaction Gate Secure Vault Insertion Anonymized Payload Sent to Cloud Provider Cloud Completion Vault Retrieval & Rehydration Client Response.
Slide 6: Summary & Systems Engineering Takeaways (~0:30)
Key Takeaways: 3 core architectural pillars (e.g., "Rate-limit on tokens, not just requests; semantic caching protects budgets, but requires strict similarity thresholds; never let unredacted data leave your boundary or an un-proxied API call hit a vendor").
Q&A / Closing: Professional sign-off.
6. Grading Rubric (100 Points Total)

Category

	

Criteria & Performance Indicators

	

Points




1. End-to-End Gateway Architecture & Topology

	

• Clearly articulates the architectural role of an enterprise LLM reverse proxy gateway.




• Accurately maps the end-to-end request/response interceptor lifecycle (auth, rate limiting, caching, routing, telemetry).




• Demonstrates clean separation between the gateway control plane and external model providers.

	

20 pts




2. Dual Rate-Limiting & Semantic Caching Mechanics

	

• Explains the mechanics of dual-dimension rate limiting (RPM + TPM) using distributed Token Bucket algorithms (e.g., Redis).




• Accurately details semantic caching using vector embeddings, cosine similarity thresholds, and namespace isolation.




• Identifies critical caching risks (stale data, semantic drift at higher temperatures).

	

20 pts




3. Failover Engineering & Circuit Breaker Design

	

• Designs robust circuit breaker state transitions (CLOSED, OPEN, HALF-OPEN) triggered by status codes (429, 5xx) and latency degradation.




• Details multi-vendor fallback strategies (cloud APIs to self-hosted open-weights) and exponential backoff retry mechanisms.

	

20 pts




4. PII Redaction & Vault Rehydration Security

	

• Concretely explains the technical mechanics of edge NER and regex PII detection.




• Designs a deterministic vaulting and rehydration pattern (surrogate token mapping, ephemeral in-memory storage, reverse substitution).




• Enforces zero-trust data governance before payloads exit corporate network boundaries.

	

15 pts




5. Technical Diagrams & Artifact Quality

	

• Slide deck is polished, readable, professional, and submitted as a PDF.




• Includes at least 2–3 self-authored, high-clarity technical diagrams (Gateway Topology, Token Bucket / Semantic Cache Flow, PII Redaction/Rehydration Flow).




• No uncredited internet screenshots, blurry graphics, or generic clipart.

	

15 pts




6. Professional Delivery & Strict Video Execution

	

• Adheres strictly to the 5:00 to 7:00 minute runtime window.




• Simultaneous screen share and webcam feed active throughout.




• Articulate, confident delivery simulating an engineering leadership presentation; maintains camera engagement without reading verbatim from slides.

	

10 pts




Total

		

100 pts

7. Submission Checklist Before Uploading
[ ] My video length is between 5:00 and 7:00 minutes (verified before uploading).
[ ] Both my face/webcam and my slides/screen are visible simultaneously throughout the entire video.
[ ] My YouTube video privacy setting is set to Unlisted or Public (not Private).
[ ] My slide deck is exported and uploaded as a clean PDF.
[ ] All architectural diagrams are original, self-authored, and properly labeled.
[ ] I explained how to rate-limit across both requests (RPM) and tokens (TPM) using distributed state.
[ ] I walked through the technical mechanics of semantic caching (embeddings + similarity thresholds) and circuit-breaker failover.
[ ] I demonstrated an end-to-end PII masking and rehydration cycle using deterministic vaulting.
Availability Dates
Sep 28 to Dec 13
Sep 28 to Dec 13
Previous Module

---

# Part 2 — Readings and Video Resources

수집 출처: https://canvas.seattlecolleges.edu/courses/46129/modules (Readings and Video Resources 섹션, Page 10개)
수집일: 2026-12-14

1. Readings and Video Resources: The Modern AI Landscape & Developer Ecosystem: AD331 H11 285 — 링크 9개
2. Readings and Video Resources: Programmatic LLM Integration & Structured Outputs: AD331 H11 — 링크 8개
3. Readings and Video Resources: Embeddings, Vector Stores & Semantic Search: AD331 H11 28558 — 링크 8개
4. Readings and Video Resources: Production Retrieval-Augmented Generation (RAG): AD331 H11 2 — 링크 9개
5. Readings and Video Resources: Tool Use, Function Calling & Model Context Protocol (MCP): A — 링크 10개
6. Readings and Video Resources: Autonomous Agent Architectures & State Machines: AD331 H11 2 — 링크 10개
7. Readings and Video Resources: Multi-Agent Systems & Collaboration Patterns: AD331 H11 2855 — 링크 9개
8. Readings and Video Resources: Multimodal AI & Modern User Experiences: AD331 H11 28558 - F — 링크 10개
9. Readings and Video Resources: Evaluation, Guardrails & LLM Reliability: AD331 H11 28558 -  — 링크 10개
10. Readings and Video Resources: Production LLMOps: Observability, Caching & Deployment: AD33 — 링크 10개

---

## Readings 2757707 — Readings and Video Resources: The Modern AI Landscape & Developer Ecosystem: AD331 H11 28558 - F26 - Artificial Intelligence

- Canvas: https://canvas.seattlecolleges.edu/courses/46129/pages/readings-and-video-resources-the-modern-ai-landscape-and-developer-ecosystem?module_item_id=2757707

Readings and Video Resources: The Modern AI Landscape & Developer Ecosystem
1. Evolution of Generative AI & Transformer Architecture Intuition
Article — The Illustrated Transformer by Jay Alammar

Links to an external site.
 The gold standard visual primer on Transformers. It deconstructs encoders, decoders, embeddings, and self-attention step-by-step using clear, intuitive diagrams.
Interactive Tool — Transformer Explainer (Polo Club of Data Science)

Links to an external site.
An interactive in-browser tool that allows you to input text and visually inspect the internal vector flows, multi-head attention weights, temperature effects, and token probabilities.
Paper / Annotation — The Annotated Transformer (Harvard NLP)

Links to an external site.
Walks line-by-line through the seminal paper "Attention Is All You Need" with PyTorch code implementations, bridging conceptual theory with concrete systems engineering.
2. Closed vs. Open-Weight Models & The Open-Source Ecosystem
Guide — Open-Source AI Cookbook (Hugging Face)

Links to an external site.
Practical guides and notebooks on running, fine-tuning, and evaluating open-weight models (such as Llama, Mistral, and Qwen) versus calling proprietary closed APIs.
Analysis — Llama: Open and Efficient Foundation Language Models (Meta AI)

Links to an external site.
Outlines the architectural philosophy of democratizing model weights, local fine-tuning capabilities, inference privacy, and how open-weight ecosystems compete on cost and speed.
3. Tokenomics, Context Windows, and Latency vs. Reasoning Trade-offs
Interactive Playground — OpenAI Tokenizer Tool

Links to an external site.
A hands-on visualizer demonstrating how Byte-Pair Encoding (BPE) chunks characters into token IDs, why numbers and code consume unexpected token budgets, and how tokenomics directly dictate API costs and KV-cache constraints.
Systems Architecture Guide — LLM Inference Performance and Scaling (Databricks Engineering)

Links to an external site.
Covers the systems trade-offs of large language models: Time-to-First-Token (TTFT), tokens per second (TPS), prefill compute versus autoregressive decoding bandwidth, and why high-parameter reasoning models require deliberate latency compromises.
4. Integrating Coding Assistants into the Modern SDLC
Whitepaper / Report — The AI Software Development Life Cycle (GitHub Next)
Links to an external site.
Explores how AI-assisted programming tools transform requirement gathering, automated test authoring, code reviews, and pair-programming workflows from isolated tools into integrated SDLC components.
Practitioner Guide — AI-Assisted Software Engineering Practices (Martin Fowler / Thoughtworks)

Links to an external site.
A pragmatic look at where coding assistants excel, where they introduce subtle edge-case bugs or security debt, and how teams can establish guardrails and human verification loops.

### Links

- [The Illustrated Transformer by Jay Alammar Links to an external site.](https://jalammar.github.io/illustrated-transformer/)
- [Transformer Explainer (Polo Club of Data Science) Links to an external site.](https://poloclub.github.io/transformer-explainer/)
- [The Annotated Transformer (Harvard NLP) Links to an external site.](https://nlp.seas.harvard.edu/annotated-transformer/)
- [Open-Source AI Cookbook (Hugging Face) Links to an external site.](https://huggingface.co/learn/cookbook/index)
- [Llama: Open and Efficient Foundation Language Models (Meta AI) Links to an external site.](https://ai.meta.com/research/publications/llama-open-and-efficient-foundation-language-models/)
- [OpenAI Tokenizer Tool Links to an external site.](https://platform.openai.com/tokenizer)
- [LLM Inference Performance and Scaling (Databricks Engineering) Links to an external site.](https://www.databricks.com/blog/llm-inference-performance-engineering-best-practices)
- [The AI Software Development Life Cycle (GitHub Next) Links to an external site.](https://github.com/ai-sdlc-framework/ai-sdlc)
- [AI-Assisted Software Engineering Practices (Martin Fowler / Thoughtworks) Links to an external site.](https://martinfowler.com/articles/exploring-gen-ai.html)

---

## Readings 2757708 — Readings and Video Resources: Programmatic LLM Integration & Structured Outputs: AD331 H11 28558 - F26 - Artificial Intelligence

- Canvas: https://canvas.seattlecolleges.edu/courses/46129/pages/readings-and-video-resources-programmatic-llm-integration-and-structured-outputs?module_item_id=2757708

Readings and Video Resources: Programmatic LLM Integration & Structured Outputs
1. Advanced Prompt Engineering & Role Boundaries (System vs. User vs. Developer)
Documentation / Guide — Anthropic Prompt Engineering Interactive Tutorial

Links to an external site.
Deconstructs how modern foundation models attend to system vs. user roles, how few-shot in-context learning conditions the token distribution, and how to structure context using XML delimiters to prevent instruction bleed.
Architecture Guide — OpenAI Prompt Engineering Best Practices

Links to an external site.
Provides operational frameworks on framing instructions, establishing explicit role boundaries, mitigating ambiguity with dynamic few-shot exemplars, and guiding the model toward predictable generation.
2. Grammar-Constrained Decoding vs. Prompted JSON
Technical Deep-Dive — Structured Output for LLMs: Constrained Decoding (GMI Cloud)

Links to an external site.
Explains how JSON schemas are compiled into state machines (Context-Free Grammars/DFAs) and how token logits are masked (-) before softmax sampling using engines like XGrammar, Outlines, and llguidance.
Research / Implementation — Outlines: Fast & Deterministic Neural Generation

Links to an external site.
The core documentation and benchmarks showing why token-level grammar masking eliminates syntax errors at inference time and how regex-guided generation works under the hood.
3. Machine-Readable Enforcement with Pydantic, Zod & Instructor
Library Documentation — Instructor: Structured Outputs for LLMs (567-labs)

Links to an external site.
 The gold standard developer guide for wrapping OpenAI, Anthropic, and Gemini clients with Pydantic schemas. Details how to extract nested models, validate fields, stream partial JSON objects, and define strict response types.
TypeScript Reference — Zod & OpenAI Function Calling (Vercel AI SDK Core)

Links to an external site.
Walks through defining runtime schemas with zod in Node.js/TypeScript and enforcing type-safe object generation using helper methods like generateObject and streamObject.
4. Handling Schema Validation Errors Gracefully (Reflection & Repair Loops)
Systems Pattern — Validation, Retry, and Feedback Loops (Claude Certification Guide)

Links to an external site.
 Breaks down the architectural distinction between syntax errors (eliminated by constrained decoding) and semantic validation errors (e.g., date ordering, line-item totals). Provides production blueprints for sending Pydantic ValidationError traces back to the model for self-correction.
Architecture Pattern — Self-Correction Loops for AI Agents (Arthur AI)

Links to an external site.
 Covers the systems design behind in-flight guardrails: how to intercept malformed payloads, manage reflection limits to prevent cost escalation, and route unrecoverable failures to a Dead-Letter Queue (DLQ).

### Links

- [Anthropic Prompt Engineering Interactive Tutorial Links to an external site.](https://docs.anthropic.com/en/docs/build-with-claude/prompt-engineering/overview)
- [OpenAI Prompt Engineering Best Practices Links to an external site.](https://platform.openai.com/docs/guides/prompt-engineering)
- [Structured Output for LLMs: Constrained Decoding (GMI Cloud) Links to an external site.](https://www.gmicloud.ai/en/blog/structured-output-for-llm-inference-json-schema-enforcement-constrained-decoding-and-parse-failure-rates)
- [Outlines: Fast & Deterministic Neural Generation Links to an external site.](https://dottxt-ai.github.io/outlines/)
- [Instructor: Structured Outputs for LLMs (567-labs) Links to an external site.](https://python.useinstructor.com/)
- [Zod & OpenAI Function Calling (Vercel AI SDK Core) Links to an external site.](https://sdk.vercel.ai/docs/ai-sdk-core/generating-structured-data)
- [Validation, Retry, and Feedback Loops (Claude Certification Guide) Links to an external site.](https://claudecertificationguide.com/learn/4-prompt-engineering/4-4-validation-retry-loops)
- [Self-Correction Loops for AI Agents (Arthur AI) Links to an external site.](https://www.arthur.ai/column/what-is-a-self-correction-loop-for-ai-agents)

---

## Readings 2757710 — Readings and Video Resources: Embeddings, Vector Stores & Semantic Search: AD331 H11 28558 - F26 - Artificial Intelligence

- Canvas: https://canvas.seattlecolleges.edu/courses/46129/pages/readings-and-video-resources-embeddings-vector-stores-and-semantic-search?module_item_id=2757710

Readings and Video Resources: Embeddings, Vector Stores & Semantic Search
1. Mathematical Foundations of Embeddings & Similarity Metrics
Visual Guide — Vector Similarity Metrics (Pinecone Learning Center)

Links to an external site.
Breaks down the geometric intuition and linear algebra behind cosine similarity, dot product, and Euclidean distance (L2). It details why normalized vectors allow dot products to equal cosine similarity and when magnitude carries semantic weight.
Interactive Tool — Embedding Projector (TensorFlow)

Links to an external site.
An interactive in-browser tool that allows you to project high-dimensional embedding spaces into 2D and 3D using UMAP, t-SNE, and PCA to visually explore spatial clusters and nearest-neighbor neighborhoods.
2. Vector Indexing Algorithms (HNSW, IVFFlat, Product Quantization)
Technical Deep-Dive — Hierarchical Navigable Small Worlds (HNSW) by Pinecone

Links to an external site.
An explanation of graph-based Approximate Nearest Neighbor (ANN) search. It shows how skip-list hierarchies combine sparse highway layers for fast greedy routing with dense base layers for high-recall local neighborhood searches.
System Guide — Vector Indexing: IVF vs. HNSW vs. Flat (Qdrant Documentation)

Links to an external site.
Explores the trade-offs of the Pareto frontier across indexing techniques: build time, RAM overhead, queries per second (QPS), and recall degradation under quantization.
3. Vector Databases in Production (pgvector, Qdrant, Pinecone)
Architecture Guide — pgvector: Open-Source Vector Similarity Search for Postgres

Links to an external site.
Official documentation and performance considerations for running relational workloads alongside vector embeddings, covering HNSW/IVFFlat index builds, filtering with metadata, and memory management.
Comparative Evaluation — Picking a Vector Database: A Comparison Guide (The New Stack)

Links to an external site.
Compares specialized vector stores (Pinecone, Qdrant, Milvus, Chroma) against relational extensions (pgvector), analyzing multi-tenancy, filtering latency, and horizontal scaling.
4. Document Chunking Strategies (Semantic, Recursive, Hierarchical)
Cookbook & Notebook — 5 Levels of Text Splitting for Retrieval (FullStackRetrieval)

Links to an external site.
A systematic taxonomy of chunking strategies—from naive character splitting and recursive structural chunking to embedding distance-based semantic splitting and agentic propositions.
Systems Analysis — Chunking Strategies for LLM Applications (Pinecone)

Links to an external site.
Deconstructs the trade-offs between small chunks (high retrieval precision, risk of context fragmentation) and large chunks (high context, risk of vector dilution and noise).

### Links

- [Vector Similarity Metrics (Pinecone Learning Center) Links to an external site.](https://www.pinecone.io/learn/vector-database/)
- [Embedding Projector (TensorFlow) Links to an external site.](https://projector.tensorflow.org/)
- [Hierarchical Navigable Small Worlds (HNSW) by Pinecone Links to an external site.](https://www.pinecone.io/learn/series/faiss/hnsw/)
- [Vector Indexing: IVF vs. HNSW vs. Flat (Qdrant Documentation) Links to an external site.](https://qdrant.tech/documentation/concepts/indexing/)
- [pgvector: Open-Source Vector Similarity Search for Postgres Links to an external site.](https://github.com/pgvector/pgvector)
- [Picking a Vector Database: A Comparison Guide (The New Stack) Links to an external site.](https://thenewstack.io/choosing-a-vector-database-a-comparison-guide/)
- [5 Levels of Text Splitting for Retrieval (FullStackRetrieval) Links to an external site.](https://github.com/FullStackRetrieval-com/RetrievalTutorials/blob/main/tutorials/LevelsOfTextSplitting/5_Levels_Of_Text_Splitting.ipynb)
- [Chunking Strategies for LLM Applications (Pinecone) Links to an external site.](https://www.pinecone.io/learn/chunking-strategies/)

---

## Readings 2757712 — Readings and Video Resources: Production Retrieval-Augmented Generation (RAG): AD331 H11 28558 - F26 - Artificial Intelligence

- Canvas: https://canvas.seattlecolleges.edu/courses/46129/pages/readings-and-video-resources-production-retrieval-augmented-generation-rag?module_item_id=2757712

Readings and Video Resources: Production Retrieval-Augmented Generation (RAG)
1. Naive vs. Advanced RAG Architectures
Architecture Guide — A Survey on Retrieval-Augmented Generation for Large Language Models (arXiv / Gao et al.)

Links to an external site.
The definitive survey outlining the evolution from Naive RAG (retrieve-read) to Advanced RAG (pre-retrieval query rewriting, post-retrieval re-ranking, and chunk optimization) and Modular / Agentic RAG (routing, dynamic evaluation, and fallback loops).
Systems Overview — Patterns for Building Production-Grade RAG Systems (Eugene Yan)

Links to an external site.
A battle-tested practitioner's guide on bridging the gap between toy demos and low-latency production pipelines. It details trade-offs in two-stage retrieval, hybrid search, caching, and offline evaluation.
2. Query Transformation, Sub-Queries & HyDE (Hypothetical Document Embeddings)
Deep-Dive & Implementation — What Is HyDE? How to Improve RAG with Hypothetical Documents (freeCodeCamp)

Links to an external site.
 Breaks down the mechanics of generating a synthetic answer to bridge the asymmetric semantic gap between short user questions and dense target passages, explaining why embedding an answer vector outperforms embedding a question vector.
Framework Guide — Query Transformations & Routing (LlamaIndex Documentation)

Links to an external site.
Explores query decomposition (breaking multi-part questions into parallel sub-queries), step-back prompting, and conversational query rewriting to resolve ambiguous pronouns and anaphora.
3. Cross-Encoder Re-Ranking & Two-Stage Cascades
Technical Tutorial — Rerankers and Two-Stage Retrieval (Pinecone Learning Center)

Links to an external site.
Contrasts fast bi-encoders (which map queries and documents into independent vector spaces) with slower cross-encoders (which feed query-document token pairs jointly through full cross-attention). Demonstrates how over-fetching top-50 candidates and re-ranking down to top-5 delivers a dramatic bump in Mean Reciprocal Rank (MRR).
Engineering Guide — Boost RAG Precision with Cohere Rerank (Cohere Documentation)

Links to an external site.
Covers the practical economics and latency budgets of re-ranking models in high-throughput enterprise pipelines.
4. Contextual Chunking, Context Compression & Hallucination Mitigation
Breakthrough Technique — Contextual Retrieval in AI Systems (Anthropic Engineering)

Links to an external site.
Details Anthropic's method for solving semantic fragmentation: using a lightweight prompt to prep-pend 50–100 tokens of document-level context to each chunk before embedding and indexing, reducing retrieval failure rates by up to 49%.
Research / Open-Source — LLMLingua: Compressing Context for Efficient Prompting (Microsoft Research)

Links to an external site.
Explores token-level contextual compression to strip out low-information tokens from retrieved context chunks before feeding them to the generation prompt, reducing costs, inference latency, and attention degradation.
Empirical Paper — Lost in the Middle: How Language Models Use Long Contexts (Liu et al. / Stanford & Berkeley)

Links to an external site.
The seminal research showing how Transformer attention degrades when relevant facts are placed in the middle 40–80% of prompt context windows, underscoring why context stuffing triggers hallucinations.

### Links

- [A Survey on Retrieval-Augmented Generation for Large Language Models (arXiv / Gao et al.) Links to an external site.](https://arxiv.org/abs/2312.10997)
- [Patterns for Building Production-Grade RAG Systems (Eugene Yan) Links to an external site.](https://www.google.com/search?q=https://eugeneyan.com/writing/rag/)
- [What Is HyDE? How to Improve RAG with Hypothetical Documents (freeCodeCamp) Links to an external site.](https://www.freecodecamp.org/news/what-is-hyde-how-to-improve-rag-with-hypothetical-documents/)
- [Query Transformations & Routing (LlamaIndex Documentation) Links to an external site.](https://docs.llamaindex.ai/en/stable/optimizing/advanced_retrieval/query_transformations/)
- [Rerankers and Two-Stage Retrieval (Pinecone Learning Center) Links to an external site.](https://www.pinecone.io/learn/series/rag/rerankers/)
- [Boost RAG Precision with Cohere Rerank (Cohere Documentation) Links to an external site.](https://docs.cohere.com/docs/reranking-best-practices)
- [Contextual Retrieval in AI Systems (Anthropic Engineering) Links to an external site.](https://www.anthropic.com/engineering/contextual-retrieval)
- [LLMLingua: Compressing Context for Efficient Prompting (Microsoft Research) Links to an external site.](https://www.google.com/search?q=https://llmlingua.com/)
- [Lost in the Middle: How Language Models Use Long Contexts (Liu et al. / Stanford & Berkeley) Links to an external site.](https://arxiv.org/abs/2307.03172)

---

## Readings 2757714 — Readings and Video Resources: Tool Use, Function Calling & Model Context Protocol (MCP): AD331 H11 28558 - F26 - Artificial Intelligence

- Canvas: https://canvas.seattlecolleges.edu/courses/46129/pages/readings-and-video-resources-tool-use-function-calling-and-model-context-protocol-mcp?module_item_id=2757714

Readings and Video Resources: Tool Use, Function Calling & Model Context Protocol (MCP)
1. Function Calling Mechanics & The Tool Invocation Lifecycle
Architecture Deep-Dive — What is LLM Tool Calling? (Spice AI)

Links to an external site.
Deconstructs the tool-calling cycle step-by-step: schema injection, attention routing to select tools, model emission of structured JSON arguments, client execution in application space, and re-injection of tool outputs via role-specific payloads (role="tool").
Systems Guide — Tool Use vs. Function Calling: JSON Schema & Agent Mechanics (WebsCraft)

Links to an external site.
Clarifies the critical distinction between models reasoning about intent and client runtimes executing code. Covers tool_choice modes (auto, required, none) and contrasts deterministic procedural pipelines with adaptive agent tool loops.
2. Converting Code Methods to JSON Schema & Parameter Contracts
Production Guide — Stop Blaming the LLM: JSON Schema Is the Cheapest Fix for Flaky AI Agents (Micheal Lanham)

Links to an external site.
Explains why tool argument degradation—such as type mismatches, missing fields, and unescaped strings—causes more agent failures than reasoning errors. Demonstrates how Pydantic and JSON Schema act as strict runtime bouncers.
Specification & Best Practices — OpenAI Function Calling & Structured Tool Schemas

Links to an external site.
The official API guide detailing how Python function signatures and docstrings are converted to JSON Schema definitions, how parallel tool calling works, and how to enforce grammar-constrained argument outputs.
3. Error Recovery, Exception Feeding & Tool Sandboxing
Systems Engineering — Patterns for Robust Tool Use & Self-Correction in Agents (LangChain Blog)

Links to an external site.
Covers architectural patterns for handling runtime failures: intercepting tool execution exceptions, formatting contextual error traces (e.g., transient network timeout vs. permanent validation failure), and injecting them back to the model for self-correction without triggering runaway retry loops.
Security & Sandboxing — OWASP Top 10 for Large Language Model Applications

Links to an external site.
Focuses on LLM08: Excessive Agency and LLM02: Sensitive Information Disclosure, detailing zero-trust execution boundaries, read-only SQL connection flags, and preventing prompt-injected tool invocations.
4. Model Context Protocol (MCP) & Enterprise Architecture
Official Specification — Model Context Protocol Architecture & Specification

Links to an external site.
The formal architecture documentation detailing the Host-Client-Server topology, JSON-RPC 2.0 communication protocols, transport layers (stdio for local sandbox processes vs. SSE for remote networks), and the core primitives (Resources, Tools, and Prompts).
Enterprise Analysis — What is Model Context Protocol (MCP)? A Guide (Google Cloud)

Links to an external site.
 Explores how MCP solves the MN custom integration problem, standardizing two-way data channels between LLM clients and enterprise data stores, APIs, and microservices.
5. Recommended YouTube Video

For a clear visual breakdown of MCP, explaining why protocol-level standardization replaces custom function wrappers and demonstrating how Host Clients communicate with isolated MCP Servers over JSON-RPC transports, watch Confluent Developer's
Why MCP Really Is a Big Deal | Model Context Protocol with Tim Berglund
Links to an external site.
(or search Tim Berglund's Confluent breakdown).

### Links

- [What is LLM Tool Calling? (Spice AI) Links to an external site.](https://spice.ai/learn/llm-tool-calling)
- [Tool Use vs. Function Calling: JSON Schema & Agent Mechanics (WebsCraft) Links to an external site.](https://webscraft.org/blog/tool-use-vs-function-calling-mehanika-json-schema-i-zvyazok-z-rag?lang=en)
- [Stop Blaming the LLM: JSON Schema Is the Cheapest Fix for Flaky AI Agents (Micheal Lanham) Links to an external site.](https://medium.com/@Micheal-Lanham/stop-blaming-the-llm-json-schema-is-the-cheapest-fix-for-flaky-ai-agents-00ebcecefff8)
- [OpenAI Function Calling & Structured Tool Schemas Links to an external site.](https://platform.openai.com/docs/guides/function-calling)
- [Patterns for Robust Tool Use & Self-Correction in Agents (LangChain Blog) Links to an external site.](https://blog.langchain.dev/)
- [OWASP Top 10 for Large Language Model Applications Links to an external site.](https://owasp.org/www-project-top-10-for-large-language-model-applications/)
- [Model Context Protocol Architecture & Specification Links to an external site.](https://modelcontextprotocol.io/specification/2025-06-18/architecture)
- [What is Model Context Protocol (MCP)? A Guide (Google Cloud) Links to an external site.](https://cloud.google.com/discover/what-is-model-context-protocol)
- [Why MCP Really Is a Big Deal | Model Context Protocol with Tim Berglund Links to an external site.](https://www.youtube.com/watch?v=dyt-bhxrrbk)
- [https://www.youtube.com/watch?v=dyt-bhxrrbk](https://www.youtube.com/watch?v=dyt-bhxrrbk)

---

## Readings 2757715 — Readings and Video Resources: Autonomous Agent Architectures & State Machines: AD331 H11 28558 - F26 - Artificial Intelligence

- Canvas: https://canvas.seattlecolleges.edu/courses/46129/pages/readings-and-video-resources-autonomous-agent-architectures-and-state-machines?module_item_id=2757715

Readings and Video Resources: Autonomous Agent Architectures & State Machines
1. The ReAct Pattern & Plan-and-Solve Reasoning
Foundational Paper — ReAct: Synergizing Reasoning and Acting in Language Models (Yao et al., Princeton / Google Brain)

Links to an external site.
The seminal paper establishing the interleaving of Chain-of-Thought reasoning (Thought) with action execution (Action) and environmental feedback (Observation). It explains how grounding reasoning in real-time observations mitigates hallucination and improves problem-solving over static prompting.
Algorithmic Comparison — Plan-and-Solve Prompting: Improving Zero-Shot Chain-of-Thought Reasoning (Wang et al.)

Links to an external site.
Contrasts step-by-step dynamic decision-making (ReAct) with global planning architectures (Plan-and-Solve / Plan-and-Execute), highlighting when an upfront execution plan with replanning passes outperforms an unguided one-step-at-a-time loop.
2. State Management, Memory Persistence & The Context Boundary
Architecture Deep-Dive — ReAct Agents Explained: ReAct Is a State Machine, Not a Prompt (GOpenAI)

Links to an external site.
 Breaks down why treating ReAct as an informal while loop fails in production. Explains state schemas (messages, intermediate variables, checkpoints), state reducers, and how durable checkpointers allow time-travel debugging and human-in-the-loop pauses.
System Patterns — Memory in Agentic Systems (LangChain Blog)

Links to an external site.
Deconstructs the distinction between short-term memory (thread context, ephemeral tool outputs, checkpointed graphs) and long-term memory (vector episodic recall, user profile entities in relational/graph databases, reflection summaries).
3. Deterministic Loops vs. Unbounded Agent Execution (Circuit Breakers)
Research / Survey — Graph-Based Agentic AI with LangGraph: Workflow Pathways and Production Realities (arXiv)

Links to an external site.
Analyzes failure modes of open-ended agentic execution. Outlines practical implications for managing execution budgets, failure repair routes, cycle bounds, and deciding when plain procedural SDKs suffice versus when workflow graphs are necessary.
Engineering Guide — Building Reliable AI Workflows with Finite State Machines

Links to an external site.
Demonstrates how to constrain agent behaviors using explicit states and transition matrices, preventing infinite loops, token exhaustion, and unauthorized tool calls through circuit breakers and argument payload hashing.
4. Building Stateful Workflows with LangGraph & Modern Orchestrators
Official Framework Guide — LangGraph Core Concepts (LangChain Documentation)

Links to an external site.
Detailed architecture guide on defining State, Nodes (computational tasks/LLM calls), and Edges (conditional routers). Explains cyclic state graph compilation, memory savers, and native interrupt() mechanisms for human approval.
Design Philosophy — When to Build Your Own Agent Harness (Sequoia Capital / Harrison Chase)

Links to an external site.
Discusses the transition from rigid chains to dynamic graph-based architectures, emphasizing that reliable production systems constrain agency to where it provides genuine value while leaving control flow in deterministic code.
5. Recommended YouTube Video

For a clear, step-by-step technical tutorial explaining the state graph architecture—defining nodes, conditional edges, cycle loops, and persistent checkpointing—watch Tech With Tim's
LangGraph Tutorial - How to Build Advanced AI Agent Systems
Links to an external site.
.

This video walks through translating open-ended prompt loops into structured, inspectable state graphs with clear cyclic bounds and error-recovery paths.

### Links

- [ReAct: Synergizing Reasoning and Acting in Language Models (Yao et al., Princeton / Google Brain) Links to an external site.](https://arxiv.org/abs/2210.03629)
- [Plan-and-Solve Prompting: Improving Zero-Shot Chain-of-Thought Reasoning (Wang et al.) Links to an external site.](https://arxiv.org/abs/2305.04091)
- [ReAct Agents Explained: ReAct Is a State Machine, Not a Prompt (GOpenAI) Links to an external site.](https://blog.gopenai.com/react-agents-explained-a-step-by-step-implementation-using-langgraph-00bea4abac6d)
- [Memory in Agentic Systems (LangChain Blog) Links to an external site.](https://blog.langchain.dev/)
- [Graph-Based Agentic AI with LangGraph: Workflow Pathways and Production Realities (arXiv) Links to an external site.](https://arxiv.org/html/2607.19297v1)
- [Building Reliable AI Workflows with Finite State Machines Links to an external site.](https://medium.com/@jaberi.mohamedhabib/10-core-reasoning-patterns-for-ai-agents-with-practical-python-examples-a234fb9dcfc2)
- [LangGraph Core Concepts (LangChain Documentation) Links to an external site.](https://langchain-ai.github.io/langgraph/)
- [When to Build Your Own Agent Harness (Sequoia Capital / Harrison Chase) Links to an external site.](https://www.sequoiacap.com/)
- [LangGraph Tutorial - How to Build Advanced AI Agent Systems Links to an external site.](https://www.youtube.com/watch?v=1w5cCXlh7JQ)
- [https://www.youtube.com/watch?v=1w5cCXlh7JQ](https://www.youtube.com/watch?v=1w5cCXlh7JQ)

---

## Readings 2757716 — Readings and Video Resources: Multi-Agent Systems & Collaboration Patterns: AD331 H11 28558 - F26 - Artificial Intelligence

- Canvas: https://canvas.seattlecolleges.edu/courses/46129/pages/readings-and-video-resources-multi-agent-systems-and-collaboration-patterns?module_item_id=2757716

Readings and Video Resources: Multi-Agent Systems & Collaboration Patterns
1. Multi-Agent Architectures: Supervisor/Worker, Hierarchical Routing & Debate
Comprehensive Overview — A Field Guide to Multi-Agent Architectures (MITB For All)

Links to an external site.
Categorizes primary agent coordination topologies: centralized supervisor-worker setups, hierarchical sub-teams, and peer-to-peer delegation. Explains when to use a central coordinator versus distributed, opportunistic specialists.
Research Paper — Improving Factuality and Reasoning in Language Models through Multiagent Debate (Du et al., MIT)

Links to an external site.
The foundational paper establishing the Society of Mind / Multi-Agent Debate pattern. Demonstrates how pitting multiple agent personas against one another across iterative rounds reduces individual model hallucinations and surfaces edge-case logical fallacies.
Orchestration Guide — Hierarchical Agent Teams & Multi-Agent Handoffs (LangChain Documentation)

Links to an external site.
Deconstructs hierarchical routing where a top-level supervisor delegates tasks to nested sub-graphs (e.g., a "Research Team" supervisor orchestrating search and scraping agents, which then reports back to an executive project manager).
2. Blackboard Memory Architectures & Shared State Coordination
Architecture Deep-Dive — Demystifying the Blackboard Architecture in Enterprise Multi-Agent Systems

Links to an external site.
Explains how classic distributed AI blackboard systems solve the O(NM) context explosion problem. Instead of agents passing cumulative message logs back and forth, they read and write asynchronously to a centralized, strongly typed global state repository.
Design Patterns — Blackboard Pattern for Multi-Agent LLMs (ReputAgent Patterns)

Links to an external site.
 Breaks down the mechanics of the three blackboard pillars—the Blackboard Data Store, Specialized Knowledge Sources (Agents), and the Control Shell (Trigger Monitors / Routers)—highlighting how loose coupling allows agents to contribute opportunistically.
3. Framework Trade-offs: LangGraph vs. CrewAI vs. AutoGen
Comparative Analysis — LangGraph vs. CrewAI vs. AutoGen: Which AI Agent Framework Should Your Enterprise Use? (Towards AI)

Links to an external site.
 An enterprise-level benchmark comparing the three leading frameworks across cost predictability, debugging observability, and token efficiency. Explains why LangGraph excels at deterministic state graphs and human-in-the-loop controls, CrewAI provides rapid role-based ergonomics for teams, and AutoGen favors open-ended conversational debate.
Engineering Evaluation — LangGraph vs. CrewAI vs. AutoGen: A Full Comparison (Medium)

Links to an external site.
 Breaks down the underlying mental models: LangGraph thinks in graphs, CrewAI thinks in teams/roles, and AutoGen thinks in conversational message exchanges.

For an implementation walkthrough showing how to coordinate specialized agents with a central routing controller and manage clean state handoffs, watch
LangGraph Supervisor Agent: Multi-Agent Orchestration Walkthrough
Links to an external site.
.

This video demonstrates the practical code setup for supervisor-worker routing, showing how an orchestrator delegates sub-tasks to specialized domain agents and synthesizes the final result.

### Links

- [A Field Guide to Multi-Agent Architectures (MITB For All) Links to an external site.](https://medium.com/mitb-for-all/a-field-guide-to-multi-agent-architectures-f6f8c689c406)
- [Improving Factuality and Reasoning in Language Models through Multiagent Debate (Du et al., MIT) Links to an external site.](https://arxiv.org/abs/2305.14325)
- [Hierarchical Agent Teams & Multi-Agent Handoffs (LangChain Documentation) Links to an external site.](https://langchain-ai.github.io/langgraph/tutorials/multi_agent/hierarchical_agent_teams/)
- [Demystifying the Blackboard Architecture in Enterprise Multi-Agent Systems Links to an external site.](https://www.c-sharpcorner.com/article/demystifying-the-blackboard-architecture-in-enterprise-multi-agent-systems)
- [Blackboard Pattern for Multi-Agent LLMs (ReputAgent Patterns) Links to an external site.](https://reputagent.com/patterns/blackboard-pattern)
- [LangGraph vs. CrewAI vs. AutoGen: Which AI Agent Framework Should Your Enterprise Use? (Towards AI) Links to an external site.](https://pub.towardsai.net/langgraph-vs-crewai-vs-autogen-which-ai-agent-framework-should-your-enterprise-use-in-2026-3a9ebb407b09)
- [LangGraph vs. CrewAI vs. AutoGen: A Full Comparison (Medium) Links to an external site.](https://sudhamsr.medium.com/langgraph-vs-crewai-vs-autogen-a-full-comparison-for-beginners-2a70d1dcd566)
- [LangGraph Supervisor Agent: Multi-Agent Orchestration Walkthrough Links to an external site.](https://www.youtube.com/watch?v=HonlBK19F1o)
- [https://www.youtube.com/watch?v=HonlBK19F1o](https://www.youtube.com/watch?v=HonlBK19F1o)

---

## Readings 2757717 — Readings and Video Resources: Multimodal AI & Modern User Experiences: AD331 H11 28558 - F26 - Artificial Intelligence

- Canvas: https://canvas.seattlecolleges.edu/courses/46129/pages/readings-and-video-resources-multimodal-ai-and-modern-user-experiences?module_item_id=2757717

Readings and Video Resources: Multimodal AI & Modern User Experiences
1. Multimodal Vision-Language Models (VLMs) & Token Alignment
Foundational Architecture Guide — Building a Custom Vision-Language Model (Hugging Face / Medium)

Links to an external site.
Breaks down the mechanical anatomy of modern VLMs: patch extraction (PP grids), Vision Transformer (ViT/CLIP) encoders, and cross-modal adapters/projectors (MLP or Perceiver resamplers) that translate continuous pixel representations into the discrete token embedding space of an autoregressive LLM.
Research Survey — Exploring the Frontier of Vision-Language Models (arXiv)

Links to an external site.
 A systematic review detailing the progression from early dual-encoder contrastive models (CLIP) to unified autoregressive multimodal foundation decoders (LLaVA, Qwen-VL, PaliGemma).
2. Real-Time Speech-to-Speech & Low-Latency Streaming Protocols
Infrastructure Architecture — Build Real-Time Voice Streaming Applications with WebRTC (AWS Machine Learning)

Links to an external site.
 Details the systems engineering required for sub-500ms voice turn-taking: why standard HTTP/TCP triggers head-of-line blocking, how WebRTC media pipelines bypass serialization overhead, and how Voice Activity Detection (VAD) handles live user barge-in and conversational interruption.
Specification & Docs — OpenAI Realtime API Guide (WebSockets & WebRTC)

Links to an external site.
The industry-standard reference for building real-time multimodal agents. Details persistent bidirectional WebSocket/WebRTC sessions, audio token streaming, server-side turn detection, and parallel function calling over audio streams.
3. Document Understanding (Extracting Tables, Charts & Visual Layouts)
Technical Overview — What is Multimodal Document Understanding? (LlamaIndex)

Links to an external site.
Explores the architectural shift from traditional heuristic OCR toward end-to-end multimodal document parsers (Donut, LayoutLM, ColPali, Nougat). Covers 2D spatial coordinates, layout parsing (hierarchies, captions, footnotes), and visual grounding of embedded tables and charts.
Engineering Deep-Dive — Extracting Complex Tables & Forms from Multimodal PDFs (Grepsr / NeMo)

Links to an external site.
A practical guide on deconstructing multi-column documents, reconciling tabular data without column drift, and linking chart visual elements to underlying structured numerical datasets.
4. Building Streaming AI UI Components (Generative UI & Canvas Workspaces)
Architecture Guide — Beyond the Chatbot: Building Generative UI with Vercel AI SDK (VantageAI)

Links to an external site.
 Explores how to move beyond basic markdown chat bubbles toward dynamic interfaces. Details the "Router Pattern" where the LLM streams structured component identifiers and props to mount pre-built, interactive React widgets on the fly.
Developer Course & Tutorial — Builders Guide to the AI SDK (Vercel Academy)

Links to an external site.
 Practical instructions on implementing optimistic UI updates, handling Server-Sent Events (SSE) partial streams without UI re-render thrashing, and wiring up generative side-by-side canvas workspaces.
5. Recommended YouTube Video

For a practical implementation walkthrough demonstrating how to stream interactive, real-time React components directly from model completions—bridging the gap between raw token deltas, optimistic UI updates, and generative canvas layouts—watch Jack Herrington's
Generative UI with Next.js and the Vercel AI SDK
Links to an external site.
.

### Links

- [Building a Custom Vision-Language Model (Hugging Face / Medium) Links to an external site.](https://medium.com/@uthmant14/building-a-custom-vision-language-model-with-hugging-face-7d51099bfbcb)
- [Exploring the Frontier of Vision-Language Models (arXiv) Links to an external site.](https://arxiv.org/abs/2402.12451)
- [Build Real-Time Voice Streaming Applications with WebRTC (AWS Machine Learning) Links to an external site.](https://aws.amazon.com/blogs/machine-learning/build-real-time-voice-streaming-applications-with-amazon-nova-sonic-and-webrtc/)
- [OpenAI Realtime API Guide (WebSockets & WebRTC) Links to an external site.](https://platform.openai.com/docs/guides/realtime)
- [What is Multimodal Document Understanding? (LlamaIndex) Links to an external site.](https://www.llamaindex.ai/glossary/multimodal-document-understanding)
- [Extracting Complex Tables & Forms from Multimodal PDFs (Grepsr / NeMo) Links to an external site.](https://www.grepsr.com/blog/multi-modal-pdf-extraction-llm-ocr-grepsr/)
- [Beyond the Chatbot: Building Generative UI with Vercel AI SDK (VantageAI) Links to an external site.](https://medium.com/vannguardai/beyond-the-chatbot-building-generative-ui-with-vercel-ai-sdk-f8b73cec6e2b)
- [Builders Guide to the AI SDK (Vercel Academy) Links to an external site.](https://vercel.com/academy/ai-sdk)
- [Generative UI with Next.js and the Vercel AI SDK Links to an external site.](https://www.youtube.com/watch?v=xH3_l50r1g8)
- [https://www.youtube.com/watch?v=xH3_l50r1g8](https://www.youtube.com/watch?v=xH3_l50r1g8)

---

## Readings 2757718 — Readings and Video Resources: Evaluation, Guardrails & LLM Reliability: AD331 H11 28558 - F26 - Artificial Intelligence

- Canvas: https://canvas.seattlecolleges.edu/courses/46129/pages/readings-and-video-resources-evaluation-guardrails-and-llm-reliability?module_item_id=2757718

Readings and Video Resources: Evaluation, Guardrails & LLM Reliability
1. The "Evals" Paradigm & LLM-as-a-Judge Mechanics
Comprehensive Framework Guide — LLM-as-a-Judge: Top Evaluation Techniques and Best Practices (DeepEval)

Links to an external site.
 Breaks down reference-based vs. referenceless evaluation, G-Eval methodology, and Question-Answering Generation (QAG) techniques. It details how to evaluate open-ended tasks and decompose subjective grading into repeatable, discrete scoring criteria.
Practitioner Analysis — LLM-as-a-Judge Simply Explained: The Complete Guide to Run Reliable Evals (Confident AI)

Links to an external site.
Deeply investigates the failure modes of automated model judges: position bias (favoring the first candidate), verbosity bias (favoring longer responses), self-enhancement / narcissistic bias (favoring models from the same family), and how to calibrate prompts using Chain-of-Thought rubrics.
2. Evaluating the RAG Triad: Faithfulness, Relevancy & Hallucinations
Official Framework Documentation — Ragas: Evaluation Framework for Autonomous RAG Systems

Links to an external site.
The core documentation for evaluating the RAG Triad:
Faithfulness / Groundedness: Detecting factual hallucinations by asserting whether every claim in the generated text is mathematically inferable from retrieved context chunks.
Answer Relevance: Measuring whether the output directly answers the user's intent without extraneous filler.
Context Precision & Recall: Evaluating the quality and ranking of the retriever component.
Engineering Deep-Dive — Measuring Hallucination and Faithfulness in Production RAG (Arize AI)

Links to an external site.
Explores how to implement automated assertion checks to detect hallucinations in continuous integration pipelines, setting confidence intervals and calculating Cohen's Kappa against human annotator baselines.
3. Production Safety Guardrails: NeMo Guardrails vs. Llama Guard
Architecture Comparison — NeMo Guardrails vs. Llama Guard vs. Guardrails AI (Particula Tech)

Links to an external site.
 Contrasts the three primary layers of production safety:
NeMo Guardrails (NVIDIA): Dialog flow control, execution rails, and programmable state routing using Colang.
Llama Guard (Meta): A fine-tuned classifier model that evaluates input prompts and output responses against an explicit safety-risk taxonomy.
Deterministic Input/Output Validators: Regex, PII scrubbers, and programmatic schema checks.
Implementation Guide — LLM Guardrails: What They Are and How to Run Them in Production (ClickHouse Engineering)

Links to an external site.
Covers the latency trade-offs of layered guardrails: fast pre-inference filters (blocking jailbreaks and prompt injection under 10ms) vs. deep post-inference classifier passes.
4. Synthetic Test Data Generation (Evolutions & Benchmarking)
Methodology Guide — Synthetic Test Data for LLM Eval (Future AGI)

Links to an external site.
 Outlines how to bootstrap a 50-to-500 test-case golden evaluation dataset from raw enterprise documents using the Evol-Instruct approach. Explains complexity layering: reasoning evolutions, multi-context synthesis, conditional constraints, and persona injection to create rigorous, non-trivial test suites.
Research Paper — Evol-Instruct: Generating Large-Scale Diverse Instruction Data for Complex Tasks (WizardLM / Xu et al.)

Links to an external site.
The seminal research explaining automated iterative prompt rewriting (in-depth evolution and in-breadth evolution) to create synthetic evaluation benchmarks that stress-test LLM reasoning limits.

For an end-to-end hands-on tutorial demonstrating how to write programmatic test assertions, configure custom evaluation metrics (faithfulness, hallucination, relevancy), and run automated eval suites with an LLM-as-a-judge, check out this
RAG Evaluation Tutorial with DeepEval
Links to an external site.
.

### Links

- [LLM-as-a-Judge: Top Evaluation Techniques and Best Practices (DeepEval) Links to an external site.](https://deepeval.com/blog/llm-as-a-judge)
- [LLM-as-a-Judge Simply Explained: The Complete Guide to Run Reliable Evals (Confident AI) Links to an external site.](https://www.confident-ai.com/blog/why-llm-as-a-judge-is-the-best-llm-evaluation-method)
- [Ragas: Evaluation Framework for Autonomous RAG Systems Links to an external site.](https://docs.ragas.io/)
- [Measuring Hallucination and Faithfulness in Production RAG (Arize AI) Links to an external site.](https://www.google.com/search?q=https://arize.com/blog-course/rag-evaluation-metrics/)
- [NeMo Guardrails vs. Llama Guard vs. Guardrails AI (Particula Tech) Links to an external site.](https://particula.tech/blog/ai-guardrails-compared-nemo-guardrails-ai-llama-guard)
- [LLM Guardrails: What They Are and How to Run Them in Production (ClickHouse Engineering) Links to an external site.](https://clickhouse.com/resources/engineering/llm-guardrails)
- [Synthetic Test Data for LLM Eval (Future AGI) Links to an external site.](https://futureagi.com/blog/synthetic-test-data-llm-evaluation-2026/)
- [Evol-Instruct: Generating Large-Scale Diverse Instruction Data for Complex Tasks (WizardLM / Xu et al.) Links to an external site.](https://arxiv.org/abs/2304.12244)
- [RAG Evaluation Tutorial with DeepEval Links to an external site.](https://www.youtube.com/watch?v=402EyLS59ho)
- [https://www.youtube.com/watch?v=402EyLS59ho](https://www.youtube.com/watch?v=402EyLS59ho)

---

## Readings 2757719 — Readings and Video Resources: Production LLMOps: Observability, Caching & Deployment: AD331 H11 28558 - F26 - Artificial Intelligence

- Canvas: https://canvas.seattlecolleges.edu/courses/46129/pages/readings-and-video-resources-production-llmops-observability-caching-and-deployment?module_item_id=2757719

Readings and Video Resources: Production LLMOps: Observability, Caching & Deployment
1. In-Memory Semantic Caching Architecture
Architecture Deep-Dive — Semantic Caching with Redis & Vector Similarity Search (Raphael De Lio)

Links to an external site.
Explains how Redis with RediSearch and HNSW indexing eliminates redundant model invocations. Details the vector similarity workflow, converting input prompts into dense embeddings, setting cosine distance thresholds (d0.05 / similarity0.95), and avoiding cache poisoning from temporal queries.
Cloud Architecture Guide — Use Azure Managed Redis as a Semantic Cache (Microsoft Learn)

Links to an external site.
Outlines production design choices: tuning distance thresholds, configuring per-use-case TTLs (ephemeral operational data vs. long-term FAQ answers), partitioning cache namespaces by tenant/version, and implementing cache-bypass policies for personalized or tool-heavy workloads.
2. Intelligent Model Routing (Frontier vs. Fine-Tuned/SLMs)
Systems Engineering — RouteLLM: Learning to Route LLMs with Preference Data (LMSYS Org / UC Berkeley)

Links to an external site.
A blueprint for model routing. Demonstrates how to train lightweight matrix-factorization and BERT-based router classifiers to evaluate query difficulty dynamically, directing easy queries to small language models (SLMs) and reserving expensive frontier models (GPT-4o, Claude 3.5 Sonnet) for complex reasoning tasks to cut costs by over 70%.
Gateway Architecture — Smart Routing & Dynamic Model Selection (LLM Gateway Documentation)

Links to an external site.
Details how production gateways evaluate uptime, time-to-first-token (TTFT), tokens per second (TPS), and pricing matrices to dynamically switch between fine-tuned local models and hosted cloud APIs.
3. Open-Source Tracing & Distributed Observability (OpenInference, Phoenix, Langfuse)
Open-Source Tracing Specification — Arize Phoenix: Open-Source AI Observability & Tracing (Arize AI)

Links to an external site.
 The official documentation on OpenInference telemetry and OpenTelemetry-native instrumentation. Covers capturing distributed waterfall traces across multi-step agent reasoning, tool dispatches, token expenditures, and latency bottlenecks without vendor lock-in.
Platform Architecture — Langfuse: Open-Source LLM Engineering Platform

Links to an external site.
Deconstructs how to instrument agentic backends using Python decorators and SDKs, recording input/output token counts, session threads, cost accounting per user/tenant, and linking user feedback signals to specific execution traces.
4. Gateways, Rate Limiting, Fallbacks & Blue/Green Deployments
Systems Architecture — What Is LLM Fallback and How It Works in Production (TrueFoundry)

Links to an external site.
 Explores production resiliency patterns: setting token-bucket rate limits per tenant, managing provider HTTP 429 errors, and configuring circuit breakers that cascade from primary models to secondary providers seamlessly without throwing unhandled exceptions to users.
DevOps / MLOps Guide — Canary & Blue/Green Deployment Patterns for GenAI Microservices (AWS Architecture Center)

Links to an external site.
Covers zero-downtime deployment strategies for model updates: routing a fraction of live traffic (e.g., 5%) to a "green" prompt template or fine-tuned model checkpoint, monitoring trace error rates and hallucination metrics in real time, and rolling back automatically if latency or refusal rates spike.
5. Recommended YouTube Video

For an end-to-end tutorial demonstrating how to integrate open-source distributed tracing, instrument agent reasoning steps, and monitor token usage and latency in real time using OpenInference, watch Arize AI's
Getting Started with Phoenix: Tracing, Evals, and AI Observability
Links to an external site.
.

### Links

- [Semantic Caching with Redis & Vector Similarity Search (Raphael De Lio) Links to an external site.](https://medium.com/redis-with-raphael-de-lio/semantic-caching-with-spring-ai-redis-1bf0db4473d1)
- [Use Azure Managed Redis as a Semantic Cache (Microsoft Learn) Links to an external site.](https://learn.microsoft.com/en-us/azure/redis/tutorial-semantic-cache)
- [RouteLLM: Learning to Route LLMs with Preference Data (LMSYS Org / UC Berkeley) Links to an external site.](https://lmsys.org/blog/2024-07-01-routellm/)
- [Smart Routing & Dynamic Model Selection (LLM Gateway Documentation) Links to an external site.](https://docs.llmgateway.io/features/routing)
- [Arize Phoenix: Open-Source AI Observability & Tracing (Arize AI) Links to an external site.](https://arize.com/phoenix/)
- [Langfuse: Open-Source LLM Engineering Platform Links to an external site.](https://langfuse.com/docs)
- [What Is LLM Fallback and How It Works in Production (TrueFoundry) Links to an external site.](https://www.truefoundry.com/blog/what-is-llm-fallback)
- [Canary & Blue/Green Deployment Patterns for GenAI Microservices (AWS Architecture Center) Links to an external site.](https://aws.amazon.com/blogs/machine-learning/)
- [Getting Started with Phoenix: Tracing, Evals, and AI Observability Links to an external site.](https://www.youtube.com/watch?v=R9K1uM8v-F8)
- [https://www.youtube.com/watch?v=R9K1uM8v-F8](https://www.youtube.com/watch?v=R9K1uM8v-F8)

