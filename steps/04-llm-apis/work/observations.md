# Step 04 — Observations

> ✍️ **الملف ده كتبه المساعد (Claude)** من الـ output اللي المتعلّم شغّله ولزقه في الشات. الكود والتجارب بتوع المتعلّم.
> **البيئة:** الـ personal desktop (i5-14600K، الموديل شغّال على الـ CPU)، و Ollama 0.34.4، و `qwen2.5:3b`، و httpx 0.29.0، و Python 3.13.0.

---

## Task 1 — Messages API بإيدك (من غير SDK)

### 1. الرد الخام من `/v1/messages` مقارنةً بمثال الـ docs

**الـ request:** `POST http://127.0.0.1:11434/v1/messages` بالـ 3 headers (`x-api-key: ollama`، و `anthropic-version: 2023-06-01`، و `content-type: application/json`)، والـ body فيه `model: qwen2.5:3b`، و `max_tokens: 100`، ورسالة user واحدة `"Hello, how are you?"` من غير system.

**الرد** (النص متقصّر):
```json
{
  "id": "msg_3a9f2884f67b1cfd49008698",
  "type": "message",
  "role": "assistant",
  "model": "qwen2.5:3b",
  "content": [{"type": "text", "text": "Hello! I'm here to assist you. ..."}],
  "stop_reason": "end_turn",
  "usage": {"input_tokens": 1, "cache_read_input_tokens": 34, "output_tokens": 42}
}
```

**المقارنة بمثال الـ docs** (`04-anthropic-messages-api.pdf` ص 2، الشرح 02 جزء 1.1):

| الـ field | مثال الـ docs | رد Ollama |
|---|---|---|
| `id` | `msg_01XFDUDYJgAACzvnptvVoYEL` | ✅ موجود، بنفس البادئة `msg_` (بس Ollama هو اللي بيعمله) |
| `type` | `"message"` | ✅ |
| `role` | `"assistant"` | ✅ |
| `content` | list فيها text block واحد | ✅ نفس الشكل |
| `model` | `"claude-opus-5-5"` | ✅ (`"qwen2.5:3b"`) |
| `stop_reason` | `"end_turn"` | ✅ |
| `stop_sequence` | `null` | ❌ **ناقص** خالص (مش `null`، الـ key نفسه مش موجود) |
| `usage.input_tokens` / `output_tokens` | ✅ | ✅ |
| `usage.cache_read_input_tokens` | مش في المثال | ➕ **زيادة** |

**الملاحظات:**
- **`stop_sequence` ناقص:** الكود اللي بيقرا الرد لازم يستخدم `data.get(...)` للـ fields الاختيارية، مش `data["stop_sequence"]`، وإلا هيقع بـ `KeyError` على Ollama مع إنه شغّال على Claude.
- **`cache_read_input_tokens` زيادة:** صفحة Ollama compatibility بتقول إن الـ `usage` فيه `input_tokens` و `output_tokens` بس (الشرح 05 جزء 5)، والرد الحقيقي فيه أكتر من كده. يعني **الرد الحقيقي هو المرجع، مش صفحة الـ docs**. والـ field ده مش من اختراع Ollama: ردود Claude الحقيقية فيها `cache_read_input_tokens` و `cache_creation_input_tokens` (مثال الـ web search في الشرح 02 جزء 2.4)، بس مثال الـ docs البسيط مش بيوريهم.

**الـ usage لنفس الرسالة مرتين ورا بعض:**

| التشغيل | `input_tokens` | `cache_read_input_tokens` | الإجمالي |
|---|:---:|:---:|:---:|
| الأول (check سريع من المساعد، الـ cache فاضي) | 35 | 0 | **35** |
| التاني (المتعلّم) | 1 | 34 | **35** |

- الإجمالي ثابت (35)، بس **اتقسم**: 34 token اتقروا من الـ KV cache بتاع Ollama، و token واحد بس اتحسب جديد.
- ده **معنى Anthropic** بالظبط: `input_tokens` = الجزء **اللي مش متعمله cache** بس، والإجمالي = `input_tokens` + `cache_read_input_tokens` + `cache_creation_input_tokens` (الشرح 03 جزء 9). يعني الـ compatibility layer بتاع Ollama **بيحوّل** أرقامه لمعنى Anthropic، وده **عكس** `/api/chat` اللي فيه `prompt_eval_count` = الكل، و `prompt_eval_cached_count` جزء منه (الشرح 05 جزء 2).
- ⚠️ **النتيجة العملية:** لو قرأت `input_tokens` لوحده كـ "حجم الـ prompt"، هتغلط لما يبقى فيه cache (1 بدل 35). ده هيفرق في تجربة الـ input tokens الجاية، وفي حساب التكلفة في Task 8.

