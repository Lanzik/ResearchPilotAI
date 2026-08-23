# ResearchPilot Phase 6 — LLM API Cost Analysis, Model Recommendations & Production Challenges

> This document extends the project proposal (پروپوزال طراحی و پیاده‌سازی زیرساخت پلتفرم دستیار هوشمند پژوهش).  
> It covers: API pricing, self-hosted GPU costs, model recommendations per feature, and production challenges for commercialisation.

---

## 1. Project Feature Map (for cost sizing)

Before pricing, we map each platform feature to the type of LLM usage it needs:

| Feature | LLM Task Type | Context Size | Frequency |
|---------|--------------|-------------|-----------|
| Multi-round paper search (agentic) | Planning + follow-up queries | Short (~1k tokens) | High (every search) |
| STORM perspective generation | Creative reasoning | Medium (~4k tokens) | Medium |
| STORM expert conversations | Long dialogue | Large (~8–16k tokens) | Medium |
| Style blueprint (mimetic writing) | Analysis + extraction | Large (~8k tokens) | Low–Medium |
| Section drafting with citations | Long-form generation | Large (~16–32k tokens) | Medium |
| Section revision | Edit + reasoning | Medium (~8k tokens) | Medium |
| Idea novelty checker | Semantic embedding | Short | High |
| Plagiarism / AI detection | Third-party API | N/A | Per request |
| Collection synthesis | Summarisation | Medium (~8k tokens) | Medium |
| RAG chat | Retrieval + generation | Medium (~4k tokens) | High |

---

## 2. API Pricing (as of 2025–2026)

> All prices are per **1M tokens** (input / output). Output tokens cost 3–5× more than input at most providers.

### 2.1 OpenAI

| Model | Input ($/1M) | Output ($/1M) | Context | Best For |
|-------|-------------|--------------|---------|----------|
| GPT-4.1 | $2.00 | $8.00 | 1M | High-quality drafting, reasoning |
| GPT-4.1 mini | $0.40 | $1.60 | 1M | Agentic planning, short tasks |
| GPT-4.1 nano | $0.10 | $0.40 | 1M | Embeddings, classification, light routing |
| GPT-4o | $2.50 | $10.00 | 128k | Multimodal (PDF images) |
| o3 (reasoning) | $10.00 | $40.00 | 200k | Complex reasoning tasks only |
| o4-mini | $1.10 | $4.40 | 200k | Balanced reasoning budget |

**OpenAI Embeddings:**
- `text-embedding-3-small`: **$0.02 / 1M tokens** — semantic search, novelty checker
- `text-embedding-3-large`: **$0.13 / 1M tokens** — high-accuracy idea similarity

### 2.2 Anthropic (Claude)

| Model | Input ($/1M) | Output ($/1M) | Context | Best For |
|-------|-------------|--------------|---------|----------|
| Claude Opus 4 | $15.00 | $75.00 | 200k | Very complex synthesis, premium tier |
| Claude Sonnet 4 | $3.00 | $15.00 | 200k | Style blueprint, expert conversations |
| Claude Haiku 3.5 | $0.80 | $4.00 | 200k | Fast agentic tasks, RAG chat |
| Claude Haiku 3 | $0.25 | $1.25 | 200k | High-volume, cost-sensitive workflows |

**Claude strengths for this project:**  
- Best 200k context window → ideal for full paper corpus ingestion  
- Exceptional instruction following → mimetic writing quality  
- Extended thinking mode (Sonnet/Opus) → STORM conversations

### 2.3 Google (Gemini via Vertex AI / AI Studio)

| Model | Input ($/1M) | Output ($/1M) | Context | Best For |
|-------|-------------|--------------|---------|----------|
| Gemini 2.5 Pro | $1.25 (≤200k) / $2.50 (>200k) | $10.00 / $15.00 | 1M | Large paper corpus, synthesis |
| Gemini 2.5 Flash | $0.15 (≤200k) / $0.30 (>200k) | $0.60 / $0.85 | 1M | Agentic pipeline, high volume |
| Gemini 2.5 Flash-Lite | $0.02 | $0.10 | 1M | Routing, classification, embeddings |
| Gemini 1.5 Flash-8B | $0.0375 | $0.15 | 1M | Cheapest fast inference |

