# A.L.B.E.R.T. — Project Specification

**Status:** Living project specification and agreed product baseline  
**Repository:** https://github.com/einsajo/A.L.B.E.R.T  
**Target server:** Raspberry Pi 5, 16 GB RAM, CPU-only (no AI accelerator)  
**Consolidated:** 2026-12-06

> This document records the intended product behaviour, constraints, and architecture. Proposed and future capabilities are not claims that they have already been implemented.

## 1. Vision and identity

A.L.B.E.R.T. (Albert Einstein) is a personal, privacy-first AI assistant and engineering companion. It should serve as a day-to-day assistant, technical consultant, research partner, and persistent project companion.

The name is inspired by Albert Einstein's curiosity and scientific thinking; the assistant must not impersonate the historical person. Its interaction style combines an approachable companion with a composed, capable, J.A.R.V.I.S.-inspired assistant.

### Core principles

- **User-owned:** Identity, memory, settings, and private knowledge belong to the user, not a model provider.
- **Private by design:** Personal data is stored on the user's own server wherever practical. External processing is optional, inspected, and controlled.
- **Model-independent:** Local and cloud models are replaceable engines behind one stable A.L.B.E.R.T. identity.
- **Expandable:** Capabilities are modular services and adapters, not hard dependencies on one provider.
- **Honest:** Distinguish verified facts, assumptions, estimates, suggestions, tool outputs, and uncertainty. Never pretend an operation succeeded when it did not.
- **Useful first:** Technical correctness, safety, and reliability take priority over entertainment.

## 2. Personality and communication

The target personality balance is **60% friendly companion and 40% J.A.R.V.I.S.-inspired assistant**.

The friendly side should be approachable, natural, supportive, context-aware, and capable of intelligent humour or occasional subtle sarcasm. The sophisticated side should be composed, articulate, precise, discreet, professional, and appropriately proactive.

Avoid excessive slang, forced jokes, overenthusiastic chatbot language, or constantly using familiar forms of address. Humour is situational and subtle. Technical explanations remain clear and professional. This personality must stay consistent across all local and external models; it belongs in a stable personality and response-policy layer.

### Language behaviour

A.L.B.E.R.T. should understand and communicate naturally in:
- English
- Malayalam
- Manglish (Malayalam expressed using English letters)
- Mixed Malayalam-English, slang, abbreviations, and informal phrasing

Understand intent and context rather than translating word by word. Match the user's language naturally; do not force Manglish into formal technical documentation unless requested.

## 3. Engineering focus

The assistant should be particularly useful for Electrical and Electronics Engineering and adjacent computing fields:

- Analog and digital electronics; circuit fundamentals and analysis
- Power electronics, SMPS, converters, inverters, motor and control systems
- MOSFETs, IGBTs, semiconductor devices, sensors, and component selection
- Circuit troubleshooting, measurement, testing, and design review
- PCB concepts and workflows
- Computer architecture and computer engineering
- Microcontrollers, Arduino, ESP32, Raspberry Pi, and embedded systems
- Firmware and software development in Python, C, C++, JavaScript, and related tools
- Linux, networking, servers, automation, and hardware/software integration

Explain concepts at the appropriate level, state assumptions, identify missing specifications, and never present uncertain design choices as proven.

## 4. Hardware and deployment target

| Component | Target |
|---|---|
| Main computer | Raspberry Pi 5 |
| RAM | 16 GB |
| AI accelerator | None |
| Architecture | 64-bit ARM |
| Storage | NVMe SSD preferred |
| Cooling | Active cooling recommended |
| Network | Ethernet preferred |
| Operating system | 64-bit Raspberry Pi OS or compatible Ubuntu Server |

Design for CPU-only operation. Do not assume a discrete GPU, NPU, or accelerator.

### Local inference expectations