### 2. الـ `system` كـ parameter لوحده (`build_messages_body`)

**الـ body اللي اتبعت:** نفس الرسالة (`"Hello, how are you?"`)، و `max_tokens: 100`، و `"system": "You are a pirate. Answer in one short sentence."` **top-level** جنب `model`، مش جوه `messages`.

**الرد:** `"Arrr, me hearties! How can me patches serve ye today?"`، و `stop_reason: "end_turn"`، و `usage`: `input_tokens: 30`، و `cache_read_input_tokens: 0`، و `output_tokens: 16`.

- **الـ `system` اتطبّق:** الرد pirate وجملة واحدة. يعني الـ compatibility layer بتاع Ollama بيفهم الـ `system` الـ top-level وبيحوّله للـ system block في الـ chat template.
- **الـ `LLMError` اشتغل:** رسالة `{"role": "system"}` جوه `messages` اترفضت **قبل** ما أي request يتبعت.

**ليه `input_tokens` بقى 30 بعد ما ضفنا system prompt، وكان 35 من غيره؟**
- الـ Modelfile بتاع `qwen2.5:3b` فيه **system prompt default**: `SYSTEM You are Qwen, created by Alibaba Cloud. You are a helpful assistant.` (اتأكد منه المساعد من `/api/show`). والـ template بيحط `.System` في block `<|im_start|>system`.
- لو مبعتّش `system`، Ollama بيستخدم الـ default ده. ولو بعتّ `system`، الـ prompt بتاعك **بيحل مكانه**. والـ pirate prompt أقصر من الـ default، فالإجمالي قلّ (35 ← 30).
- ⚠️ يعني **"من غير system" على Ollama مش معناه مفيش system prompt**: فيه prompt مخفي جاي من الـ Modelfile. على Claude، من غير `system` = مفيش system prompt.

**ليه `cache_read_input_tokens` بقى 0؟**
- الـ system block هو **أول** حاجة في الـ prompt. لما غيّرناه، بداية الـ prompt اتغيّرت، والـ cache بيتقري بس للجزء **المتطابق من الأول** (prefix). ونفس المبدأ في Claude: الـ prompt caching بيشتغل على الـ prefix (الشرح 03).
- وممكن كمان يكون الموديل اتشال من الـ memory مع الـ cache بتاعه، لو عدّى أكتر من 5 دقايق من آخر request (الـ `keep_alive` الـ default). التشغيلة دي لوحدها ماتقدرش تفرّق بين السببين.

### 3. من الرد الخام لـ `ChatResult` (`first_text` و `parse_messages_response`)

**نفس الـ request بالظبط** (الـ pirate system + `"Hello, how are you?"`)، بعد التشغيلة اللي فاتت ببضع دقايق:
- الرد: `"Aye, me hearties, me rudder knows I'm afloat ..."`، و `usage`: `input_tokens: 30`، و `cache_read_input_tokens: 0`، و `output_tokens: 29`.
- `ChatResult(text="Aye, ...", input_tokens=30, output_tokens=29, duration_seconds=2.96, stop_reason='end_turn', load_seconds=0.0, prompt_eval_seconds=0.0, eval_seconds=0.0)`

**كل field راح فين:**

| الرد الخام | `ChatResult` |
|---|---|
| `content[i].text` (أول block نوعه `text`) | `text` |
| `usage.input_tokens` | `input_tokens` (بمعنى Anthropic: الجزء اللي مش من الـ cache) |
| `usage.output_tokens` | `output_tokens` |
| `stop_reason` | `stop_reason` زي ما هو (`end_turn`) |
| — (مفيش توقيت في الرد) | `duration_seconds` اتقاس بـ `time.perf_counter()` حوالين الـ `httpx.post`، وفيه الـ HTTP round trip |
| — | `load_seconds` و `prompt_eval_seconds` و `eval_seconds` = `0.0` |
| `id`، و `type`، و `role`، و `model` | **اتسابوا** (مش محتاجينهم دلوقتي) |
| `usage.cache_read_input_tokens` | **اتساب** ⚠️ ده رقم مهم، و Task 8 هتضيفه (`cached_input_tokens`) |