**Gemini strengths:**  
- 1M context window → ingest entire author corpus in one call  
- Free tier on AI Studio (generous quota for prototyping)  
- Native multimodality → future PDF/figure extraction

### 2.4 Mistral AI

| Model | Input ($/1M) | Output ($/1M) | Context | Best For |
|-------|-------------|--------------|---------|----------|
| Mistral Large 2 | $2.00 | $6.00 | 128k | European data-residency, drafting |
| Mistral Small 3.1 | $0.10 | $0.30 | 128k | Agentic tasks, cheap reasoning |
| Codestral | $0.20 | $0.60 | 256k | Code generation (backend dev) |
| Mistral Embed | $0.10 | — | — | Semantic embeddings |

### 2.5 Cohere

| Model | Input ($/1M) | Output ($/1M) | Notes |
|-------|-------------|--------------|-------|
| Command R+ | $2.50 | $10.00 | RAG-optimised, citations |
| Command R | $0.15 | $0.60 | High-volume RAG, retrieval |
| Embed v3 | $0.10 | — | Best-in-class academic embeddings |
| Rerank v3 | $2.00 / 1M searches | — | Re-ranking paper search results |

**Cohere strengths for this project:**  
- Command R is purpose-built for RAG with grounded citations  
- Rerank API is ideal for re-ordering paper search results by relevance

### 2.6 Third-Party Research APIs

| Service | Pricing | Usage in Project |
|---------|---------|-----------------|
| Semantic Scholar (S2) | **Free** (rate-limited) / Partner tier | Paper graph, SPECTER embeddings |
| OpenAlex | **Free** (CC0) | Paper metadata, author disambiguation |
| arXiv | **Free** | Preprint access |
| Elicit API | ~$0.02–0.05 per query (Beta) | Structured extraction (sample size, methods) |
| Consensus API | Contact for pricing (~$0.05/query) | Evidence-weighted answers |
| Copyleaks API | ~$9.99–$199/month (plan-based) | Plagiarism detection |
| Turnitin API | Enterprise pricing ($$$) | Academic institution integrations |
| Zeta Alpha / Iris.ai | Enterprise | Deep semantic academic search |

---

## 3. Monthly Cost Estimates — Cloud API Route

Assumptions: **500 active users/month**, average session = 3 feature uses.

### 3.1 Conservative (GPT-4.1 mini + Claude Haiku 3)

| Feature | Model | Est. tokens/req | Reqs/month | Monthly Cost |
|---------|-------|----------------|-----------|-------------|
| Agentic search planning | GPT-4.1 mini | 2k | 5,000 | ~$4 |
| STORM perspectives | GPT-4.1 mini | 6k | 1,500 | ~$3.60 |
| STORM conversations | Claude Haiku 3 | 20k | 1,500 | ~$9 |
| Style blueprint | Claude Haiku 3.5 | 12k | 800 | ~$6.40 |
| Section drafting | GPT-4.1 | 30k | 1,000 | ~$240 |
| RAG chat | GPT-4.1 mini | 5k | 3,000 | ~$6 |
| Embeddings (novelty) | text-embedding-3-small | 2k | 2,000 | <$0.10 |
| Plagiarism (Copyleaks) | External API | — | 800 | ~$25 |
| **Total** | | | | **~$294/month** |

### 3.2 Premium (GPT-4.1 + Claude Sonnet 4)

