# 🗺️ AI Engineer Roadmap

> **النطاق:** AI Engineer مش ML Engineer. بنبني تطبيقات ومنتجات فوق موديلات جاهزة (cloud أو local)، ومش بنذاكر رياضيات الـ ML. الاستثناء الوحيد: **Step 11 (Fine-tuning عملي)**، وفيها بنعمل fine-tune لموديل جاهز بأداة جاهزة، من غير رياضيات.
>
> **الطريقة:** كل خطوة ليها **مصادر حقيقية** بتتقري بالترتيب ← شرح للمصادر الأساسية في `notes/` ← تاسكات بتكتبها بإيدك في `work/` ← review على الـ PR. التفاصيل في [`CLAUDE.md`](CLAUDE.md)، وفهرس المصادر في [`resources/README.md`](resources/README.md).
>
> **الكتاب الأساسي (العمود الفقري):** 📘 *AI Engineering* — Chip Huyen (O'Reilly, 2025)
> **كتاب مساعد:** 📗 *Hands-On Large Language Models* — Jay Alammar & Maarten Grootendorst (O'Reilly, 2024)

## ⏱️ الإيقاع (من Step 05، اتغيّر في 2026-12-19)
أول 4 خطوات أخدوا ~12 أسبوع (~3 أسابيع للخطوة)، وبنفس السرعة الباقي كان هياخد ~9 شهور. فاتغيّر 4 حاجات:
- **الخطوات بقت 9 بدل 12:** خطوات صغيرة اتدمجت مع بعض، و Multimodal اتوزّعت على RAG و Capstone، واتضافت خطوة **Fine-tuning عملي**.
- **كل خطوة:** 2–3 مصادر ⭐ بس، ودول اللي ليهم شرح في `notes/`. والمصادر 📎 اختيارية: سطر واحد بيقول تفيد في إيه، ومن غير شرح.
- **4–5 تاسكات للخطوة** بدل 9، والـ experiments بس لما السؤال محتاج أرقام.
- **مشروع واحد بيكبر** (تحت): كل خطوة بتضيف له feature، وفي الآخر يبقى عندك portfolio.
- **الهدف:** أسبوع لأسبوع ونص للخطوة، يعني ~3–4 شهور للباقي.

## 🧱 المشروع اللي بيكبر
من Step 05 التاسكات بتتبني على **مشروع واحد**: **مساعد المصاريف** (اتقرر 2026-12-19). الموظف بيرفع إيصال، والمساعد بيطلّع منه المورّد والتاريخ والإجمالي والعملة، ويجاوب على أسئلة زي "صرفت كام على التاكسي الشهر ده؟". والفكرة جاية من `steps/01-introduction/work/use_case.md`، والاستخراج اتقاس في Step 03 و 04. وكل خطوة بتضيف له حتة:
- **05:** الـ prompts والحماية من الـ prompt injection.
- **06:** الـ embeddings والتخزين.
- **07:** البحث والإجابة من الـ documents (RAG).
- **08:** الـ tools والـ agent.
- **09:** MCP server.
- **10:** eval يقيس جودته.
- **11:** fine-tune لجزء منه، والـ eval بيقول استاهل ولا لأ.
- **12:** API و Docker و deployment.
- **13:** النسخة الكاملة.

ويفضل شغّال **local (Ollama) أو cloud (Claude) من الـ config**، زي ما اتعمل في Step 04.

## الملخص

| الحالة | # | Branch | الموضوع | المصدر الأساسي |
|:---:|:---:|---|---|---|
| ✅ | 01 | `step/01-introduction` | مقدمة: يعني إيه AI Engineering | 📘 Ch.1 + Karpathy |
| ✅ | 02 | `step/02-llm-fundamentals` | الـ LLMs من منظور المستخدم | 📘 Ch.2 + Karpathy Deep Dive |
| ✅ | 03 | `step/03-models-and-providers` | الموديلات والـ Providers (Cloud vs Local) | 📘 Ch.4 (Model Selection) + Ollama docs |
| ✅ | 04 | `step/04-llm-apis` | التعامل مع LLM APIs من Python | Anthropic Course + docs |
| 🟡 | 05 | `step/05-prompting-and-guardrails` | Prompt Engineering + الأمان والـ Guardrails | 📘 Ch.5 + Anthropic docs + OWASP |
| ⬜ | 06 | `step/06-embeddings-and-vector-dbs` | Embeddings + Vector Databases | Simon Willison + pgvector |
| ⬜ | 07 | `step/07-rag` | RAG (ومعاه الـ PDFs والصور) | 📘 Ch.6 + Contextual Retrieval |
| ⬜ | 08 | `step/08-tools-and-agents` | Tool Use + AI Agents | Anthropic docs + Building Effective Agents + 📘 Ch.6 |
| ⬜ | 09 | `step/09-mcp` | Model Context Protocol | MCP docs + Python SDK |
| ⬜ | 10 | `step/10-evaluation` | Evaluation و Testing | 📘 Ch.3–4 + Hamel Husain |
| ⬜ | 11 | `step/11-fine-tuning` | Fine-tuning عملي (LoRA بأداة جاهزة) | 📘 Ch.7 + Unsloth + Ollama import |
| ⬜ | 12 | `step/12-llmops-deployment` | LLMOps و Deployment | 📘 Ch.10 + Applied LLMs + FastAPI/Docker |
| ⬜ | 13 | `step/13-capstone` | Capstone: المشروع كامل | كل اللي فات |

**الحالات:** ⬜ لسه · 🟡 شغّالين عليه · ✅ خلص (المواد + PR الكود بتاعك اتعملهم merge)

**رموز المصادر:** 📘 الكتاب الأساسي · 📗 الكتاب المساعد · 📰 مقال · 🎥 فيديو · 📚 docs رسمية · 🎓 كورس مجاني
**⭐ أساسي** (ليه شرح في `notes/`) · **📎 اختياري** (من غير شرح)

---

## تفاصيل كل خطوة ومصادرها

### ✅ 01 — مقدمة: يعني إيه AI Engineering
- ⭐ 📘 **Ch.1** — *Introduction to Building AI Applications with Foundation Models*
- ⭐ 🎥 **Andrej Karpathy — [Intro to Large Language Models](https://www.youtube.com/watch?v=zjkBMFhNj_g)** (ساعة)
- 📰 **swyx — [The Rise of the AI Engineer](https://www.latent.space/p/ai-engineer)**: المقال اللي سمّى الوظيفة

### ✅ 02 — الـ LLMs من منظور المستخدم
- ⭐ 📘 **Ch.2** — *Understanding Foundation Models* (training data، الـ sampling، الـ temperature، الـ hallucination)
- ⭐ 🎥 **Karpathy — [Deep Dive into LLMs like ChatGPT](https://www.youtube.com/watch?v=7xTGNNLPyMI)**
- 🎥 **3Blue1Brown — [Large Language Models explained briefly](https://www.youtube.com/watch?v=LPZh9BOjkQs)**
- 📚 **Anthropic docs — [Context windows](https://docs.claude.com/en/docs/build-with-claude/context-windows)**

### ✅ 03 — الموديلات والـ Providers (Cloud vs Local)
- ⭐ 📘 **Ch.4** — *Model Selection* + *Cost and Latency*، ومعاه من **Ch.3**: *Comparative Evaluation*
- ⭐ 📚 **[Ollama docs](https://docs.ollama.com/)**
- 📚 **[Anthropic — Models overview](https://platform.claude.com/docs/en/about-claude/models/overview)** + Choosing a model + Pricing + Model deprecations
- 📰 **[Artificial Analysis](https://artificialanalysis.ai/)** و **[LMArena](https://arena.ai/)**

### ✅ 04 — التعامل مع LLM APIs من Python
- ⭐ 🎓 **[Anthropic Courses](https://github.com/anthropics/courses)** — *Anthropic API Fundamentals*
- ⭐ 📚 **Anthropic docs**: Messages API، Streaming، Structured outputs، Prompt caching (+ Token counting، و Errors، و Rate limits، و README الـ Python SDK)
- 📚 **Ollama API** + **[Anthropic compatibility](https://docs.ollama.com/api/anthropic-compatibility)**
- 📚 **[httpx](https://www.python-httpx.org/)**، **[pydantic](https://docs.pydantic.dev/latest/)**، **[uv](https://docs.astral.sh/uv/)**، و 📰 **Real Python — [Async IO in Python](https://realpython.com/async-io-python/)**

### 🟡 05 — Prompt Engineering + الأمان والـ Guardrails
- ⭐ 📘 **Ch.5** — *Prompt Engineering*، كله ومعاه *Defensive Prompt Engineering*
- ⭐ 📚 **Anthropic — [Prompt engineering overview](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/overview)** + [Prompting best practices](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices) + [Mitigate jailbreaks and prompt injections](https://platform.claude.com/docs/en/test-and-evaluate/strengthen-guardrails/mitigate-jailbreaks)
- ⭐ 📰 **[OWASP Top 10 for LLM Applications 2026](https://genai.owasp.org/top-10-for-llm-applications-2026/)**: LLM01، و LLM02، و LLM08، و LLM10
- 📎 🎓 **Anthropic — *Prompt Engineering Interactive Tutorial***: تمرين لو عايز تتدرّب أكتر
- 📎 📰 **Simon Willison — [Prompt injection series](https://simonwillison.net/series/prompt-injection/)**: أمثلة حقيقية لهجمات

### 06 — Embeddings + Vector Databases
- ⭐ 📰 **Simon Willison — [Embeddings: What they are and why they matter](https://simonwillison.net/2023/Oct/23/embeddings/)**
- ⭐ 📚 **Ollama — Embeddings** (embeddings local من غير key)
- ⭐ 📚 **[pgvector](https://github.com/pgvector/pgvector)**: vectors جوه PostgreSQL اللي إنت عارفه
- 📎 📗 **Ch.2** — *Tokens and Embeddings*: لو عايز الفكرة بالرسم
- 📎 📚 **[Chroma docs](https://docs.trychroma.com/)**: بديل أسهل من غير Postgres

### 07 — RAG (ومعاه الـ PDFs والصور)
- ⭐ 📘 **Ch.6** — الجزء الأول: *RAG*
- ⭐ 📰 **Anthropic — [Introducing Contextual Retrieval](https://www.anthropic.com/news/contextual-retrieval)**
- ⭐ 📚 **Anthropic docs — PDF support + Vision**: عشان الـ documents مش دايماً نص
- 📎 📗 **Ch.8** — *Semantic Search and RAG*
- 📎 📰 **Jason Liu — [Systematically Improving Your RAG](https://jxnl.co/writing/2024/05/22/systematically-improving-your-rag/)**

### 08 — Tool Use + AI Agents
- ⭐ 📚 **Anthropic docs — Tool use** (ومعاه **Ollama — Tool calling** عشان الـ local)
- ⭐ 📰 **Anthropic — [Building Effective Agents](https://www.anthropic.com/engineering/building-effective-agents)**
- ⭐ 📘 **Ch.6** — الجزء التاني: *Agents*
- 📎 📰 **Anthropic — [Writing effective tools for agents](https://www.anthropic.com/engineering/writing-tools-for-agents)**
- 📎 📰 **Anthropic — [Effective context engineering for AI agents](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)**

### 09 — Model Context Protocol (MCP)
- ⭐ 📚 **[MCP docs](https://modelcontextprotocol.io/)**: Introduction ← Architecture ← Build a server ← Build a client
- ⭐ 📚 **[MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)**
- 📎 🎓 **DeepLearning.AI — [MCP: Build Rich-Context AI Apps with Anthropic](https://www.deeplearning.ai/short-courses/mcp-build-rich-context-ai-apps-with-anthropic/)**

### 10 — Evaluation و Testing
- ⭐ 📘 **Ch.3** — *Evaluation Methodology* و **Ch.4** — *Evaluate AI Systems* (الأجزاء اللي ماخدنهاش في Step 03)
- ⭐ 📰 **Hamel Husain — [Your AI Product Needs Evals](https://hamel.dev/blog/posts/evals/)**
- 📎 📰 **Hamel Husain & Shreya Shankar — [LLM Evals FAQ](https://hamel.dev/blog/posts/evals-faq/)**
- 📎 📰 **Eugene Yan — [Evaluating LLM-Evaluators (LLM-as-Judge)](https://eugeneyan.com/writing/llm-evaluators/)**

### 11 — Fine-tuning عملي
> بعد الـ Evals عشان من غير eval مش هتعرف الـ fine-tune حسّن ولا لأ. ومن غير رياضيات: إمتى تعمله، وتجهيز الداتا، و LoRA بأداة جاهزة، وتشغيل النتيجة local. الجهاز من غير GPU، فالـ training على **Google Colab** المجاني.
- ⭐ 📘 **Ch.7** — *Finetuning*: إمتى (مقابل الـ prompting والـ RAG)، و LoRA/QLoRA كفكرة، والأجزاء الرياضية بنعدّي عليها
- ⭐ 📚 **[Unsloth docs](https://docs.unsloth.ai/)** — Fine-tuning guide: LoRA على موديل صغير في Colab
- ⭐ 📚 **Ollama — Importing a model** (GGUF و `ADAPTER` في الـ Modelfile): الموديل اللي دربته يشتغل عندك local
- 📎 📘 **Ch.8** — *Dataset Engineering*: جودة الداتا وشكلها بس

### 12 — LLMOps و Deployment
- ⭐ 📘 **Ch.10** — *AI Engineering Architecture and User Feedback*
- ⭐ 📰 **[What We've Learned From A Year of Building with LLMs](https://applied-llms.org/)** (Applied LLMs)
- ⭐ 📚 **[FastAPI tutorial](https://fastapi.tiangolo.com/tutorial/)** (الأجزاء الأساسية) + **Docker — Get started**
- 📎 📘 **Ch.9** — *Inference Optimization*: من منظور الـ latency والتكلفة
- 📎 📚 **[vLLM](https://docs.vllm.ai/)**: self-hosting في الـ production

### 13 — Capstone
المشروع اللي بيكبر من Step 05 **يتقفل كمنتج**: RAG + Tools/Agent + Evals + (Fine-tune لو استاهل) + Deployment، على داتا حقيقية، ويشتغل local أو cloud من الـ config. ولو حابب: صوت بـ **[Whisper](https://github.com/openai/whisper)** local. أنا بس بعمل review.

---

> **ليه مش بنقرا الكتاب كله؟** الفصل 8 (*Dataset Engineering*) أقرب لشغل الـ ML Engineer، فبناخد منه اللي يخدم الـ fine-tuning بس. والفصل 9 اختياري. لو حبيت تقراهم كاملين كتعميق، ممتاز.