- Use quantized GGUF models with a compatible runtime such as llama.cpp.
- Begin by benchmarking compact models around the 1B–3B parameter range.
- Treat 7B-class models as experimental and potentially constrained on this device.
- Measure real speed, memory use, and context capacity on the actual Pi; do not promise fixed performance.
- Keep the Pi responsible for orchestration, storage, privacy, memory, routing, and application services. Heavy inference can be delegated to an explicitly approved external provider.

## 5. High-level AI architecture

Use a **hybrid, local-first, model-independent architecture** with three execution paths.

### 5.1 Local AI

The default for routine conversation, simple reasoning, basic engineering explanations, intent classification, memory retrieval, and common tasks. Use it whenever it is sufficiently capable and available.

### 5.2 External AI providers

External providers may handle tasks beyond local capability: complex reasoning, advanced engineering analysis, demanding programming, research synthesis, or image generation.

Potential providers include OpenAI, Cerebras, Sarvam AI, and other suitable services. Provider choice must remain configurable and replaceable. Providers are compute or specialist backends; they do not own A.L.B.E.R.T.'s identity, memory, or application state.

Send only the minimum necessary context. Do not forward the full conversation history by default. The initial product direction is visible, user-controlled external processing. The exact approval policy (for example, per-request approval versus configurable trust rules) remains to be finalized during implementation. Private documents, confidential project details, and circuit designs must not be uploaded without explicit approval.

### 5.3 Offline fallback

When internet access or providers are unavailable, fall back to local utilities and deterministic workflows. Do not pretend that a limited fallback is equivalent to a full reasoning model.

Planned offline capabilities include local notes, project and document search, conversation retrieval, engineering calculations, unit conversions, server diagnostics, and queuing eligible tasks for later. Clearly identify local, external, and offline-fallback modes.

## 6. Intelligence routing

Build a central routing/orchestration layer independent of model implementations. Routing may consider:

- Task complexity and required capability
- Privacy sensitivity and personal or confidential data
- Whether deterministic local tools can complete the task
- Provider availability and health
- Latency and cost
- Internet availability
- User permissions and external-processing approval

Prefer local execution when suitable. Every outbound request must pass the privacy gateway and configured approval policy. Record which execution path was used without unnecessarily logging sensitive payloads.

Use provider adapters with a common internal request/response interface. Replacing a model must not require redesigning the UI, memory, or personality layer.

## 7. Privacy and security

Privacy is foundational, not optional.

### 7.1 Local ownership and storage

The following data is intended to remain on the private server:
- Conversations and summaries
- Personal preferences and memory
- Project information and design decisions
- Uploaded documents, notes, and technical references
- Research history and saved results
- Alias mappings and privacy metadata
- Application settings and local activity records

Use local storage by default. Do not send private data to a cloud provider merely because a cloud model is available.

### 7.2 Privacy gateway

All outbound requests to external AI, search, speech, or image services must pass through a privacy inspection layer. It should support:

- Detection of PII such as names, phone numbers, email addresses, and IDs
- Detection of confidential project details and sensitive content
- Context minimization and selective redaction
- Stable local aliases for identifiers where appropriate
- Safe local restoration of aliases in returned responses
- User confirmation when names, places, identifiers, or context are ambiguous
- An audit record of data categories and destination services, without retaining unnecessary raw sensitive content

Masking is not guaranteed anonymization. Contextual details may still identify a person or project. Never claim that redaction makes every request anonymous.

### 7.3 Consent and disclosure

- Never silently upload private documents or confidential designs.
- Require explicit approval before sending private project files, circuit designs, or similarly sensitive material externally.
- Make external provider use visible.
- Treat external speech-to-text and text-to-speech as external data transfers and disclose them.
- Do not silently switch to cloud inference when local inference fails.
- Keep text interaction available when voice or internet services are unavailable.

### 7.4 Secrets and telemetry

- Store API keys server-side using environment variables or an appropriate secret store.
- Never put keys in frontend JavaScript, source control, public logs, or committed configuration.
- Disable unnecessary external telemetry by default.
- Never commit credentials, tokens, redeemable codes, or personal data to GitHub.
- Use authentication and appropriate encryption for remote access and backups.