| Feature | Model | Est. Monthly Cost |
|---------|-------|-----------------|
| Agentic search | GPT-4.1 | ~$20 |
| STORM pipeline | Claude Sonnet 4 | ~$90 |
| Mimetic drafting | GPT-4.1 | ~$480 |
| RAG chat | Claude Haiku 3.5 | ~$30 |
| Embeddings | text-embedding-3-large | ~$2 |
| Plagiarism | Turnitin | ~$200 |
| **Total** | | **~$822/month** |

### 3.3 Cost Per User (500 users)
- Conservative: **$0.59 / user / month**
- Premium: **$1.64 / user / month**

**Break-even SaaS pricing:** at 30% margin, charge **$3–7/user/month** to be profitable.

---

## 4. Self-Hosted GPU Route

### 4.1 Recommended Open-Source Models

| Feature | Recommended Model | Size | VRAM Needed |
|---------|-----------------|------|------------|
| Agentic planning, RAG chat | **Llama 3.3 70B** | 70B (Q4) | 40GB |
| STORM conversations, drafting | **Qwen 2.5 72B** | 72B (Q4) | 40GB |
| Style blueprint, synthesis | **Mistral Large 2 (open weights)** | 123B (Q4) | 70GB |
| Fast routing, classification | **Llama 3.2 3B / Gemma 2 9B** | 3–9B | 8GB |
| Embeddings / semantic search | **nomic-embed-text / BGE-M3** | ~0.3B | 2GB |
| Fine-tuning (mimetic writing) | **Llama 3.1 8B (fine-tune base)** | 8B | 16GB (train) |

### 4.2 GPU Hardware Options

#### Option A — Rent from Cloud (recommended to start)

| Provider | GPU | VRAM | Price/hour | Monthly (24/7) |
|---------|-----|------|-----------|---------------|
| RunPod | RTX 4090 | 24GB | $0.44 | ~$317 |
| RunPod | A100 80GB | 80GB | $1.99 | ~$1,432 |
| RunPod | 2× A100 80GB | 160GB | $3.98 | ~$2,865 |
| Lambda Labs | H100 80GB | 80GB | $2.49 | ~$1,793 |
| Vast.ai | RTX 3090 × 2 | 48GB | ~$0.60 | ~$432 |
| Together.ai | Inference API (hosted open) | — | per token (see below) |

**Together.ai hosted open models (no GPU management):**
- Llama 3.3 70B: $0.88/1M input, $0.88/1M output
- Qwen 2.5 72B: $0.90/1M tokens
- Llama 3.1 8B: $0.18/1M tokens
- 10–20× cheaper than OpenAI for equivalent quality tiers

#### Option B — Own Hardware (buy GPU)

| GPU | VRAM | Purchase Price | Best Model Size | Inference Speed |
|-----|------|---------------|----------------|----------------|
| RTX 4090 | 24GB | ~$1,800 | 13B–30B (Q4) | Fast |
| 2× RTX 4090 | 48GB | ~$3,600 | 70B (Q4) | Good |
| RTX 6000 Ada | 48GB | ~$6,800 | 70B (Q4) | Good + reliable |
| A100 80GB (used) | 80GB | ~$8,000–12,000 | 70B full precision | Excellent |
| 2× A100 80GB | 160GB | ~$16,000–24,000 | 120B–180B | Production-ready |
| H100 80GB (new) | 80GB | ~$30,000–35,000 | 70B–120B (full) | Best available |

**Electricity cost (own GPU):**
- A100 draws ~400W → 0.4 kWh × $0.10 × 8,760h = **~$350/year**
- In Iran with subsidised electricity: significantly lower

#### Option C — Dedicated server (VPS/Bare Metal)

| Provider | Config | Monthly |
|---------|--------|---------|
| Hetzner (Germany) | Dedicated RTX 4000 | ~€120/month |
| OVH | 2× RTX 3090 | ~€300/month |
| LeaseWeb | A100 bare metal | ~$2,500/month |

### 4.3 Self-Hosted Monthly Cost Estimates