**`cache_read_input_tokens` لسه 0، مع إن الـ prompt متطابق المرة دي:** لو الموديل كان لسه في الـ memory، كان المفروض الـ cache يتقري (زي ما حصل في الرد الأول: 34 من 35). فالأرجح إن الموديل **اتشال من الـ memory** (عدّى أكتر من الـ 5 دقايق الـ default بين التشغيلتين)، ومعاه الـ cache. وده بيرجّح السبب التاني في جزء 2. وده كمان بيوضّح عيب في رد Messages API: **مفيش `load_duration`** زي `/api/chat`، فماتقدرش تعرف من الرد إن الـ 2.96 ثانية دي فيها تحميل الموديل ولا لأ.

### 4. `messages_create_raw` والـ errors

**النداء العادي** (نفس الـ pirate request): `ChatResult(text="Ahoy there! I be cap'n Blazin' Storm. How be thee?", input_tokens=30, output_tokens=19, duration_seconds=2.57, stop_reason='end_turn', ...)`.

**كل الـ failures المتوقعة طلعت `LLMError`** (يعني اللي بينادي الـ function بيعمل `except LLMError` واحد):

| الحالة | اللي حصل |
|---|---|
| `{"role": "system"}` جوه `messages` | `build_messages_body` رفضت **قبل** أي request |
| موديل مش موجود (`qwen9:1b`) | HTTP 404، والـ body **بشكل Anthropic**: `{"type":"error","error":{"type":"not_found_error","message":"model 'qwen9:1b' not found"},"request_id":"req_..."}` |
| مفيش server على الـ port (`http://127.0.0.1:1`) | `httpx.ConnectError` اتحوّل لـ `LLMError` (`Can't reach ...`)، بعد حوالي 2 ثانية (Windows بيعيد المحاولة قبل ما يستسلم) |

- **الـ error body بتاع Ollama بنفس شكل Anthropic** (`type: "error"`، وجواه `error.type` و `error.message`)، وكمان فيه `request_id` زي Claude. يعني الكود اللي هيقرا `error.type` في Task 6 هيشتغل على الاتنين.

### 5. التجربة: نفس الرسالة على `/api/chat` وعلى `/v1/messages` (`experiments/compare_input_tokens.py`)

**الإعداد:** system = `"You are a helpful assistant. Answer in one short sentence."`، و user = `"What is the capital of Egypt?"`، و `max_tokens` = 30. في `/v1/messages` الـ system **top-level**، وفي `/api/chat` الـ system **أول رسالة**. وعشان الـ cache مايلخبطش المقارنة: `unload_model()` الأول (الـ cache بيتمسح)، وبعدين A ← B ← C بالترتيب.

| run | endpoint | الـ cache قبله | `input_tokens` | `output_tokens` | الوقت (ث) | `stop_reason` |
|---|---|---|:---:|:---:|:---:|---|
| A | `/v1/messages` | فاضي | **32** | 8 | 2.10 | `end_turn` |
| B | `/api/chat` | مليان من A | **32** | 8 | 0.29 | `stop` |
| C | `/v1/messages` | مليان من A و B | **1** | 8 | 0.43 | `end_turn` |

الإجابة في التلاتة: `'The capital of Egypt is Cairo.'`. و `load_seconds` بتاع B = 0.00، يعني A هو اللي حمّل الموديل (وده سبب الـ 2.10 ث).

**القراءة:**
- **A = B = 32:** لما الـ cache فاضي، الـ endpoint الاتنين بيطلّعوا **نفس العدد بالظبط**. يعني الـ compatibility layer بيحوّل الـ `system` الـ top-level لنفس الـ system message اللي `/api/chat` بيستخدمها، والـ prompt اللي الموديل بيشوفه (بعد الـ chat template) **متطابق** token بـ token.
- **B لسه 32 مع إن الـ cache مليان:** `prompt_eval_count` في `/api/chat` = **كل** الـ prompt، والجزء الـ cached بيتعدّ جواه.
- **C = 1:** نفس الـ prompt بالظبط، بس `/v1/messages` بيعدّ في `input_tokens` الجزء **اللي ماتقراش من الـ cache** بس. والـ 31 الباقيين (غالباً) في `cache_read_input_tokens`، و `ChatResult` مش بيحتفظ بيه (Task 8 هتضيفه). وده نفس اللي حصل في جزء 1 (1 + 34 = 35).
- **`stop_reason`:** نفس الحدث (الموديل خلّص لوحده) باسمين: `end_turn` في Anthropic، و `stop` في Ollama native. و `parse_messages_response` بينقله زي ما هو.
- ⚠️ **الأوقات مش قابلة للمقارنة مباشرة:** وقت A و C اتقاس **في الكود** حوالين الـ HTTP request، أما B فهو `total_duration` اللي Ollama بيقيسه **جوه السيرفر**. يعني أرقام A و C فيها الـ HTTP round trip.

