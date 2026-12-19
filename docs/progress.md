# إحنا فين دلوقتي؟ (Progress)

> بيتحدّث بعد كل خطوة وبعد كل review.

## الحالة الحالية
- **الخطوة الحالية:** 04 — التعامل مع LLM APIs من Python 🟡
- **آخر حاجة خلصت:** **Step 03 ✅**: PR الكود (#9، `work/03-models-and-providers`، Tasks 0–7) اتراجع واتعمله merge على `main` (`09c886e`). أهم النتايج: `qwen2.5:3b` عدّى أرقام الـ eval (total و date 100%، و 2.85 ث للإيصال) بس الـ license `qwen-research` (non-commercial)، والقرار المبدئي **local بشرط موديل Apache 2.0** (`model_decision.md`)، والتكلفة على Claude سنتات في الشهر فمش هي اللي بتحسم. التفاصيل الكاملة في `steps/03-models-and-providers/work/observations.md`.
- **مواد Step 04 اتجهزت كلها (2026-11-28):** شرح **7 ملفات** من **23 مصدر** في `resources/articles/04-*`:
  1. الكورس *API Fundamentals* (6 notebooks)، مع تنبيه ⏳ على كل حاجة قديمة (الريبو archived، وموديلات Claude 3 اتشالت، و `temperature` والـ prefill اتمنعوا على الموديلات الجديدة).
  2. Messages API، و Streaming، و Structured outputs.
  3. Prompt caching، و Token counting.
  4. Errors، و Rate limits، و README الـ SDK.
  5. Ollama: API، و `/api/chat`، و Streaming، و Structured outputs، و **Anthropic compatibility**.
  6. uv، و Pydantic، و HTTPX Async.
  7. Real Python: asyncio.

  و `TASKS.md` فيه **9 تاسكات (0–8) + 3 Bonus**، مبنية على كود Step 03 (`llm_client.py`، و `providers.py`، و `cost.py`، و `model_eval.py`).
- **ملاحظات من تحضير Step 04:**
  - **Ollama 0.34.4 عندك بيدعم `/v1/messages` (Anthropic-compatible)**: اتجرّب بـ request عادي وبـ streaming على `qwen2.5:3b`. يعني الـ SDK الرسمي بتاع `anthropic` بيشتغل local من غير key، وده اللي التاسكات الأساسية مبنية عليه. و `/v1/messages/count_tokens` مش موجود (404)، زي ما الـ docs بتقول.
  - **`/api/chat` بيرجّع `prompt_eval_cached_count`** على 0.34.4 (اتأكدت)، و `llm_client.py` لسه مش بيقراه (Task 8).
  - **uv مش متسطّب** على الجهاز اللي اتحضّرت منه المواد. Task 0 فيها التسطيب.
  - **السؤالين اللي اتأجلوا من Step 03:**
    - **الحد الأدنى للـ caching:** 512 token لـ Haiku/Sonnet/Opus 5.5 و Fable (وأكتر للأقدم)، والأقصر مش بيتعمله cache **ومن غير error**. فالـ system prompt بتاع الإيصالات (~172 token) **مش هيتعمله cache**، وعمود الـ cache في `cost.py` مش واقعي.
    - **الفرق بين tokenizer الـ Qwen و Claude:** الـ docs مفيهاش إجابة. الـ "+30%" (اللي اتذكرت في Step 03) هي **Claude الجديد مقابل Claude القديم**، مش مقابل Qwen. والقياس الحقيقي بـ `count_tokens` (ببلاش بس محتاج key) في **Bonus B1**.
  - **`cost.py` بيفترض شكل OpenAI للـ usage** (الـ cached جزء من الـ input)، و Anthropic الـ 3 أرقام منفصلين، ومفيش حساب للـ cache writes. اتصلّح في Task 8.
- **مواد Step 04 اتعملها merge** (PR #10). والشغل على `work/04-llm-apis`، تاسك في كل session، وبالترتيب:
  - ✅ **Task 0** uv project بكود Step 03، و **Task 1** `messages_raw.py`، و **Task 2** `AnthropicProvider` بالـ SDK، و **Task 3** `streaming.py` (3 طرق + TTFT)، و **Task 4** `chat_cli.py` بالـ streaming على أي provider. التفاصيل في `steps/04-llm-apis/work/observations.md`.
  - ✅ **Task 5 (2026-12-13، لاب الشركة، Ollama 0.32.6):** `experiments/structured_three_ways.py`، والـ 15 إيصال × 3 طرق. **A** (native `format`) الشكل 100% بس التاريخ 6.7% لأن القواعد اتنقلت من الـ prompt للـ `description` والموديل مابيشوفهاش. **B** (`/v1/messages` بـ `output_config`) **0% JSON صحيح**: Ollama 0.32.6 تجاهل `output_config` من غير error. **C** (B + الـ schema في الـ prompt) 100% JSON و 66.7% كل الحقول، بـ +250 input token. و `ge=0` بيتطبّق في Pydantic مش في الـ grammar.
  - ⚠️ **اتلاحظ في Task 5:** الـ SDK `anthropic` 2.20.0 مافيهوش `temperature` في `messages.create`، فـ `AnthropicProvider.chat()` بـ `allow_sampling_params=True` بيرمي `TypeError` خام مش `LLMError` (اتأكد بتجربة على Ollama، والحل `extra_body`). ✅ اتصلّح في Task 6.
  - ✅ **Task 6 (2026-12-15، لاب الشركة، Ollama 0.32.6): Errors و retries.**
    - **الملفات الجديدة:** `retry.py` (`classify_response` بقواعد الـ docs، و `backoff_delay` 0.5 ← 8، و `with_retries` بـ `sleep` متبعت كـ parameter)، و `errors.py` (`LLMError` اتنقلت هنا عشان الـ circular import)، و `test_retry.py` (11 test، من غير network ومن غير انتظار).
    - **الـ wiring:** `llm_client.chat` و `messages_create_raw` بقوا بيعيدوا الـ connection errors والـ timeouts والـ 429/5xx. والـ 404 بيطلع على طول (0.15 ث).
    - **التمن:** مفيش server بقى ~7.9 ث بدل ~2.1 ث (الـ connection refused على Windows بياخد ~2.1 ث للمحاولة).
    - **الـ SDK:** `AnthropicProvider(max_retries=...)`: على port 1، `2` ← 7.4 ث و `0` ← 2.0 ث (run المساعد). والـ `temperature` بقى في `extra_body`.
    - **إجابات الـ PR:** retries فوق retries الـ SDK = 9 requests لكل نداء و retry storm وقت الـ outage، فالـ retries في طبقة واحدة بس. والـ stream مايتعادش في النص، لأن الجزء اللي اتبعت للمستخدم مايترجعش، والـ generator أصلاً بيرجع قبل أي error.
    - التفاصيل في `observations.md`.
  - ✅ **Task 7 (2026-12-17، لاب الشركة، Ollama 0.32.6): Async بالتوازي.**
    - **الكود:** `experiments/async_eval.py`: `httpx.AsyncClient` واحد على `/api/chat`، و `run_with_queue` (producer + N consumers + `None` sentinel لكل worker، والنتايج في `results[index]`)، وإيصال فاشل بيتسجّل فشل ومايوقفش الباقي. و `test_async_eval.py` (6 tests بـ `httpx.MockTransport`، من غير Ollama).
    - **بالـ default (`OLLAMA_NUM_PARALLEL=1`):** 1 و 2 و 4 و 8 workers كلهم **~50 ث**، والـ tok/s للـ request ثابت ~24، والـ LAT بيتضاعف. يعني Ollama بيخدم واحد في المرة والباقي في الـ queue.
    - **بـ `NUM_PARALLEL=4` (run المساعد، server مؤقت):** 4 workers = **28.7 ث** (−42%، 1.7×)، والـ tok/s للـ request وقع من 24.4 لـ 9.1، والكلي زاد من 15.0 لـ 25.9، والـ memory من 2.2 لـ 2.7 GB. و 8 workers زي 4.
    - **الدقة:** نفس الإجابات بالظبط في كل الـ runs. date و total 100%، و all correct 80% (Step 03: 73.3%، والفرق إيصال 9 اتصلّح بالـ `Literal` بتاع الـ currency).
    - **إجابات الـ PR:** على الـ CPU الشغل CPU-bound، والـ async لوحده مابيسرّعش. ومع Claude (I/O-bound)، الـ ramp limits هي اللي بتحدد عدد الـ workers (أبدأ بـ ~5 وأزوّد)، والـ Batches للـ backlog (−50% ومن غير ramp limits).
    - **اتعلّمنا:** `SetEnvironmentVariable` مابيأثرش على Ollama اللي شغّال؛ لازم restart، والتأكيد من `server.log` (`OLLAMA_NUM_PARALLEL:N`).
    - التفاصيل في `observations.md`.
  - ✅ **Task 8 (2026-12-19، الـ desktop، Ollama 0.34.4): الـ usage والتكلفة الحقيقية.**
    - **`cost.py`:** `Usage` بشكل Anthropic (الـ 3 input أرقام منفصلين، و `total_input_tokens`)، و `usage_cost` (input، و read بسعر الـ hit، و 5m/1h writes، و batch × 0.5)، و `from_ollama` (الـ cached جزء من `prompt_eval`). و `prices.json` اتضاف له سعر الـ 1h write. و `test_cost` 14 test بأرقام الـ docs (100,050، و $0.0005128 لمثال الـ 1h على Haiku).
    - **`ChatResult.cached_input_tokens`:** `input_tokens` = **كل** الـ prompt في كل الـ providers، و `cached_input_tokens` = الجزء المقري من الـ cache. `llm_client.chat` من `prompt_eval_cached_count`، و `AnthropicProvider` و `messages_raw` بيجمعوا input + read + creation.
    - **Ollama بيعمل caching لوحده:** أول إيصال 0 cached، والـ 14 الباقيين **180** = طول الـ system prompt بالظبط، من غير `cache_control`.
    - **Haiku 5.5:** الـ prompt (180، أو 360 لو الضعف) أقل من **512** فعمره ما هيتعمله cache. 3 few-shot = prefix 781. الشهر (1,760 إيصال): $0.102 من غير أمثلة، و $0.208 بالأمثلة، و $0.242 بالـ cache لو منتظمين كل 6 دقايق (كله writes)، و $0.153 لو عشوائيين (56.5% reads). الـ caching بيكسب من 21.7% reads، ويغلب الـ prompt القصير من 88.6% بس. يعني سنتات، ومايستاهلش على الحجم ده.
- **PR الشغل اتفتح** (`work/04-llm-apis` ← `main`، Tasks 0–8)، ومستني الـ review والـ merge. والـ Bonus (B1/B2 محتاجين Claude API key، و B3 لأ) اختياري، في session لوحده.

## سجل الخطوات
| الخطوة | المواد (notes + tasks) | شغلك (PR) | ملاحظات |
|---|:---:|:---:|---|
| 01 — مقدمة | ✅ المصادر التلاتة اتشرحوا | ✅ اتعمله merge | خلصت ✅ |
| 02 — الـ LLMs من منظور المستخدم | ✅ المصادر الأربعة اتشرحوا + التاسكات | ✅ اتعمله merge (`5bfdb1a`) | خلصت ✅ (Tasks 0–7 + Bonus) |
| 03 — الموديلات والـ Providers | ✅ المصادر الخمسة اتشرحوا + التاسكات | ✅ اتعمله merge (`09c886e`، PR #9) | خلصت ✅ (Tasks 0–7، والـ Bonus اتساب) |
| 04 — التعامل مع LLM APIs من Python | ✅ المصادر السبعة اتشرحوا + التاسكات (PR #10) | 🟡 Tasks 0–8 خلصت، والـ PR مفتوح | التاسكات على Ollama (`/api/chat` و `/v1/messages`)، و Claude API في Bonus بس |

## البيئة
- الأجهزة: الـ **desktop الشخصي** (i5-14600K، و 32 GB DDR5، ومن غير GPU منفصل، شوف `steps/03-models-and-providers/work/hardware.md`)، ولاب الشركة (من 2026-11-09). الاتنين Windows 11 + PyCharm.
- Python: 3.13، و venv لكل خطوة في `steps/NN-name/work/.venv` (مش على الـ git). لحد Step 03 بـ `pip install -r requirements.txt`، ومن Step 04 بـ **uv** (`uv sync` من `pyproject.toml` و `uv.lock`).
- Ollama: **0.34.4** على الـ desktop، و **0.32.6** على لاب الشركة (Task 5 اتعمل عليه)، والموديل `qwen2.5:3b` (3.1B، و `Q4_K_M`، و 1.9GB).