| Setup | Hardware | Electricity | Maintenance | Total/month |
|-------|---------|------------|-------------|-------------|
| Minimal (RunPod 4090) | $317 | — | — | **~$317** |
| Mid-tier (2× A100 RunPod) | $2,865 | — | — | **~$2,865** |
| Own 2× RTX 4090 (amortised 3yr) | $100 | $10 | $20 | **~$130** |
| Own 2× A100 (amortised 3yr) | $555 | $35 | $50 | **~$640** |
| Together.ai (500 users, conservative) | — | — | — | **~$180** |

---

## 5. Model Recommendations Per Feature

### 5.1 For API (Cloud) Route

| Feature | Primary (Quality) | Secondary (Budget) | Reason |
|---------|-----------------|-------------------|--------|
| STORM perspectives & conversations | **Claude Sonnet 4** | GPT-4.1 mini | 200k context, instruction following |
| Mimetic writing / style blueprint | **Claude Sonnet 4** or **GPT-4.1** | Mistral Large 2 | Nuanced tone, long output |
| Section drafting with citations | **GPT-4.1** | Claude Haiku 3.5 | Factual grounding, citation accuracy |
| Agentic search planning | **GPT-4.1 mini** | Gemini 2.5 Flash | Fast, cheap, structured output |
| RAG chat | **GPT-4.1 mini** or **Command R** | Gemini Flash Lite | RAG-optimised |
| Embeddings / novelty checker | **text-embedding-3-small** | Gemini embed | Cheapest accurate semantic search |
| Paper re-ranking | **Cohere Rerank v3** | Cross-encoder local | Purpose-built for ranking |
| Plagiarism detection | **Copyleaks API** | iThenticate | Academic + AI detection |

### 5.2 For Self-Hosted Route

| Feature | Recommended Model | Notes |
|---------|-----------------|-------|
| STORM pipeline | **Qwen 2.5 72B** (Q4) | Best open reasoning, multilingual |
| Mimetic writing | **Llama 3.3 70B** fine-tuned | Fine-tune on professor's corpus |
| Fast agentic tasks | **Llama 3.2 3B** or **Phi-4** | Low latency routing |
| Embeddings | **BGE-M3** or **nomic-embed** | Free, multilingual, strong on academic text |
| Fine-tuning base | **Llama 3.1 8B** | LoRA fine-tune for each professor style |

---

## 6. API vs. Self-Hosted: Decision Framework

| Criterion | Cloud API | Self-Hosted |
|-----------|----------|-------------|
| **Startup cost** | ✅ $0 upfront | ❌ $3,600–$35,000 hardware |
| **Monthly cost at 500 users** | ✅ $300–$800 | ⚠️ $130–$640 (after amortisation) |
| **Monthly cost at 5,000 users** | ❌ $3,000–$8,000 | ✅ ~$650–$900 (same hardware) |
| **Latency** | ⚠️ 1–5 sec (network) | ✅ <1 sec (local) |
| **Data privacy** | ❌ Data sent to US company | ✅ Full control |
| **Compliance (GDPR, Iran)** | ⚠️ Jurisdiction risk | ✅ On-premise possible |
| **Model quality** | ✅ GPT-4.1 / Claude best | ⚠️ Open models 80–90% of quality |
| **Fine-tuning (professor style)** | ❌ Expensive, limited | ✅ Full LoRA fine-tune |
| **Maintenance** | ✅ Zero ops | ❌ DevOps required |
| **Scaling** | ✅ Instant auto-scale | ❌ Manual GPU provisioning |
| **Internet dependency** | ❌ Required | ✅ Can run offline |

**Recommendation:**
- **Phase 6 (MVP/prototype):** Use Together.ai + OpenAI GPT-4.1 mini for low cost with zero ops.
- **Phase 7 (growth, 1k+ users):** Migrate compute-heavy features (drafting, STORM) to 2× A100 self-hosted or RunPod reserved instances.
- **Phase 8 (scale, 10k+ users):** Full self-hosted with fine-tuned models per institutional client.

---