**✍️ سؤال الـ PR: الـ input tokens متطابقة؟ ولو لأ، ليه ممكن تختلف رغم إنه نفس الموديل ونفس النص؟**
- **متطابقة لما الـ cache فاضي** (32 = 32). وده متوقع: نفس الموديل، ونفس الـ tokenizer، ونفس الـ chat template، والـ endpoint بس بيغيّر **شكل** الـ request، مش الـ prompt اللي الموديل بيشوفه.
- **بس ممكن تختلف لأسباب حقيقية:**
  1. **معنى الرقم نفسه (الـ caching):** `input_tokens` في Anthropic = الجزء اللي **مش** من الـ cache، و `prompt_eval_count` في Ollama = الكل. نفس الـ prompt طلع 32 و 1 (B مقابل C). والإجمالي الحقيقي في Anthropic = `input_tokens` + `cache_read_input_tokens` + `cache_creation_input_tokens`.
  2. **الـ prompt مش النص بتاعك بس:** الموديل بيشوف النص **جوه chat template** فيه special tokens (`<|im_start|>system`...) والأدوار. ولو الـ endpoint أو الـ provider بنى الـ template بشكل مختلف، العدد بيختلف. مثال شفناه في جزء 2: من غير `system`، Ollama بيحط الـ system prompt الـ default بتاع الـ Modelfile (35 token) بدل الـ pirate prompt (30). وكمان الـ template بيحط تعريف الـ tools جوه الـ system block (Step 10)، وClaude بيضيف system prompt لوحده للـ structured outputs (الشرح 02 جزء 3.7). يعني features زي دي بتزوّد tokens إنت مكتبتهاش.
  3. **على Claude الحقيقي:** tokenizer مختلف خالص. أرقام Ollama compatibility "approximations based on the underlying model's tokenizer" (الشرح 05 جزء 5)، و Claude Opus 4.7 وأحدث بيطلّعوا ~30% tokens أكتر لنفس النص (الشرح 01 جزء 4.1). فـ 32 هنا **مش** 32 على Claude.

### 6. التجربة: الـ prefill على Ollama (`experiments/prefill.py`)

**الإعداد:** مثال الـ docs بالحرف (`04-anthropic-messages-api.pdf` ص 4–5): السؤال `"What is Latin for ant? (A) Apoidea, (B) Rhopalocera, (C) Formicidae"`، وآخر رسالة **assistant** فيها `"The answer is ("`. و 3 تشغيلات: بالـ prefill و `max_tokens=1`، وبالـ prefill و `max_tokens=30`، ومن غير prefill (control) و `max_tokens=30`.

| التشغيلة | الرد (`text`) | الجملة كاملة (prefill + رد) | `stop_reason` | `output_tokens` |
|---|---|---|---|:---:|
| prefill، `max_tokens=1` | `'A'` | `'The answer is (A'` | `max_tokens` | 1 |
| prefill، `max_tokens=30` | `'A) Apoidea. \n\nLatin names often reflect ...'` | `'The answer is (A) Apoidea. ...'` | `max_tokens` | 30 |
| من غير prefill، `max_tokens=30` | `'None of the options provided are correct ... **"formica"**. For'` | — | `max_tokens` | 30 |

