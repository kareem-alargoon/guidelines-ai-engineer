# إحنا فين دلوقتي؟ (Progress)

> بيتحدّث بعد كل خطوة وبعد كل review.

## الحالة الحالية
- **الخطوة الحالية:** 05 — Prompt Engineering + الأمان والـ Guardrails 🟡. مواد الخطوة جاهزة (README، و 3 شروح، و `TASKS.md` فيه Task 0–5 + Bonus). المتعلّم يعمل merge للمواد، وبعدين يبدأ `work/05-prompting-and-guardrails`.
- **المشروع اللي بيكبر (اتقرر 2026-12-19):** **مساعد المصاريف**. الموظف بيرفع إيصال، والمساعد بيطلّع الـ vendor والتاريخ والـ total والـ currency، ويجاوب على أسئلة عن المصاريف. اتختار من 3 أفكار (التانيين: مساعد سياسات HR، ومساعد لمشروع Laravel) لأنه بيكمّل على `use_case.md` (Step 01) والـ eval (Step 03) والـ providers (Step 04)، وفيه دور حقيقي لكل خطوة جاية، خصوصاً الـ eval والـ fine-tune.
- **مصادر Step 05:** اترفعت يوم 2026-12-19 (`resources/articles/05-*.pdf`، 8 ملفات). و OWASP بقت نسخة **2026** بدل 2025.
- **آخر حاجة خلصت:** **Step 04 ✅** (2026-12-19). مواد الخطوة (PR #10) وكود Tasks 0–8 (PR #11، `work/04-llm-apis`) اتعملهم merge على `main` (`090785b`). والـ Bonus (B1–B3) اتساب.
- **🔄 الـ ROADMAP اتغيّر (2026-12-19):** أول 4 خطوات أخدوا ~12 أسبوع، وبنفس السرعة الباقي كان هياخد ~9 شهور. فاتقرر 4 حاجات:
  - **9 خطوات بدل 12:** Prompting + Guardrails، و Embeddings + Vector DBs، و Tools + Agents اتدمجوا، و Multimodal اتوزّعت، واتضافت **Step 11: Fine-tuning عملي** (بعد الـ Evals، و LoRA بأداة جاهزة على Colab).
  - **كل خطوة:** 2–3 مصادر ⭐ ليها شرح، و 4–5 تاسكات، وهدف أسبوع لأسبوع ونص.
  - **مشروع واحد بيكبر** من Step 05 لحد الـ Capstone.
  - **أسلوب شرح جديد:** المتعلّم قال إن الشرح كان "كلام مرصوص". القواعد الجديدة في `CLAUDE.md` (قسم "✍️ أسلوب الشرح").

### أهم اللي طلع من Step 04
التفاصيل كاملة في `steps/04-llm-apis/work/observations.md`. وده المختصر:
- **الـ SDK الرسمي بتاع Anthropic بيشتغل على Ollama** (`/v1/messages`، و `api_key="ollama"`)، فنفس الكود بيشتغل local أو على Claude بتغيير الـ env بس (`get_provider()` فيه 3 providers).
- **Streaming:** الـ TTFT بيقل جداً، والوقت الكلي تقريباً زي ما هو. و Ctrl+C في نص الرد بيحفظ الجزء ومعاه علامة `[stopped by the user]`.
- **Structured outputs على Ollama 0.32.6:** `output_config` بيتجاهل من غير error (0% JSON صحيح). والحل: الـ schema في الـ prompt، أو `format` الـ native.
- **Retries في طبقة واحدة بس** (الـ SDK عنده retries أصلاً)، والـ stream مايتعادش في النص.
- **Async على الـ CPU مابيسرّعش لوحده:** Ollama بيخدم request واحد في المرة إلا لو `OLLAMA_NUM_PARALLEL` اتغيّر.
- **التكلفة:** `cost.py` بقى بشكل Anthropic (input و cache read و cache write منفصلين). و Ollama بيعمل caching للـ prefix لوحده. والـ system prompt بتاع الإيصالات (180 token) أقل من حد الـ caching بتاع Haiku 5.5 (512)، والتكلفة الشهرية سنتات في كل الحالات، فالـ caching مايستاهلش على الحجم ده.

## سجل الخطوات
| الخطوة | المواد (notes + tasks) | شغلك (PR) | ملاحظات |
|---|:---:|:---:|---|
| 01 — مقدمة | ✅ المصادر التلاتة اتشرحوا | ✅ اتعمله merge | خلصت ✅ |
| 02 — الـ LLMs من منظور المستخدم | ✅ المصادر الأربعة اتشرحوا + التاسكات | ✅ اتعمله merge (`5bfdb1a`) | خلصت ✅ (Tasks 0–7 + Bonus) |
| 03 — الموديلات والـ Providers | ✅ المصادر الخمسة اتشرحوا + التاسكات | ✅ اتعمله merge (`09c886e`، PR #9) | خلصت ✅ (Tasks 0–7، والـ Bonus اتساب) |
| 04 — التعامل مع LLM APIs من Python | ✅ المصادر السبعة اتشرحوا + التاسكات (PR #10) | ✅ اتعمله merge (`090785b`، PR #11) | خلصت ✅ (Tasks 0–8، والـ Bonus اتساب) |
| 05 — Prompting + Guardrails | 🟡 المصادر التلاتة اتشرحوا + التاسكات (Task 0–5) | ⬜ | أول خطوة بالإيقاع الجديد والمشروع اللي بيكبر (مساعد المصاريف) |

## البيئة
- الأجهزة: الـ **desktop الشخصي** (i5-14600K، و 32 GB DDR5، ومن غير GPU منفصل، شوف `steps/03-models-and-providers/work/hardware.md`)، ولاب الشركة (من 2026-11-09). الاتنين Windows 11 + PyCharm.
- Python: 3.13. ومن Step 04 بـ **uv**: `pyproject.toml` و `uv.lock` في `steps/NN-name/work/`، والـ `.venv` مش على الـ git، والتشغيل بـ `uv run python ...`.
- Ollama: **0.34.4** على الـ desktop، و **0.32.6** على لاب الشركة، والموديل `qwen2.5:3b` (3.1B، و `Q4_K_M`، و 1.9GB، والـ license `qwen-research` يعني non-commercial).
- الـ GPU: مفيش، فـ Step 11 (Fine-tuning) هتبقى على **Google Colab** المجاني.