## 7. Recommended Hybrid Architecture (Cost-Optimised)

```
User Request
    │
    ├─ Fast/cheap tasks ──► Together.ai (Llama 3.2 3B)     $0.06/1M tokens
    │   (routing, intent classification)
    │
    ├─ Search planning ───► GPT-4.1 mini                   $0.40/1M input
    │   (structured JSON output)
    │
    ├─ STORM conversations ► Claude Haiku 3.5              $0.80/1M input
    │   (long dialogue, budget)
    │
    ├─ High-quality drafting ► GPT-4.1 OR                  $2.00/1M input
    │   (user's choice tier)     Claude Sonnet 4           $3.00/1M input
    │
    ├─ Embeddings ────────► text-embedding-3-small         $0.02/1M tokens
    │   (novelty checker,         OR BGE-M3 (self-hosted)  Free
    │    semantic search)
    │
    └─ Plagiarism ────────► Copyleaks API                  $0.02–0.05/check
```

**Estimated blended cost at 500 users: ~$250–350/month**

---

## 8. Production Challenges for Market Commercialisation

### 8.1 Technical Challenges

#### 8.1.1 LLM Reliability & Hallucination
- **Challenge:** LLMs generate confident but wrong citations. In an academic tool, this is catastrophic.
- **Solution:** 
  - Always ground generation in retrieved papers (RAG-only citation mode)
  - Citation verification layer: check every `[n]` reference against actual paper database before rendering
  - Confidence scoring per claim; flag unsupported statements

#### 8.1.2 Context Length vs. Cost Trade-off
- **Challenge:** Full professor corpus or multi-perspective STORM sessions can exceed 100k tokens, making API calls expensive.
- **Solution:**
  - Chunked processing with sliding window + summary compression
  - Two-phase approach: extract key sentences first (cheap), then synthesise (expensive only on key content)

#### 8.1.3 API Rate Limiting & Dependency Risk
- **Challenge:** Elicit, Consensus, and even OpenAI impose rate limits. If one API is down, the whole pipeline breaks.
- **Solution:**
  - Circuit breaker pattern: automatic fallback routing (e.g. Elicit → Semantic Scholar)
  - Request queuing with Celery + Redis
  - Graceful degradation: show partial results rather than error page

#### 8.1.4 Latency for Real-Time UX
- **Challenge:** STORM pipeline (6 phases + 7+ LLM calls) can take 3–8 minutes.
- **Solution:**
  - Progressive streaming (SSE as currently implemented) — already solved in Phase 4
  - Background async processing with job polling
  - Parallelize independent phases (perspectives can be run concurrently)

#### 8.1.5 Fine-Tuning Infrastructure
- **Challenge:** Mimetic writing requires per-professor fine-tuned models. Managing dozens of LoRA adapters is complex.
- **Solution:**
  - LoRA adapter hot-swapping with VLLM or Ollama
  - Adapter catalogue: each professor gets a UUID-tagged adapter file
  - Fall back to few-shot prompting when fine-tune data < 20 papers

#### 8.1.6 Semantic Search Quality for Persian/Multilingual Content
- **Challenge:** Most embedding models are English-dominant. Persian academic content is underrepresented.
- **Solution:**
  - Use multilingual models: `multilingual-e5-large`, `BGE-M3`, or `intfloat/multilingual-e5`
  - Hybrid search: keyword (BM25) + semantic (vector) combined with RRF re-ranking
  - Custom fine-tuning of embedding model on Persian academic abstracts (long-term)

---

### 8.2 Legal & Compliance Challenges

#### 8.2.1 Copyright and Data Scraping
- **Challenge:** Fetching full-text papers from publishers (Elsevier, Springer, etc.) without a licence is illegal.
- **Solution:**
  - Work only with open-access sources: arXiv, PubMed Central, DOAJ, OpenAlex
  - For paywalled content: use abstracts only (legally safe)
  - Partner with institutional libraries for licensed access