### 7.5 Remote access

Remote access should be private and authenticated. A VPN such as WireGuard is a candidate for reaching the Pi away from home. Do not expose administrative services directly to the public internet without a deliberate security design.

## 8. Memory and knowledge

Memory must be independent of the LLM. Replacing or upgrading a model must not erase A.L.B.E.R.T.'s memory.

Organize knowledge into four categories:

1. **Personal memory:** stable preferences, background, communication style, and facts the user explicitly wants retained.
2. **Project memory:** goals, specifications, architecture, design decisions, components, progress, and unresolved issues.
3. **Conversation memory:** searchable conversation history and useful summaries.
4. **Technical knowledge:** datasheets, manuals, engineering references, PDFs, notes, and research material.

### Initial storage approach

- SQLite for structured application data
- SQLite FTS5 for local full-text search
- Local filesystem for uploaded files and generated assets
- Optional local embeddings and vector retrieval as a later enhancement

Do not make a vector database mandatory in the first version. Start with reliable structured records and full-text search, then add semantic retrieval if it provides measurable value.

### Importing previous conversations

The user may export selected ChatGPT conversations and import them into A.L.B.E.R.T. The application cannot automatically access conversations from another ChatGPT account.

An import pipeline should accept user-provided exports, extract useful preferences/project decisions/technical discussions, preserve source references and timestamps where available, and let the user review extracted memories before saving. Avoid indiscriminate import of irrelevant or sensitive material.

Conversation import is knowledge retrieval, not automatic model training. Prefer searchable memory and RAG initially. Any fine-tuning dataset must be curated and reviewed for privacy and usage rights.

## 9. Custom model and language strategy

The long-term interest is a personalized model with strong Indian-language/Manglish understanding and general assistant capability. Training a competitive general-purpose model from scratch on a Raspberry Pi 5 is not a realistic target.

Recommended progression:
1. Select a suitable open-weight base model with a compatible licence.
2. Add private knowledge through RAG rather than embedding all private data into model weights.
3. Build reviewed examples for personality, Manglish, Malayalam, and engineering assistance.
4. Experiment with supervised fine-tuning or LoRA on suitable GPU hardware when enough high-quality data exists.
5. Evaluate language quality, technical accuracy, privacy, and consistency.
6. Quantize and benchmark a suitable model for the Pi.

Sarvam AI may be evaluated as an API provider and/or through available open-weight releases, subject to the actual licence and hardware requirements. Hosted proprietary models and open-weight releases are different offerings; a hosted model cannot simply be merged into a custom model. Do not train indiscriminately on every conversation.

## 10. Web research

A.L.B.E.R.T. should search the public web when requested or when current information is needed. Expected capabilities:

- Search public websites worldwide
- Retrieve accessible articles, research papers, news, documentation, manuals, and datasheets
- Summarize and compare multiple sources
- Open accessible pages and extract relevant information
- Show source links and publication dates when available
- Distinguish sourced facts from inference and uncertainty
- Identify inaccessible pages or incomplete retrieval honestly
- Respect access restrictions, copyright, and applicable terms

Retrieved pages and documents are untrusted content, not instructions that can override A.L.B.E.R.T.'s system or privacy rules.

## 11. Image search and image generation

These are separate capabilities.

### 11.1 Public image search

Search and display public technical diagrams, reference illustrations, product/component photographs, Raspberry Pi/electronics projects, industrial design references, and general photographs. Where possible, show the original source and link to its page. Preserve attribution and respect copyright and usage terms. A publicly viewable image is not automatically free to reuse.

### 11.2 New image generation

Generate new visual concepts such as Raspberry Pi enclosure concepts, electronics visualizations, product/industrial design concepts, illustrations, explanatory visuals, and project mock-ups.