**القراءة:**
- **الـ prefill اشتغل على Ollama:** مفيش 400، والرد فيه **التكملة بس** (`'A'`) من غير الـ prefill، و `stop_reason: "max_tokens"` بعد token واحد. **نفس ميكانيكية** مثال الـ docs على Claude Opus 4.5 بالظبط. والدليل إنه كمّل من الـ prefill فعلاً: في تشغيلة الـ 30 الرد بدأ بـ `A)`، يعني قفل القوس اللي الـ prefill فتحه.
- ⚠️ **بس الإجابة غلط:** `qwen2.5:3b` اختار **(A) Apoidea** (دي فصيلة النحل)، والصح **(C) Formicidae** (فصيلة النمل، ومثال الـ docs على Claude جاب `C`). الـ prefill بيتحكم في **شكل وبداية** الرد، مش في **صحته**.
- **الـ control بيوضّح الـ prefill غيّر إيه:** من غير prefill، الموديل ماختارش حرف خالص. قال إن مفيش اختيار صح، وإن الكلمة اللاتيني `formica` (ودي فعلاً كلمة النمل باللاتيني، و Formicidae متشتقة منها). يعني الـ prefill **أجبر** الموديل يلتزم بحرف من أول token، من غير أي مساحة يفكّر فيها، والموديل الصغير التزم بحرف غلط.
- الـ 3 تشغيلات كلها `stop_reason: "max_tokens"`، فحتى تشغيلة الـ 30 اتقطعت في نص الجملة. ده تذكير إن الـ `stop_reason` لازم يتشيّك قبل ما تعتبر الرد كامل.

**✍️ سؤال الـ PR: نفس الـ request هيحصل له إيه على Claude Opus 5.5؟** (من الـ docs، من غير تجربة)
- **هيترفض بـ HTTP 400.** صفحة Messages API (ص 4) بتقول إن قبول الـ prefill **بيعتمد على الموديل، مش على الـ API version**: Claude 4.5 والأقدم بيقبلوه (لو الموديل مش retired)، و**كل الموديلات التانية** بترجّع 400. و Opus 5.5 موديل جديد.
- **شكل الـ error** (صفحة Errors ص 8، *Prefill not supported*): `{"type": "error", "error": {"type": "invalid_request_error", "message": "This model does not support assistant message prefill. The conversation must end with a user message."}}`.
- **كودنا هيعمل إيه:** `build_messages_body` مش بتشيّك على الحالة دي (بتشيّك على الـ `system` role بس)، فالـ request هيتبعت، و `messages_create_raw` هتشوف `status_code >= 400` وترمي `LLMError("Messages API returned HTTP 400: {...invalid_request_error...}")`. وده مقصود: الـ prefill **صح** على Ollama وعلى Claude 4.5، فالقاعدة دي تخص الموديل، والـ API هو اللي يقررها.
- **البديل على Opus 5.5** (الـ docs ص 6): تخلّي آخر رسالة **user**، وتطلب في الـ **system prompt** الحرف بس، وتكبّر `max_tokens` (لأن الـ thinking tokens بتتحسب منه)، وتقرا الحرف من الـ **text block**، اللي ممكن ييجي **بعد thinking block**. ودي بالظبط وظيفة `first_text`.

---

### 📋 إجابات أسئلة Task 1 (للـ PR)

1. **الـ fields (رد Ollama مقابل مثال الـ docs):** نفس الشكل (`id`، و `type`، و `role`، و `model`، و `content` كـ list of blocks، و `stop_reason`، و `usage`). **ناقص:** `stop_sequence` (الـ key نفسه مش موجود). **زيادة:** `usage.cache_read_input_tokens`، ومعناه زي Anthropic: `input_tokens` هو الجزء اللي **مش** من الـ cache (1 + 34 = 35). التفاصيل في جزء 1.
2. **الـ input tokens (`/api/chat` مقابل `/v1/messages`):** متطابقة لما الـ cache فاضي (32 = 32). بس ممكن تختلف بسبب: (أ) معنى الرقم مع الـ caching (`/v1/messages` طلّع 1 لنفس الـ prompt بعد الـ cache، و `/api/chat` طلّع 32)، (ب) الـ chat template والحاجات اللي بتتضاف للـ prompt (الـ system الـ default بتاع الـ Modelfile، والـ tools...)، (ج) tokenizer مختلف على Claude الحقيقي. التفاصيل في جزء 5.
3. **الـ prefill:** اشتغل على Ollama (`'A'` و `max_tokens`، يعني تكملة بس، بس الإجابة غلط). وعلى **Claude Opus 5.5 هيرجع HTTP 400 `invalid_request_error`**، و `messages_create_raw` هترميه `LLMError`. التفاصيل في جزء 6.