#### 8.2.2 Academic Integrity / Ghost-Writing Risk
- **Challenge:** The mimetic writing agent could be used for academic fraud.
- **Solution:**
  - Terms of Service explicitly prohibiting submission of AI-generated content as original work
  - Watermark metadata embedded in documents (invisible steganographic signature)
  - "Assisted draft" mode vs. "final submission" mode with different UX affordances
  - AI disclosure statement auto-generated with every export

#### 8.2.3 Data Residency & Privacy (GDPR, Iran regulations)
- **Challenge:** User-uploaded papers and professor corpora are sensitive intellectual property.
- **Solution:**
  - Self-hosted deployment option for universities (on-premise)
  - Encryption at rest (AES-256) and in transit (TLS 1.3)
  - Data processing agreements (DPA) with all third-party API providers
  - Zero-retention mode: process user data in memory only, never persist

#### 8.2.4 Access to Western APIs from Iran
- **Challenge:** OpenAI, Anthropic, Google are geoblocked or legally restricted in Iran.
- **Solution:**
  - Route API calls through EU/UAE relay servers
  - Use EU-based alternatives: Mistral AI (French), Cohere (Canadian) — better legal standing
  - Self-hosted open models as primary with cloud API as optional fallback
  - VPN/proxy infrastructure for API egress (legal grey area — consult counsel)

---

### 8.3 Business & Market Challenges

#### 8.3.1 Monetisation Model
| Tier | Target | Price/month | Features |
|------|--------|-------------|---------|
| **Free** | Students | $0 | 10 searches/month, basic STORM |
| **Pro** | Graduate researchers | $9–15 | Unlimited search, style blueprint, full STORM |
| **Institutional** | Universities | $500–2,000 | Multi-user, on-premise option, fine-tuning |
| **Enterprise** | Research labs | Custom | White-label, custom models, SLA |

**Break-even analysis:**
- Cloud API costs: ~$0.60/user/month (conservative)
- At $9/month Pro plan: **93% gross margin** (before salaries, infra, marketing)
- Need ~500 paying users to cover $4,500/month operational costs

#### 8.3.2 Competition
| Competitor | Strengths | Weaknesses vs. ResearchPilot |
|-----------|-----------|------------------------------|
| Elicit | Well-funded, trusted by researchers | No writing agent, no STORM, no Persian |
| Consensus | Strong evidence-weighting | Read-only, no generation features |
| Semantic Scholar | Best graph data | Not an assistant, no UI for writing |
| Perplexity (Academic) | General purpose, fast | No deep academic workflow, no fine-tuning |
| ResearchRabbit | Citation graph, free | No LLM generation |
| **ResearchPilot** | End-to-end pipeline, Persian support, mimetic writing, STORM | Needs brand trust, academic validation |

**Differentiators to emphasise in marketing:**
1. Only platform with professor-style mimetic writing
2. Full research-to-draft pipeline in one tool
3. Persian/multilingual support
4. STORM methodology integration
5. On-premise deployment for institutional clients

#### 8.3.3 User Trust & Adoption
- **Challenge:** Academics are skeptical of AI tools and fear loss of academic integrity.
- **Solution:**
  - Publish a transparency report on model behaviour and hallucination rates
  - Partner with 2–3 Iranian universities for pilot programs
  - Offer citation audit trail: every generated claim linked to source paper
  - Build in a "human review required" mode for final submissions

#### 8.3.4 Scaling Infrastructure
- **Challenge:** User growth is unpredictable; STORM sessions are CPU/GPU intensive.
- **Solution:**
  - Kubernetes auto-scaling for API backend
  - Separate queue workers for LLM-heavy jobs vs. fast API responses
  - Multi-region deployment (UAE + EU) for latency and resilience
  - Cost cap per user/session to prevent runaway API bills

---

### 8.4 Operational Challenges