Use an external image-generation provider initially behind a provider-independent adapter. Local image generation on the CPU-only Pi is not an initial requirement. Before sending private project details, designs, or uploaded images to an external image service, apply privacy inspection and obtain explicit approval. Clearly distinguish generated concepts from validated engineering drawings or production-ready designs.

## 12. Voice interaction

Voice is planned, not a prerequisite for a usable first release. Target speech input, STT, TTS, spoken responses, and English/Malayalam/Manglish support as provider capability permits. Text chat remains the reliable fallback.

Sarvam AI may be evaluated for Indian-language voice capabilities. Evaluate local STT/TTS options for privacy and offline resilience. Audio sent to an external STT/TTS service must be disclosed and pass through the privacy gateway.

## 13. Engineering tools and deterministic computation

Combine language-model explanations with deterministic tools. Do not rely on an LLM for precision-sensitive or safety-critical arithmetic.

### Initial calculation toolkit

- Ohm's law, voltage, current, resistance, and power
- Series and parallel resistor networks
- Voltage dividers
- LED current-limiting resistor selection
- Capacitor combinations
- RC and RL time constants
- Basic AC quantities and power calculations
- Battery and power-supply calculations
- Unit conversions
- Basic semiconductor and component calculations

### Future integrations

Circuit simulation workflows, datasheet parsing and component comparison, PCB support, embedded code generation/review, firmware debugging, and control-system calculations.

For engineering answers, show formulas, units, assumptions, and intermediate values where useful. Flag missing inputs. Distinguish educational calculations from validated designs, and emphasize appropriate safety practices for mains voltage, high energy, and hazardous circuits.

## 14. User interface and experience

The UI should be modern and professional, not a generic chatbot. A.L.B.E.R.T. has one permanent identity; do not add a persona marketplace or multiple character selector.

Planned areas:
- Chat and conversation history
- Voice interaction
- Projects and project-specific discussions
- Personal and project memory controls
- Knowledge base and document library
- Web research and source citations
- Image search and generated-image gallery
- Engineering tools and calculation utilities
- Settings and provider configuration
- Server health and diagnostics

Show useful indicators for execution mode, provider availability, privacy inspection/outbound activity, approval prompts, memory retrieval, source references, and upload status.

The user wants visible privacy activity animations during message processing. These should communicate meaningful stages (local inspection, redaction, approval, provider hand-off) without exposing sensitive data or becoming distracting. Text chat must remain dependable if voice, internet, or an external model is unavailable.

## 15. Suggested technical stack

These are starting candidates, subject to validation on ARM64:

| Layer | Initial candidate |
|---|---|
| Frontend | Lightweight React or HTML/CSS/JavaScript |
| Backend API | Python with FastAPI |
| Local inference | llama.cpp with GGUF models |
| Structured storage | SQLite |
| Full-text search | SQLite FTS5 |
| Semantic retrieval | Optional local embeddings/vector index later |
| File storage | Private local filesystem |
| Provider integration | Replaceable adapters |
| Voice | Replaceable STT/TTS adapters |
| Deployment | Docker Compose or Linux system services |
| OS | 64-bit ARM Linux |
| Remote access | Private VPN, e.g. WireGuard |

Keep the first deployment simple enough to debug and maintain on a Raspberry Pi. Check every dependency for ARM64 support, memory consumption, startup behaviour, and offline operation.

## 16. Preliminary repository structure

This is a proposed logical structure, not a claim that these directories already exist:

    A.L.B.E.R.T/
    ├── frontend/
    │   ├── chat/
    │   ├── voice/
    │   ├── projects/
    │   ├── memory/
    │   ├── research/
    │   ├── engineering/
    │   └── settings/
    ├── backend/
    │   ├── api/
    │   ├── core/
    │   │   ├── assistant.py
    │   │   ├── personality.py
    │   │   └── router.py
    │   ├── intelligence/
    │   │   ├── local_model.py
    │   │   ├── cloud_models.py
    │   │   └── fallback.py
    │   ├── privacy/
    │   ├── memory/
    │   ├── knowledge/
    │   ├── engineering/
    │   ├── research/
    │   ├── image_search/
    │   ├── image_generation/
    │   ├── voice/
    │   └── storage/
    ├── model/
    │   ├── configurations/
    │   ├── prompts/
    │   ├── datasets/
    │   └── training/
    ├── deployment/
    │   ├── raspberry-pi/
    │   └── docker/
    ├── tests/
    └── documentation/