#### 8.4.1 Model Versioning & Prompt Drift
- **Challenge:** When OpenAI/Anthropic updates a model, prompts that worked before may break.
- **Solution:**
  - Pin model versions in production (e.g. `gpt-4.1-2025-04-14`)
  - Automated regression tests for all agent outputs (golden set evaluation)
  - Canary deployments: test new model versions with 5% traffic before full rollout

#### 8.4.2 Cost Monitoring & Budget Alerts
- **Solution:**
  - Per-user token tracking in database
  - Hard budget caps per user tier (enforce in middleware)
  - Real-time cost dashboard (LangSmith / Helicone / custom)
  - Alerts when cost/user exceeds threshold

#### 8.4.3 Support & Content Moderation
- **Challenge:** Users will generate content in sensitive areas; platform can be misused.
- **Solution:**
  - Content moderation layer (OpenAI Moderation API or self-hosted classifier)
  - Rate limiting per IP + user account
  - Abuse detection: flag accounts generating suspiciously similar papers

---

## 9. Recommended Technology Stack for Production

| Layer | Technology | Reason |
|-------|-----------|--------|
| **Backend** | FastAPI (Python) | Already implemented, async, fast |
| **LLM orchestration** | LangChain + CrewAI | Already implemented |
| **LLM inference (cloud)** | OpenAI API + Anthropic + Together.ai | Tiered quality/cost |
| **LLM inference (self-hosted)** | vLLM on RunPod/own GPU | High-throughput batching |
| **Embedding store** | Qdrant (self-hosted) or Pinecone | Fast ANN search |
| **Job queue** | Celery + Redis | Async STORM pipeline |
| **Database** | PostgreSQL + pgvector | User data + vector similarity |
| **Frontend** | Current HTML/JS + React (phase 7) | Migrate for componentisation |
| **Monitoring** | Langfuse / Helicone | LLM observability, cost tracking |
| **Deployment** | Docker + Kubernetes on Hetzner/Contabo | Cost-effective EU infra |
| **CDN** | Cloudflare | Edge caching, DDoS protection |

---

## 10. 12-Month Cost Roadmap

| Phase | Timeframe | Users | Infra Strategy | Est. Monthly Cost |
|-------|-----------|-------|---------------|-----------------|
| MVP | Month 1–2 | 0–50 | Together.ai + Free tiers | **$20–50** |
| Beta | Month 3–4 | 50–200 | OpenAI mini + Claude Haiku | **$80–150** |
| Launch | Month 5–6 | 200–500 | Hybrid API + 1× A100 RunPod | **$400–700** |
| Growth | Month 7–9 | 500–2,000 | Own 2× A100 + API fallback | **$800–1,200** |
| Scale | Month 10–12 | 2,000–10,000 | Multi-GPU cluster + CDN | **$2,000–5,000** |

---

## 11. Summary Recommendations

### Use Cloud API when:
- You have < 1,000 users
- You need the absolute best model quality (GPT-4.1, Claude Sonnet 4)
- You cannot afford upfront GPU investment
- **Best combination: GPT-4.1 mini + Claude Haiku 3.5 for 80% of tasks, GPT-4.1 / Sonnet 4 for premium drafting**

### Use Self-Hosted when:
- You have > 2,000 active users (GPU pays for itself)
- You need professor fine-tuning (mimetic writing)
- You are selling to institutions that require data privacy
- **Best combination: Llama 3.3 70B on 2× A100 via vLLM + BGE-M3 embeddings**

### Immediate next steps:
1. Add per-user token tracking to database → understand real usage patterns
2. Set up Langfuse for LLM observability → identify expensive prompts
3. Pilot with 3 Iranian universities → validate product-market fit
4. Apply for Together.ai / Mistral startup credits ($25k–$250k available)

---

*Document prepared for ResearchPilot Phase 6 | August 2026*  
*Based on project proposal: طراحی و پیاده‌سازی زیرساخت پلتفرم دستیار هوشمند پژوهش مبتنی بر معماری عامل‌های خودمختار*