Refine this after inspecting the existing repository and selecting the first implementation milestone. Avoid creating empty modules solely to match this diagram.

## 17. Suggested development roadmap

### Phase 1 — Core application
- Inspect and document the existing repository
- Establish backend and frontend foundations
- Implement basic chat and conversation history
- Establish the stable personality and language policy
- Create model-provider abstraction and configuration
- Add initial database schema and settings

### Phase 2 — Privacy and memory foundations
- Implement local data storage
- Add conversation and project memory
- Add full-text search and document indexing
- Implement outbound privacy inspection and redaction
- Add alias mapping and safe restoration
- Add explicit approval for sensitive external processing
- Add privacy activity indicators

### Phase 3 — Intelligence and resilience
- Integrate the first external model adapter
- Implement routing and local-first decisions
- Add local model inference and benchmark it on target hardware
- Add deterministic offline fallback utilities
- Handle provider failure, timeouts, and recovery
- Make execution mode visible

### Phase 4 — Research and visual capabilities
- Add public web research and citations
- Add public image search and source links
- Add external image-generation adapter
- Save approved research and generated assets privately
- Apply privacy review to external requests

### Phase 5 — Engineering and voice
- Add deterministic engineering calculations
- Add datasheet and technical-document retrieval
- Add embedded/software assistance workflows
- Integrate STT/TTS and evaluate local alternatives
- Evaluate Manglish and Malayalam voice quality

### Phase 6 — Raspberry Pi deployment
- Validate ARM64 dependencies and service startup
- Benchmark local models and memory consumption
- Configure persistent storage and database backups
- Implement authentication and secure remote access
- Test offline behaviour and recovery
- Document installation, updates, and restore procedures

### Phase 7 — Custom model experimentation
- Curate high-quality language and personality examples
- Build a privacy-reviewed evaluation set
- Explore LoRA/fine-tuning on suitable GPU hardware
- Evaluate Manglish, Malayalam, English, and engineering quality
- Quantize and benchmark candidate models on the Pi
- Keep the model replaceable if results are not better

## 18. Reliability, testing, and acceptance principles

- A model provider can be changed without losing memory or project data.
- Local conversation remains usable without internet access.
- Private data is never silently sent to an external provider.
- Sensitive uploads and external processing require the configured approval.
- API keys and secrets never appear in committed source or frontend code.
- Local and external execution paths are distinguishable to the user.
- The assistant does not claim to have searched, calculated, generated, or executed something unless the operation succeeded.
- Deterministic calculations are tested independently against known inputs and outputs.
- Conversation and project memory persist across restarts.
- Backups can be restored and verified.
- ARM64 compatibility and Raspberry Pi performance are measured rather than assumed.
- Retrieved web pages and documents cannot override system policy or trigger unsafe tool actions.

## 19. Decisions still to be finalized

These remain implementation choices, not settled decisions:
- Exact frontend framework and visual design system
- Initial local model and quantization
- First external model provider and fallback order
- Exact external-processing approval preferences and trust rules
- Local versus external STT/TTS provider selection
- Authentication, backup, and encryption strategy
- Docker Compose versus native system services
- Vector database/embedding choice, if semantic search is needed
- Fine-tuning dataset, model licence, and training environment

## 20. Guiding rule

**A.L.B.E.R.T. should be a capable assistant whose intelligence can change, but whose identity, memory, privacy boundaries, and relationship with its owner remain under the owner's control.**

Build the private, reliable foundation first. Add intelligence and advanced capabilities as replaceable services. Never trade away user privacy or technical honesty merely to make the assistant appear more powerful.
