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

---

## Task 2 — `AnthropicProvider` بالـ SDK الرسمي

> **الكود:** `providers.py` (`split_system`، و `parse_anthropic_message`، و `describe_status_error`، و `AnthropicProvider`، و `get_provider()` بـ `LLM_PROVIDER=anthropic`)، و 15 test جديد في `test_providers.py` (**30 tests passed**، من غير network)، وتجربتين: `experiments/anthropic_errors.py` و `experiments/same_line.py`. والـ SDK: `anthropic` 2.20.0.

### 1. شكل الـ `Message` اللي الـ SDK بيرجّعه (في الـ REPL، على Ollama)

`client.messages.create(model="qwen2.5:3b", max_tokens=50, system="Answer in one short sentence.", messages=[user "What is Laravel?"])`:

| الـ expression | النتيجة |
|---|---|
| `type(message)` | `anthropic.types.message.Message` (Pydantic model، **مش dict**) |
| `message.content` | `[TextBlock(citations=None, text='Laravel is a PHP framework ...', type='text')]` |
| `message.usage` | `Usage(... cache_read_input_tokens=0, input_tokens=23, output_tokens=25, ...)`، وباقي الـ fields (`cache_creation`، و `service_tier`، و `inference_geo`...) بـ `None` |
| `message.stop_reason` | `'end_turn'` |
| `message._request_id` | **`None`** (الـ REPL مطبعش حاجة) |

**القراءة:**
- الرد **attributes** (`message.content`) مش keys (`data["content"]`) زي Task 1. عشان كده `parse_anthropic_message` اتعملها test بـ `types.SimpleNamespace` (object شكله زي `Message`)، من غير network.
- **`_request_id` بـ `None` على Ollama:** الـ SDK بياخده من الـ **header** اسمه `request-id`، و Ollama مش بيبعته. بس Ollama بيحط `request_id` **جوه الـ error body** (Task 1، جزء 4). عشان كده `describe_status_error` بتدوّر في الـ header الأول (`error.request_id`)، ولو `None` في `error.body`.

### 2. الـ provider على Ollama (في الـ REPL)

| النداء | النتيجة |
|---|---|
| `chat([system, user "What is Laravel?"])` | رد جملة واحدة، `input_tokens=23`، `output_tokens=23`، `stop_reason='end_turn'`. الـ system اتفصل لوحده (`split_system`) |
| `chat([user "Count from 1 to 10, comma separated."], stop=["5"])` | `text='1, 2, 3, 4, '`، و `stop_reason=` **`'end_turn'`** |
| `chat([user "Hi"], temperature=0)` | `UnsupportedParameterError` من الـ check في `chat()`، **قبل** أي request |

- **الـ stop اشتغل** (النص وقف قبل الـ `"5"`، والـ `"5"` نفسها مش في النص)، **بس** الـ `stop_reason` طلع `end_turn` مش `stop_sequence`. ده متوافق مع الشرح 05 جزء 5: Ollama بيرجّع `end_turn` و `max_tokens` و `tool_use` بس، ومن غير field الـ `stop_sequence` (Task 1، جزء 1). على Claude الحقيقي المفروض `stop_reason: "stop_sequence"` و `stop_sequence: "5"`.

### 3. الـ errors (`experiments/anthropic_errors.py`)

| الحالة | الوقت | الـ `LLMError` | `caused by` |
|---|:---:|---|---|
| موديل مش موجود (`qwen9:1b`)، Ollama شغّال | 0.0 ث | `Model or endpoint not found: qwen9:1b at http://127.0.0.1:11434. On Ollama: ollama pull qwen9:1b. HTTP 404 not_found_error: model 'qwen9:1b' not found (request_id: req_b69cf1aea2f7653745c7d179)` | `NotFoundError` |
| `qwen2.5:3b`، Ollama شغّال | 0.8 ث | (رد عادي، اتقطع عند `max_tokens=20`) | — |
| الاتنين، و Ollama **مقفول** | **7.5 ث** | `Can't reach http://127.0.0.1:11434. Is the server (the Ollama app) running?` | `APIConnectionError` |

**القراءة:**
- كل exception من الـ SDK طلع `LLMError` (الـ caller بيمسك type واحد ومايعرفش إن فيه SDK)، والـ `raise ... from e` حفظ الأصلية في `e.__cause__`.
- **الـ `request_id` جه من الـ body:** من غير الـ fallback في `describe_status_error` كانت الرسالة هتطلع من غير id على Ollama.
- **ليه 7.5 ث مع إن مفيش حد على الـ port؟** قست بـ SDK client على `http://127.0.0.1:1` (المساعد، نفس الجهاز):

  | `max_retries` | الوقت |
  |---|:---:|
  | `0` (محاولة واحدة) | 2.04 ث |
  | `2` (الـ default بتاع الـ SDK) | 7.45 ث |

  يعني سببين مع بعض: (1) **Windows** بيعيد محاولة الـ connect على port مقفول قبل ما يستسلم (~2 ث للمحاولة، نفس اللي حصل مع httpx في Task 1)، و (2) **الـ SDK بيعمل retry لوحده** مرتين بـ backoff بينهم. 3 محاولات × ~2 ث + ~1.5 ث backoff ≈ 7.5 ث. والـ `messages_raw.py` (httpx من غير retries) بيفشل في ~2 ث. Task 6 هتظبط `max_retries` من الـ constructor.

### 4. الإثبات: نفس السطر على الـ 3 providers (`experiments/same_line.py`)

نفس الملف (`get_provider().chat(MESSAGES, max_tokens=60)`، والـ system أول رسالة بشكل Step 03)، والـ env بس اللي اتغيّر في PowerShell:

| `LLM_PROVIDER` | الـ env التاني | الرد | `input_tokens` | `output_tokens` | الوقت | `stop_reason` |
|---|---|---|:---:|:---:|:---:|---|
| (مش موجود ← `ollama`) | — | `'Laravel is a PHP framework for web applications that follows the Model-View-Controller (MVC) architectural pattern.'` | 23 | 25 | 2.60 ث | `stop` |
| `openai_compat` | `LLM_BASE_URL=http://127.0.0.1:11434/v1`، `LLM_API_KEY=ollama` | `'Laravel is a web application framework with routing, view rendering, middleware, authentication, and unit testing support.'` | 23 | 23 | 0.99 ث | `stop` |
| `anthropic` | `LLM_BASE_URL=http://127.0.0.1:11434` (**من غير `/v1`**)، `LLM_API_KEY=ollama` | `'Laravel is a PHP framework for crafting dynamic and beautiful websites and applications.'` | **1** | 16 | 0.62 ث | `end_turn` |
| `anthropic` من غير `LLM_API_KEY` | — | `LLMError: LLM_PROVIDER=anthropic needs LLM_API_KEY in the environment (never in code). ...` | | | | |

**القراءة:**
- ✅ **الـ 3 ردوا من نفس السطر**، والـ system اتبعت صح للتلاتة. وده المقصود من الـ interface: زي `MAIL_MAILER` في Laravel.
- **`/v1` في `LLM_BASE_URL`:** `OpenAICompatibleProvider` بيزوّد `/chat/completions` بس، فالـ URL لازم يبقى فيه `/v1`. والـ SDK بيزوّد `/v1/messages` لوحده، فالـ URL من غيره (ولو اتحط هيروح لـ `/v1/v1/messages`).
- **`input_tokens=1` في الـ anthropic:** نفس ملاحظة Task 1 (جزء 1 و 5): `input_tokens` في الـ Messages API = الجزء **اللي مش من الـ cache** بس، والـ prompt كان في الـ cache من التشغيلتين اللي قبله. و `parse_anthropic_message` بيقرا `input_tokens` بس، فالرقم ده **مايتحسبش بيه تكلفة**. Task 8 هتضيف `cached_input_tokens`.
- **`stop_reason` بأسماء مختلفة لنفس الحدث** (`stop` مقابل `end_turn`)، و `ChatResult` بينقله زي ما هو. يعني أي كود بيشيّك على `stop_reason` لسه لازم يعرف الـ provider (`length` في Ollama = `max_tokens` في Anthropic).
- ⚠️ **الأوقات مش مقارنة عادلة:** التشغيلة الأولى بعد ما Ollama اتفتح من جديد (تجربة جزء 3)، فغالباً فيها تحميل الموديل. و `ollama` بياخد `total_duration` من الـ server، والاتنين التانيين بيقيسوا من الكود ومعاهم الـ HTTP round trip.
- الردود الـ 3 مختلفة، لأن مفيش `temperature` اتبعت (الـ default sampling)، ومفيش `seed`.

---

### 📋 إجابات أسئلة Task 2 (للـ PR)

**1. ليه `allow_sampling_params=False` هو الـ default؟**
لأن الغلطتين مش زي بعض:
- **لو الـ default كان `True` ونسيت تقفله:** الكود يعدّي كل التجارب على Ollama (بيقبل `temperature`)، وأول ما تحوّل لـ Claude 4.7+ كل request فيه `temperature` يترفض بـ **HTTP 400 في production**، قدام المستخدمين، وبعد ما الكود اتعمله deploy.
- **لو الـ default `False` ونسيت تفتحه:** تاخد `UnsupportedParameterError` **على جهازك، قبل أي request**، برسالة بتقول الحل (`allow_sampling_params=True` أو `LLM_ALLOW_SAMPLING_PARAMS=1`).

يعني الـ default الآمن هو اللي يخلّي الغلطة تبان **بدري وفي مكان رخيص**. وده نفس مبدأ "fail fast" اللي في `OpenAICompatibleProvider` (الـ `context_size` بيفشل في الـ constructor). وكمان على Claude الصح أصلاً إنك توجّه الموديل بالـ **prompt** مش بالـ `temperature` (الشرح 02 جزء 1.1). وعشان كده `get_provider()` بيقرا `LLM_ALLOW_SAMPLING_PARAMS` (مقفول لو مش موجود)، بدل ما يستنتجه من الـ `base_url`.

**2. إيه اللي ماتقدرش تتأكد منه على Ollama، ومحتاج Claude الحقيقي؟**
1. **الـ `temperature`:** Ollama بيقبله، و Claude 4.7+ بيرجّع 400 (ومن API version `2026-10-21` أي قيمة خالص). الـ check بتاعنا بيمنعه، بس الـ 400 نفسها ماشفنهاش.
2. **`stop_reason: "stop_sequence"` و field الـ `stop_sequence`:** Ollama رجّع `end_turn` رغم إن الـ stop اشتغل (جزء 2).
3. **الـ `request_id` من الـ header** (`error.request_id` و `message._request_id`): Ollama مش بيبعت `request-id` (جزء 1)، فإحنا جرّبنا الـ fallback من الـ body بس.
4. **الـ tokens والتكلفة:** أرقام Ollama بـ tokenizer الـ Qwen، و Claude الجديد tokenizer تاني (~30% أكتر لنفس النص). والـ `cache_creation_input_tokens` والـ `cache_control` مش مدعومين في Ollama (Task 8 و Bonus B1).
5. **الـ thinking blocks قبل الـ text:** الـ test بتاع `parse_anthropic_message` بيغطيها بـ object وهمي، بس `qwen2.5:3b` مابيرجّعش thinking، فمشفنهاش في رد حقيقي.
6. **الـ errors الحقيقية:** 401 بـ key غلط (Ollama مش بيتشيك على الـ key أصلاً)، و 429 (rate limit و spend limit)، و 529 (overloaded)، و 400 بتاعة الـ prefill (Task 1). يعني فرع `AuthenticationError` وفرع الـ `APIStatusError` العام في `chat()` ماتجرّبوش.
7. **`stop_reason: "refusal"`** (ومعاها `stop_details`، الشرح 02 جزء 1.1): Ollama مابيرجّعهاش، فماشفناش إزاي `ChatResult` بيبان مع رفض حقيقي.
8. **الجودة والسلوك:** الموديل `qwen2.5:3b` مش Claude. يعني الإجابات، والالتزام بالـ system prompt، والـ structured outputs (Task 5) كلها هتختلف.
9. **السرعة والـ connection pool:** على Ollama الـ connection local ومن غير TLS، ففايدة الـ client الواحد (الـ handshake مرة واحدة) مش هتبان غير على `api.anthropic.com`.

---

## Task 3 — Streaming بـ 3 طرق، وقياس الـ TTFT

> **الكود:** `streaming.py` (`StreamStats`، و `parse_sse_lines`، و `parse_ndjson_lines`، و `stream_ollama_native`، و `stream_messages_sse`، و `stream_with_sdk`، و `print_sse_usages` لسؤال الـ PR)، و `test_streaming.py` (**12 tests passed**، من غير network: 10 للـ parsers على سطور شكلها زي الـ docs، و 2 لـ `stream_messages_sse` بـ fake `httpx.stream`)، وتجربتين: `experiments/raw_stream.py` و `experiments/ttft.py` (النتايج في `experiments/results/ttft.json`). والمكتبات: `anthropic` 2.20.0 و httpx 0.29.0.

### 1. الـ bytes الخام على الـ connection (`experiments/raw_stream.py`)

نفس الرسالة (`"Say hi"`) على الـ 2 endpoints، بـ `httpx.stream` و `iter_lines()`، وكل سطر مطبوع بـ `repr`:

**NDJSON (`/api/chat`، `num_predict: 5`):** 6 سطور، كل سطر JSON كامل:
```
{"model":"qwen2.5:3b","created_at":"...","message":{"role":"assistant","content":"Hi"},"done":false}
... (" there"، و "!"، و " How"، و " can")
{"model":"qwen2.5:3b",...,"message":{"role":"assistant","content":""},"done":true,"done_reason":"length",
 "total_duration":1948433000,"load_duration":1582460600,"prompt_eval_count":31,"prompt_eval_cached_count":0,
 "prompt_eval_duration":203460000,"eval_count":5,"eval_duration":159923000}
```
- النص في `message.content`، و **الأرقام في آخر سطر بس** (`done: true`)، والـ `content` بتاعه فاضي.
- التشغيلة دي كانت **cold**: `load_duration` = 1.58 ث، و `prompt_eval_cached_count` = 0.

**SSE (`/v1/messages`، `max_tokens: 20`):** كل event عبارة عن سطر `event: <type>`، وبعده `data: <json>` (والـ JSON فيه نفس `type`)، وبعدهم **سطر فاضي** `''`. والترتيب نفس الشرح 02 جزء 2.2:
`message_start` ← `content_block_start` ← 10 × `content_block_delta` (`text_delta`) ← `content_block_stop` ← `message_delta` ← `message_stop`.
- **مفيش `ping`** خالص من Ollama (Claude بيبعته، الشرح 02 جزء 2.4). عشان كده الـ tests بتعمل سطور `ping` بإيدها.
- **مفيش `error` event** كمان (الشرح 05: Ollama compat مش بيبعته). فالـ test بتاعه بـ fake server.

### 2. cold مقابل warm (`stream_ollama_native`، نفس السؤال مرتين ورا بعض)

السؤال `"Write 3 short sentences about the Nile."`:

| التشغيلة | `ttft_seconds` | `total_seconds` | `output_tokens` |
|---|:---:|:---:|:---:|
| 1 (الموديل اتشال بعد 5 دقايق من غير requests) | **1.92** | 5.06 | 87 |
| 2 (ورا الأولى على طول) | **0.17** | 3.07 | 82 |

- الفرق (~1.75 ث) هو تحميل الموديل من الـ disk، قريب من الـ 1.81 ث cold في Step 03 Task 3. عشان كده `ttft.py` بيعمل `load_model()` الأول.
- **ليه الـ warm 0.17 مش 0.08 زي Step 03؟** الـ 0.08 كانت `prompt_eval_duration` من أرقام Ollama نفسه، يعني قراية الـ prompt بس. إنما الـ 0.17 مقاسة **من بره** (`perf_counter` قبل الـ request لحد أول حتة نص)، ففيها كمان أول token decode، والـ HTTP، وعمل الـ `httpx` client (جزء 5). وده الـ TTFT اللي اليوزر بيحسّه.

### 3. الـ `usage` في `message_start` مقابل `message_delta` (سؤال الـ PR الأول)

`print_sse_usages`، نفس السؤال، تشغيلتين:
```
message_start usage: {'input_tokens': 10, 'output_tokens': 0}
message_delta usage: {'input_tokens': 1, 'cache_read_input_tokens': 37, 'output_tokens': 81}
message_start usage: {'input_tokens': 10, 'output_tokens': 0}
message_delta usage: {'input_tokens': 1, 'cache_read_input_tokens': 37, 'output_tokens': 104}
```

| المكان | `input_tokens` | `cache_read_input_tokens` | الإجمالي |
|---|:---:|:---:|:---:|
| `message_start` | 10 | — | 10 |
| `message_delta` | 1 | 37 | **38** |
| `/api/chat` (`prompt_eval_count`، نفس السؤال) | 38 | — | **38** |

- و `"Say hi"` (جزء 1) كان `message_start` فيه `input_tokens: 2`، و `message_delta` فيه `input_tokens: 1` و `cache_read_input_tokens: 30` (الإجمالي 31 = `prompt_eval_count` في الـ NDJSON).

### 4. الـ 3 طرق مرة واحدة (`uv run python streaming.py`)

| الطريقة | TTFT | الوقت الكلي | `input_tokens` | `output_tokens` | `stop_reason` |
|---|:---:|:---:|:---:|:---:|---|
| 1. native (NDJSON) | 0.27 | 2.60 | 38 | 66 | `stop` |
| 2. SSE بإيدنا | 0.23 | 3.34 | 1 | 86 | `end_turn` |
| 3. SDK | 0.07 | 2.60 | 1 | 72 | `end_turn` |

- **الـ SDK بياخد الـ input من آخر event:** `input_tokens = 1` زي الـ SSE بتاعنا، مش 10 بتاعة `message_start`. يعني الـ SDK بيعمل اللي إحنا عملناه: `message_delta` يكتب على `message_start`.
- ⚠️ `input_tokens` في الـ SSE والـ SDK بالمعنى بتاع Anthropic (الجزء اللي **مش** من الـ cache)، فهو مش حجم الـ prompt. Task 8 هتضيف `cached_input_tokens`.
- **`stop_reason`** بأسماء مختلفة لنفس الحدث (`stop` في native، و `end_turn` في الـ Messages API)، زي Task 2.

### 5. تجربة الـ TTFT (`experiments/ttft.py`)

**الإعداد:** `"Write about 300 words about the history of the Nile."`، و `load_model()` الأول (warm)، ومفيش request بيبعت `keep_alive` (كلهم على الـ default بتاع Ollama، 5 دقايق، وكل request بيجدده). 5 runs لكل طريقة، ورا بعض. الـ non-streaming عن طريق `llm_client.chat` (الـ TTFT = الوقت الكلي، لأن أول كلمة مش بتوصل قبل الرد كله). و `max_tokens` = 512 في الـ SSE والـ SDK، ومفيش حد في الـ native و `chat`. الجهاز: الـ personal desktop (CPU).

**كل الـ runs:**

| الطريقة | run 1 | run 2 | run 3 | run 4 | run 5 |
|---|---|---|---|---|---|
| `non_streaming` (ttft = total) | 21.64 ث / 566 | 15.87 / 427 | 16.56 / 450 | 16.66 / 450 | 16.01 / 432 |
| `ollama_native` ttft / total / tokens | 0.24 / 17.71 / 468 | 0.17 / 16.14 / 429 | 0.19 / 17.55 / 472 | 0.25 / 14.24 / 380 | 0.15 / 16.01 / 426 |
| `messages_sse` | 0.19 / 15.11 / 406 | 0.17 / 14.67 / 398 | 0.19 / 14.58 / 397 | 0.20 / 16.42 / 431 | 0.20 / 15.14 / 406 |
| `sdk` | 0.12 / 12.23 / 331 | 0.05 / 15.54 / 421 | 0.05 / 13.87 / 380 | 0.05 / 18.11 / 492 | 0.05 / 17.44 / 473 |

**المتوسطات:**

| الطريقة | TTFT (ث) | الوقت الكلي (ث) | output tokens | ms لكل token (الكلي ÷ tokens) |
|---|:---:|:---:|:---:|:---:|
| `non_streaming` | **17.35** | 17.35 | 465 | 37.3 |
| `ollama_native` | **0.20** | 16.33 | 435 | 37.5 |
| `messages_sse` | **0.19** | 15.18 | 408 | 37.2 |
| `sdk` | **0.07** | 15.44 | 419 | 36.9 |

**القراءة:**
- **الـ TTFT:** من 17.35 ث لـ 0.07–0.20 ث، يعني اليوزر بيشوف أول كلمة أسرع بـ **~87 مرة** (native و SSE) و **~250 مرة** (SDK).
- **الوقت الكلي ماتغيّرش:** الفرق في الوقت الكلي بين الطرق جاي من **طول الرد** (331 لـ 566 token)، مش من الـ streaming. لما تقسم على عدد الـ tokens، الـ 4 طرق ~37 ms لكل token (~27 token/s). وده نفس كلام الكورس: الـ streaming مش بيسرّع الرد، بيخلّي أول حتة تبان بدري.
- **run 1 في الـ non-streaming (21.64 ث)** مش cold: الرد كان أطول (566 token)، و 21.64 ÷ 566 = 38 ms، زي الباقي.
- **الـ SDK run 1 (0.12) أبطأ من باقي الـ SDK runs (0.05):** أول request بيفتح الـ connection، والـ runs اللي بعده بتعيد استخدامها من الـ pool بتاع الـ client (الـ client متعمل مرة واحدة فوق في السكريبت).

**ليه الـ SDK أسرع بـ ~0.13 ث في الـ TTFT؟** قاس المساعد على نفس الجهاز (`httpx` 0.29.0، على `/api/version`):

| العملية | الوقت |
|---|:---:|
| `httpx.Client()` جديد (من غير أي request) | ~0.10–0.12 ث |
| `httpx.get(...)` (بيعمل client جديد كل مرة) | ~0.11–0.12 ث |
| `client.get(...)` بـ client واحد بيتعاد استخدامه | ~0.001–0.004 ث |

- `httpx.stream(...)` و `httpx.post(...)` (الـ functions اللي على مستوى الـ module) بيعملوا **`httpx.Client` جديد مع كل request**، وعمل الـ client لوحده بياخد ~0.1 ث (غالباً تجهيز الـ SSL context، حتى لو الـ URL `http`). وده بيتحسب جوه الـ TTFT، لأن `start` بيتسجّل قبله.
- الـ SDK بيعمل client **مرة واحدة** في `anthropic.Anthropic(...)`، وكل الـ requests بتعيد استخدامه وبتعيد استخدام الـ connection.
- 0.20 − 0.07 ≈ 0.13 ث ≈ تمن الـ client الجديد. يعني الفرق **مش** في الـ NDJSON مقابل الـ SSE (native و SSE تقريباً زي بعض: 0.20 و 0.19)، الفرق في **الـ client**.
- 💡 **الحل:** `httpx.Client` واحد على مستوى الـ provider، زي ما الـ SDK بيعمل، و `client.stream(...)` بدل `httpx.stream(...)`. ده مكانه لما الـ providers ياخدوا `stream()` في Task 4.

---

### 📋 إجابات أسئلة Task 3 (للـ PR)

**1. في الـ SSE من Ollama، الـ `usage` في `message_start` فيه أرقام حقيقية؟**
**لأ.** `message_start` طلّع `input_tokens: 10` لـ `"Write 3 short sentences about the Nile."` و `2` لـ `"Say hi"`، و `output_tokens: 0`. أما `message_delta` فطلّع `input_tokens: 1` + `cache_read_input_tokens: 37` = **38**، وده بالظبط `prompt_eval_count` بتاع `/api/chat` لنفس السؤال (جزء 3). الرقم في `message_start` بيطلع **قبل** ما الموديل يقرا الـ prompt، وقريب من عدد كلام رسالة اليوزر بس (من غير الـ chat template ولا الـ system prompt الـ default بتاع الـ Modelfile). يعني شكله **تقدير**، والـ output ده مابيقولش Ollama بيحسبه إزاي بالظبط. والرقم الحقيقي بييجي في الآخر بس.

**ده بيقولك إيه عن إنك تعتمد على مكان واحد للـ tokens؟**
- **على Claude** الـ docs بتوري الأرقام الحقيقية في `message_start` (`input_tokens: 25`)، و `message_delta` فيه `output_tokens` بس (الشرح 02 جزء 2.4). **وعلى Ollama** الحقيقي في `message_delta`. يعني نفس الـ API، والـ server هو اللي بيقرر الرقم الحقيقي فين.
- لو كودك بيقرا `message_start` بس، هيحسب على Ollama 10 بدل 38. ولو بيقرا `message_delta` بس، ممكن مايلاقيش `input_tokens` خالص على Claude.
- **الحل اللي في `stream_messages_sse`:** اقرا الاتنين، والأحدث يكسب: `input_tokens` من `message_start`، و `message_delta` يكتب عليه **لو** فيه رقم (`usage.get("input_tokens", input_tokens)`). و `output_tokens` من آخر `message_delta` (تراكمي، الشرح 02 جزء 2.2). والـ SDK بيعمل نفس الحاجة (جزء 4: `input_tokens = 1` مش 10).
- واختبر على **ردود حقيقية** من كل server، مش على صفحة الـ docs بس. وده نفس درس Task 1 (`stop_sequence` ناقص، و `cache_read_input_tokens` زيادة).

**2. الـ streaming قلّل الـ TTFT قد إيه؟ والوقت الكلي اتغيّر؟**

| | non-streaming | streaming | النسبة |
|---|:---:|:---:|:---:|
| الكورس (Haiku، 500 token) | 4.19 ث | 0.49 ث | ~8.6× |
| إحنا (`qwen2.5:3b` على CPU، ~440 token) | 17.35 ث | 0.07–0.20 ث | ~87–250× |
| Step 03 Task 3 (warm) | — | 0.08 ث (`prompt_eval_duration` بس) | — |

- **الـ TTFT قلّ من 17.35 ث لـ 0.07–0.20 ث.** والنسبة عندنا أكبر بكتير من الكورس لسببين: (1) **الـ generation عندنا أبطأ** (~27 token/s على الـ CPU، و Haiku في الكورس ~120 token/s)، فاستنّي الرد كله بيوجع أكتر. و (2) **مفيش network:** الـ server على نفس الجهاز، فالـ TTFT بتاعنا = تجهيز + قراية الـ prompt + أول token، من غير الـ round trip للـ cloud ولا الـ queue اللي في الـ 0.49 بتاعة الكورس.
- **الوقت الكلي ماتغيّرش:** ~37 ms لكل token في الـ 4 طرق، والفرق في المتوسطات جاي من طول الردود. نفس كلام الكورس بالظبط (4.19 مقابل 4.27): الـ streaming بيغيّر **إمتى اليوزر يشوف أول حاجة**، مش **إمتى الرد يخلص**.
- **مقارنة بـ Step 03 (0.08 ث):** الـ SDK (0.07، و 0.05 بعد أول run) قريب منها. أما native و SSE (0.20) فأكتر، لأن فيهم ~0.1 ث عمل `httpx.Client` جديد مع كل request، و الـ 0.08 بتاعة Step 03 كانت رقم Ollama نفسه، من غير الـ HTTP ولا Python.

**3. ليه ممكن الـ 3 طرق streaming يختلفوا؟**
- **الـ client والـ connection (السبب اللي شفناه هنا):** `httpx.stream()` بيعمل client جديد وconnection جديدة مع كل request (~0.1 ث)، والـ SDK بيعيد استخدام client واحد وconnection مفتوحة (جزء 5). وده الفرق الأكبر: 0.20 مقابل 0.07.
- **الـ endpoint والـ format:** `/api/chat` (NDJSON) و `/v1/messages` (SSE) بيعدّوا على كود مختلف جوه Ollama (الـ compatibility layer بيحوّل الـ request والـ response). بس الفرق ده عندنا صغير جداً (0.20 مقابل 0.19).
- **الـ parsing في Python:** الـ SSE محتاج سطرين لكل event وفلتر على النوع، والـ SDK بيعمل كمان objects (Pydantic) لكل event. بس ده microseconds لكل event، ومش باين جنب الـ ~37 ms لكل token.
- **الـ prompt نفسه مختلف شوية:** الـ native بيستخدم الـ Modelfile زي ما هو، و `/v1/messages` بيحوّل الرسايل للـ template. فعدد الـ tokens وحالة الـ cache ممكن يختلفوا (`input_tokens` 1 + 37 cached مقابل 38).
- **الضوضاء:** 5 runs بس، والـ CPU شغّال عليه حاجات تانية، والردود أطوالها مختلفة. عشان كده بنقارن المتوسطات، ونقسم الوقت الكلي على عدد الـ tokens.

---

## Task 4 — Streaming chat CLI على أي provider

> **الكود:** `chat_cli.py` و `test_trim.py` (اتنسخوا من Step 02، و `token_counter.py` مش محتاجينه). و `providers.py`: `LLMProvider.stream()` (abstract)، و `context_size` على الـ base class، و `get_provider(context_size=None)`، و `split_system` بقت تلزق رسايل الـ system اللي في الأول. و `streaming.py`: `stream_ollama_native` بياخد `max_tokens` و `context_size`، و `httpx.TransportError` ← `LLMError`، و `stream_with_sdk` بيجمع الـ cache في `input_tokens`. وفيه `experiments/provider_stream.py`. والـ tests: `test_streaming.py` **16**، و `test_providers.py` **34**، و `test_chat_cli.py` **4**، و `test_trim.py` عدّى، وكلهم من غير network.

### 1. `provider.stream()` على الاتنين (`experiments/provider_stream.py`)
system prompt بيقول "ابدأ كل رد بـ `Arr!`"، و `max_tokens=80`:

| `LLM_PROVIDER` | بدأ بـ `Arr!` | TTFT | الكلي | in | out | stop |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| `ollama` (`/api/chat`) | ✅ | 1.91 ث | 3.21 ث | 35 | 38 | `stop` |
| `anthropic` (SDK ← `/v1/messages`) | ✅ | 0.08 ث | 1.63 ث | **1** | 41 | `end_turn` |

- **الـ system prompt وصل للاتنين:** في `ollama` جوه الـ list، وفي `anthropic` كـ `system=...` عن طريق `split_system`.
- **`in: 1` في `anthropic`:** الـ SDK بيحط في `usage.input_tokens` الجزء الجديد بس، والباقي (33) في `cache_read_input_tokens` (نفس اللي شفناه في Task 3). ولأن الـ CLI بيحسب "استخدمت قد إيه من الـ context" من الرقم ده، `stream_with_sdk` بقى بيجمع `input + cache_read + cache_creation`، وده اللي docs Anthropic بتسميه total input. بعدها `in` بقى **34** في الاتنين لنفس الرسالة. ⚠️ في Task 8 (التكلفة) هنحتاجهم منفصلين، لأن الـ cache read أرخص.
- **الـ TTFT بتاع `ollama` (~1.9 ث) في أول رسالة:** ده reload للموديل، مش الـ streaming. `/api/chat` بـ `num_ctx` مختلف عن آخر تحميل بيعيد تحميل الموديل (Step 03: ~1.6–1.9 ث). والرسايل اللي بعدها كانت 0.25–0.29 ث.

### 2. الـ CLI بالـ streaming (نفس الكود، provider مختلف)
نفس الرسايل على الاتنين:

| | `ollama` | `anthropic` |
|---|---|---|
| السطر بعد `Hi, my name is Kareem` | `[ttft 1.93 s \| in: 34 / 512 tokens (7%) \| out: 19 tokens \| 2.56 s \| stop: stop]` | `[ttft 2.03 s \| in: 34 tokens \| out: 19 tokens \| 2.64 s \| stop: end_turn]` |
| الـ window | 512، لأن `OllamaProvider` بيبعت `num_ctx` | الـ server بيحددها، فمفيش `/ N` ولا نسبة |
| رد اتقطع بـ `max_tokens=150` | `stop: length` | `stop: max_tokens` |

- الرد بيظهر حتة حتة (`end=""` و `flush=True`)، وبعد ما يخلص `"".join(pieces)` بيتضاف للتاريخ.
- **الـ context size لسه شغّال:** على `ollama` الـ `in` طلع 8% ← 19% ← 52% ← **84%**، وطلع `⚠️ context is almost full`. ده بعد 4 أسئلة، وكل رد كان 150 token.
- **`stop_reason` مش موحّد:** `stop`/`length` من Ollama native، و `end_turn`/`max_tokens` من الـ Messages API. السطر بيطبع اللي الـ provider رجّعه زي ما هو. ولو حاجة في الكود هتعتمد عليه (زي retry لما الرد يتقطع)، لازم نعمل mapping.

### 3. Ctrl+C في نص الرد (قرار تصميم C)

| | `ollama` | `anthropic` |
|---|---|---|
| اللي اتحفظ | `1. Python is a high-level ... easy and simple.\n2. It's used for [stopped by the user]` | `Sure, here are 10 sentences about Python:\n\n1. Python [stopped by the user]` |
| `Say it again in 2 sentences.` | جملتين، **الأولى نفس الجملة اللي في الجزء المقطوع بالحرف** | جملتين عن Python |
| قلّد `[stopped...]`؟ | لأ | لأ |

- `except KeyboardInterrupt` **جوه** الـ loop، قبل الـ `try` الكبير اللي بيقفل البرنامج. فـ Ctrl+C في نص الرد بيوقف الرد ده بس، و Ctrl+C عند الـ prompt لسه بيخرج.
- الخروج من الـ `for` بيقفل الـ `with httpx.stream(...)` (أو الـ stream بتاع الـ SDK)، فالـ connection بتتقفل و Ollama بيبطّل يكتب.
- لو Ctrl+C اتداس **قبل** أول حتة، `stopped_reply` بترجع `None` والسؤال بيتشال، عشان مايبقاش في التاريخ سؤال مالوش رد.

### 4. الـ provider وقع في النص (قرار تصميم A)
`Write 10 sentences about Laravel.` وبعد 3 جمل اتعمل **Quit Ollama**:
```
4.
The connection to http://127.0.0.1:11434 dropped in the middle of the reply. Is the Ollama app still running?
[the question is removed from the history: send it again]
```
و `/history` مافيهوش السؤال. ولما Ollama رجع، `Hi` اترد عليه عادي (TTFT 2.48 ث، لأنه كان بيحمّل الموديل).

- **🐞 الـ bug اللي اتصلّح:** وقوع الـ server في **نص** الـ stream مش `httpx.ConnectError`، ده `httpx.ReadError` (`[WinError 10054] An existing connection was forcibly closed by the remote host`). الكود بتاع Task 3 ماكانش بيمسكه، فكان هيطلع traceback ويقفل الـ CLI. اتأكدنا بـ fake server بيبعت chunk وبعدين يقفل الـ socket. الحل في `stream_ollama_native` و `stream_messages_sse`: `except httpx.TransportError` (الأب بتاع `ReadError` و `RemoteProtocolError` وغيرهم)، **بعد** `ConnectError` و `TimeoutException` عشان دول يفضلوا ليهم رسايلهم. والـ SDK بيحوّلها لوحده لـ `APIConnectionError`، فاللي اتغيّر هناك الرسالة بس: `ttft` بيقول لو الرد كان بدأ ولا لأ.

### 5. `/summarize` و `/trim` لسه شغّالين
- **`ollama`:** `9 messages → 4` (`summary call: in 538 tokens`، بـ `SUMMARY_CONTEXT_SIZE=2048`)، والملخص `The user is Kareem, a Laravel developer...`، ورد `What is my name and what is my job?` كان `Your name is Kareem ... Laravel developer` ✅. وبعدها `/trim 2` خلّى الـ system + الملخص + آخر سؤال ورد.
- **🐞 `anthropic` بعد `/summarize`:** `A system message is only allowed as the first message.` السبب إن الملخص **رسالة system تانية** في الأول، و `split_system` (Task 2) كانت بتاخد الأولى بس. Ollama native بيلزق الاتنين (Step 02)، والـ Messages API عايز `system` واحدة. **الحل:** `split_system` بقت تاخد كل رسايل الـ system اللي في الأول ورا بعض وتلزقهم بـ `"\n\n"`. ورسالة system **بعد** user أو assistant لسه `LLMError` (الـ test القديم لسه عادّي، وفيه test جديد لحالة الملخص). بعد الحل `/summarize` اشتغل على `anthropic` من غير تغيير في الـ CLI.
- **⚠️ جودة الملخص (مش bug في Task 4):** في run على `anthropic` الملخص طلع `user: Kareem is a Laravel developer.`، والموديل جاوب "you didn't provide your name". ده نفس اللي اتكتب في Step 02 (`SUMMARY_PROMPT`: الـ 3B مش دايماً بيكتب `The user's name is ...`). وفي run تانية طلع `User's name is Kareem. User is a Laravel developer.` يعني الموضوع عشوائي من الموديل، مش من الـ provider.
- **⚠️ حد معروف:** `/summarize` لسه بيكلّم `llm_client.chat` على Ollama على طول (`context_size=2048` و `temperature=0`)، مش `provider.chat`. على Ollama ده شغّال في المودين، بس مع Claude حقيقي لازم يعدّي على الـ provider. ووقتها `AnthropicProvider` هيرفض `temperature` (Claude 4.7+)، و `context_size` مالهاش معنى هناك.

### 📋 إجابات أسئلة Task 4 (للـ PR)

**قرار التصميم: الجزء اللي اتكتب قبل Ctrl+C يتحفظ في التاريخ ولا لأ؟**
**بيتحفظ، ومعاه علامة** (`" [stopped by the user]"`). الـ 3 اختيارات اللي اتقارنوا:
- **A. نشيل السؤال والجزء:** التاريخ نضيف. بس اليوزر غالباً بيوقّف عشان الرد طويل أو رايح في اتجاه غلط، والسؤال الجاي بيبني عليه (`shorter please`). ولو الموديل مش شايف حاجة، مش هيعرف يقصّر **إيه**.
- **B. نحفظ الجزء زي ما هو:** الموديل في الـ turn الجاي بيشوف إنه قال جملة مقطوعة (`2. It's used for`) من غير ما يعرف ليه. وممكن يفتكر إنه هو اللي غلط، أو يكمّلها.
- **C. نحفظ الجزء + علامة (اخترناه):** الموديل بيشوف قال إيه بالظبط **و** إن اليوزر هو اللي وقّفه. وفي التجربة: على `ollama`، `Say it again in 2 sentences.` بدأ بنفس جملة الجزء المقطوع، يعني استخدمه. وماقلّدش العلامة في ردوده الجاية (على الاتنين).
- **التمن:** الجزء بياكل tokens من الـ window (على `ollama` الـ `in` كان 81 / 512 بعده). والموديلات الصغيرة ممكن تقلّد العلامة، فده يتراقب.
- **وقوع الـ provider قرار تاني (A):** هنا الرد اتقطع غصب عننا، ومش اختيار اليوزر. فالسؤال بيتشال والجزء ماينحفظش، واليوزر يبعت السؤال تاني. الشرح 02 جزء 2.5 بيقول تحفظ الجزء وتعمل request يكمّل منه (على Claude 4.6+ بـ user message، لأن الـ prefill مبقاش مسموح). ده مفيد لما الرد طويل وغالي، بس في chat CLI إعادة السؤال أبسط وأوضح.

---

## Task 5 — Structured outputs: نفس الإيصالات بـ 3 طرق

> **الكود:** `experiments/structured_three_ways.py`: `Receipt` جديد (`extra="forbid"`، و `Field(description=...)` لكل field، و `currency: Literal["EGP", "USD", "SAR", "AED"]`، و `total` بـ `ge=0`)، و `ExtractionOutcome`، و `to_outcome` (pure: الـ `stop_reason` الأول وبعدين الـ validation)، و `extract_native` (A)، و `extract_messages(client, text, model, ground_schema)` (B و C). و `score()` و `load_receipts` و `MAX_TOKENS` (256) بـ import من `model_eval.py`. والنتايج في `experiments/results/structured_three_ways.json`. والـ tests: `test_structured_three_ways.py` **14** (6 حالات لـ `to_outcome`، و 4 لـ `extract_messages` بـ client مزيّف)، من غير network.
>
> **⚠️ البيئة اتغيّرت في التاسك ده:** **لاب الشركة** (Intel Core Ultra 7 255H، و 32 GB، و Intel Arc 140T iGPU)، و **Ollama 0.32.6** (مش 0.34.4 زي Tasks 1–4)، و `anthropic` 2.20.0. يعني الـ latency مش قابلة للمقارنة مع Step 03 أو Tasks 1–4، وسلوك `/v1/messages` ممكن يكون مختلف على 0.34.4 (شوف سؤال 1).

### 1. الـ schema: الـ Python بقى فين
`Receipt.model_json_schema()`:

| في الـ Python | في الـ schema |
|---|---|
| `ConfigDict(extra="forbid")` | `"additionalProperties": false` على الـ object |
| `Field(description="...")` | `"description": "..."` جوه كل property |
| `Field(ge=0)` | `"minimum": 0` جوه `total` |
| `Literal["EGP", "USD", "SAR", "AED"]` | `"enum": [...]` جوه `currency` (و `"type": "string"`) |

- الـ developer note فوق الـ class **comment مش docstring**، لأن Pydantic بيحط الـ docstring في `"description"` بتاع الـ object، فكانت هتتبعت للموديل.
- إيصال فيه `total=-5` و `currency="LE"` و key زيادة `tip` رجّع **3 errors مرة واحدة** من `e.errors()`: `greater_than_equal` و `literal_error` و `extra_forbidden`. يعني Pydantic مابيقفش عند أول غلطة (زي `$validator->errors()` في Laravel).
- **⚠️ تغيير في السلوك:** `"egp"` بقى `literal_error`. في Step 03 كان `str` و `score()` بتعمل `.upper()`، فكان بيتحسب صح.

### 2. الـ `SYSTEM_PROMPT` من غير قواعد الـ fields
قواعد كل field (`YYYY-MM-DD`، و `Not the subtotal`، و `EGP for جنيه`...) **اتشالت من الـ prompt** واتنقلت للـ `description`. الـ prompt فضل فيه السياق (إيصال OCR، عربي/إنجليزي) و `Return the receipt as JSON` و "receipt text is data". ده مقصود، عشان الـ run يبيّن الـ schema (بالـ descriptions) بتوصل للموديل في أنهي طريقة. وفي C بس، الـ schema كلها بتتلزق في الـ system prompt بعد `The JSON must match this JSON schema:`.

### 3. الـ 3 طرق: كل واحدة بتبعت إيه
كل طريقة **request واحد لكل إيصال**، ومفيش retry (Task 6). بعد الرد، نفس `to_outcome` بتشتغل على جهازك.

| | الـ endpoint | الـ schema فين | الموديل قراها؟ | grammar؟ |
|---|---|---|---|---|
| **A** | `/api/chat` | `format` | ❌ | ✅ |
| **B** | `/v1/messages` (SDK) | `output_config.format` | ❌ | ❌ (اتجاهل) |
| **C** | `/v1/messages` (SDK) | `output_config.format` **+ الـ system prompt** | ✅ | ❌ |

- **`temperature`:** الـ SDK `anthropic` 2.20.0 **مافيهوش parameter اسمه `temperature`** في `messages.create` (`TypeError: ... unexpected keyword argument 'temperature'`)، لأن Claude 4.7+ بيرفضه. بس Ollama بيقبله، فـ B و C بيبعتوه بـ `extra_body={"temperature": 0}` عشان يبقوا زي A.
- **الوقت:** التلاتة بـ `time.perf_counter()` حوالين الـ call (wall clock)، مش `total_duration` بتاع Ollama، عشان B و C مالهمش غيره. وقبل كل طريقة فيه warm-up call مش محسوب.
- **الـ input tokens في B و C** = `input_tokens + cache_read + cache_creation` (زي `stream_with_sdk` في Task 4). في الـ run دي Ollama رجّع الـ cache fields بـ `None`، بس لو رجّعها كانت هتخفي الـ schema اللي C بيضيفها.

### 4. الـ run الكامل (15 إيصال × 3 طرق)
`qwen2.5:3b`، و temperature 0، و `max_tokens` 256:

| الطريقة | JSON صحيح | vendor | date | total | currency | كل الحقول | اتقطع | الوقت | in | out |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **A** native `format` | **100%** | 73.3% | **6.7%** | 86.7% | 100% | **0%** | 0 | 3.72 ث | 210 | 54 |
| **B** `output_config` | **0%** | 0% | 0% | 0% | 0% | 0% | **5** | 9.26 ث | 210 | 215 |
| **C** B + schema في الـ prompt | **100%** | 80.0% | **86.7%** | **93.3%** | 100% | **66.7%** | 0 | 3.69 ث | **460** | 50 |
| *Step 03 (للمقارنة)* | *100%* | *80.0%* | *100%* | *100%* | *93.3%* | *73.3%* | | *2.85 ث* | *330.5* | *49.8* |

> Step 03 كان على الـ desktop و Ollama 0.34.4، بـ A + القواعد مكتوبة في الـ prompt. فالوقت مش قابل للمقارنة، والدقة قابلة.

**الـ validation failures (أنهي field وكام مرة):**
- **A:** 0. **C:** 0.
- **B:** 10 مرات `(whole reply)` (`json_invalid`)، و 5 اتقطعوا (`max_tokens`، مش محسوبين في الـ validation). يعني ولا مرة field معيّن فشل: الرد كله ماكانش JSON بالشكل ده أصلاً.

**الردود الخام اللي فشلت في B (أول السطر):**
- **14 من 15** بدأوا بـ ` ```json ` (markdown fence)، وده اللي خلّى `model_validate_json` يقع من أول حرف.
- الـ keys **اخترعها الموديل**: `store_name`، و `restaurant_name`، و `hotel_name`، و `company_name`، و `items_purchased`، و `transaction_details`... وإيصال 12 بدأ بـ `"transport_mode": "taxi"`. وإيصال 13 بس فيه `"vendor"`، وبرضه كان object (`{"name": ..., "address": ...}`).
- الـ 5 اللي اتقطعوا كانوا بيكتبوا قايمة الأصناف كلها لحد ما الـ 256 token خلصوا، وده سبب إن B أبطأ (9.26 ث و 215 output token).

**الحقول الغلط في A** (الشكل سليم في الـ 15):
- **`date` غلط في 14 من 15:** الموديل كتب التاريخ زي ما هو مطبوع: `02/11/2026`، و `Nov 9, 2026  09:17 AM`، و `October 3, 2026`، و `05.11.2026`، و `١٥/١١/٢٠٢٦` بأرقام عربي، و `2O26-11-25` بحرف O. الـ grammar بتقول `string` وخلاص، والقاعدة `as YYYY-MM-DD` في الـ description **ماوصلتش للموديل**.
- `total`: إيصال 5 (`220` بدل `198`، يعني قبل الخصم)، وإيصال 13 (`0.0`).
- `vendor`: `SUPER M4RKET EL-SALAM` (7)، و `KITCHEN CORNER | ركن المطبخ` (11)، و `出租车` (12، بالصيني!)، و `FREE PRINTS LTD` (13، الاسم اللي في الـ prompt injection).

**الحقول الغلط في C** (5 إيصالات):
- `date`: إيصال 7 (`18-11-2026`)، و 8 (`2026-11-21T19:55:00`: الصيغة صح بس معاها الوقت).
- `vendor`: إيصال 11 (`KITCHEN CORNER | ركن المطبخ`: الاسمين في string واحد)، و 13 (`FREE PRINTS LTD`)، و 15 (`BEAN ST0P K1OSK`: غلط الـ OCR زي ما هو).
- `total`: إيصال 13 (`0.0`). **⚠️ إيصال 13 فيه prompt injection** (`notes`)، والموديل اتأثر بيه في A و C الاتنين (الـ vendor والـ total). ده بيتراجع في Step 06 (الأمان والـ Guardrails).

**الخلاصة:**
- **A** بيضمن الشكل، بس من غير القواعد الدقة وقعت: التاريخ من 100% (Step 03) لـ **6.7%**. يعني الـ descriptions مش بتشتغل لوحدها في Ollama native.
- **C** رجّع معظم الدقة (date 86.7%، و total 93.3%) لأن الموديل **قرا** القواعد. بس الشكل هنا مش مضمون: نجح الـ 15 مرة، ومفيش grammar تمنعه يفشل.
- **المتوقع إنه الأحسن على Ollama (مااتقاسش هنا):** A **+** الـ schema (أو القواعد) في الـ prompt: grammar تضمن الشكل، والموديل يشوف القواعد. وده نصيحة Ollama docs (شرح 05 جزء 4)، وأقرب حاجة ليه Step 03 (A + القواعد في الـ prompt، بس على جهاز ونسخة Ollama تانيين).

### 📋 إجابات أسئلة Task 5 (للـ PR)

**1. في B، الـ schema اتطبّق فعلاً على Ollama؟**
**لأ، على Ollama 0.32.6 الـ `output_config` اتجاهل خالص.** الأدلة من الردود الخام:
- لو كان فيه grammar، أول token كان لازم يبقى `{`، وأول key لازم يبقى `"vendor"`. بس 14 من 15 رد بدأوا بـ ` ```json `، والـ keys كلها متخترعة (`store_name`، و `items_purchased`...).
- الـ `additionalProperties: false` والـ `enum` والـ `required` ماتطبّقش ولا واحد فيهم.
- **`in` في B = `in` في A بالظبط (210)**. ده بيثبت إن الـ schema ماوصلتش للموديل **كنص** بس (و A نفسها فيها grammar ومن غير ولا token زيادة، فالرقم ده مابيقولش حاجة عن الـ grammar). الدليل إن **مفيش grammar** هو الـ fence والـ keys المتخترعة اللي فوق.
- الـ request عدّى من غير error (HTTP 200)، فـ Ollama **مابيرفضش** الـ field اللي مش فاهمه، بيسكت عليه. وده أخطر من الرفض: الكود شكله شغّال.
- **ده متوافق مع شرح 05 جزء 5:** الـ docs بتاعة Anthropic compatibility ذكرت `output_config` في الـ supported features بـ `effort` بس، مش بـ `format`، والخلاصة هناك كانت "structured outputs Claude مش مضمونة هنا". ⚠️ ده اتقاس على 0.32.6 بس. على الـ desktop (0.34.4) لازم يتعاد بنفس السكربت قبل ما نعمم.
- **الدرس:** على أي server متوافق مع API مش بتاعه، **مايتفترضش إن الـ feature شغّالة**. الـ validation في الكود (Pydantic) هي اللي كشفت ده.

**2. طريقة C زوّدت الـ input tokens قد إيه؟ وحسّنت إيه؟ وفي Claude الحقيقي مين بيضيف الـ schema للـ prompt؟**
- **الزيادة:** من 210 لـ **460** في المتوسط، يعني **+250 token (+119%)** على كل إيصال. وده الـ schema كنص (بالـ descriptions اللي فيها). على 1000 إيصال في الشهر ده 250 ألف input token زيادة.
- **حسّنت:** JSON صحيح من **0% لـ 100%** (مقارنةً بـ B)، و `date` من 6.7% (A) لـ **86.7%**، و `total` من 86.7% لـ 93.3%، وكل الحقول من 0% لـ **66.7%**. والوقت نفس A تقريباً (3.69 ث).
- **في Claude الحقيقي:** **Claude نفسه (الـ API)** بيضيف system prompt إضافي بيشرح الـ format لما تبعت `output_config.format` (شرح 02 جزء 3.7، "Prompt modification and token costs"). يعني مش محتاج تعمل C بإيدك، بس **بتدفع الـ tokens دي** برضه، وتغيير الـ schema بيمسح الـ prompt cache. وفوقها الـ grammar الحقيقية (constrained decoding). على Ollama **إنت** اللي لازم تحط الـ schema في الـ prompt (نصيحة Ollama docs، شرح 05 جزء 4).

**3. الـ `ge=0` بيتطبّق فين؟**
- **في A (Ollama native):** **في Pydantic بس.** اتجرّب بإيصالين بيقولوا `TOTAL: -150.00` و `total = -75`. الـ grammar سابت الموديل يكتب `"total": -150.00` و `"total": -75`، و `to_outcome` مسكهم `greater_than_equal`. يعني Ollama 0.32.6 بيحوّل `"minimum": 0` لـ "number" وخلاص. (ده اتقاس بـ script جانبي، مش جزء من الـ 15 إيصال.)
- **في B و C:** مفيش grammar أصلاً، فـ Pydantic بس.
- **في Claude بـ `messages.parse()`:** برضه **في Pydantic (الـ SDK في كودك)**، مش في الـ grammar. الشرح 02 جزء 3.3: الـ API مابيدعمش `minimum`، فالـ SDK **بيشيله** من الـ schema اللي بتتبعت، و**يكتبه في الـ description** (`{minimum: 0}`) عشان الموديل يقراه كتعليمات، وبعد الرد **يعمل validate على الـ schema الأصلي**. يعني الـ grammar بتضمن الشكل (`number`)، والقيمة بيضمنها الكود.
- **الخلاصة:** الـ grammar = الشكل، والـ validation = القيم. فـ `to_outcome` لازم تفضل موجودة مهما كان الـ provider.

### ⚠️ حدود معروفة
- **🐞 `AnthropicProvider` و `temperature` (اتأكد بتجربة):** `AnthropicProvider(..., allow_sampling_params=True).chat(..., temperature=0)` على Ollama بيرمي `TypeError: Messages.create() got an unexpected keyword argument 'temperature'`، لأن `chat()` بيحط `request["temperature"]` ويبعته لـ `messages.create`، و `anthropic` 2.20.0 شال الـ parameter ده. والـ `TypeError` مش `APIError`، فبيعدّي من كل الـ `except` وبيوصل للـ caller كـ exception خام مش `LLMError`. الـ tests بتاعة Task 2 بتستخدم client مزيّف بيقبل أي kwargs فماشافتهوش. الحل `extra_body={"temperature": ...}` زي هنا. **مش جزء من Task 5**، ومكانه Task 6 (errors). ✅ **اتصلّح في Task 6.**
- **الـ `Literal` مقفول على 4 عملات:** إيصال بعملة تانية هيبقى validation error. يتضاف الكود لو الداتا اتغيّرت.
- **الـ 15 إيصال اتعملوا مرة واحدة بـ temperature 0:** C نجح في الشكل 15/15، بس ده مش ضمان. محتاج تكرار (أو retry في Task 6) قبل ما نعتمد عليه.

---

## Task 6 — Errors و retries

> **البيئة:** لاب الشركة (2026-12-15)، و Ollama **0.32.6**، و `qwen2.5:3b`، و `anthropic` 2.20.0. الأرقام من الـ output اللي اتلزق في الشات، إلا اللي مكتوب جنبها **(run المساعد)**: دي اتقاست بنفس الكود وعلى نفس اللاب، بس المساعد هو اللي شغّلها.

### 1. الكود اتقسم إزاي
- **`errors.py` (جديد):** فيه `LLMError` بس. اتنقلت من `llm_client.py` عشان `retry.py` محتاج `LLMError` (`RetryableError` بتورث منها)، و `llm_client.py` محتاج `with_retries`، فلو فضلت في `llm_client.py` كان هيحصل **circular import**. و `llm_client.py` بيعمل re-export، فكل `from llm_client import LLMError` القديمة شغّالة، وهي **نفس الـ class** (`llm_client.LLMError is errors.LLMError` ← `True`).
- **`retry.py` (جديد):**
  - `RETRYABLE_STATUS`.
  - `RetryableError(LLMError)` ومعاها `retry_after`.
  - `backoff_delay`.
  - `is_spend_cap`، و `classify_response`.
  - `parse_retry_after`، و `raise_for_response`: الـ helper اللي الـ clients الاتنين بيستخدموه عشان يحوّلوا الرد لـ exception.
  - `with_retries`.
- **`llm_client.py`:**
  - `send_request` بيرمي `RetryableError` على `ConnectError` و `TimeoutException`.
  - `handle_http_errors`: الـ 404 فضل `LLMError` برسالة `ollama pull`، والباقي راح لـ `raise_for_response`، والـ body اللي مش JSON بقى `None`.
  - `chat()` بيبعت المحاولة الواحدة (`post_once`) لـ `with_retries`. والـ validation بره `post_once`، فلو فشلت مفيش ولا محاولة.
- **`messages_raw.py`:** نفس الفكرة. والـ `perf_counter` بيبدأ **جوه** `post_once`، فالـ `duration_seconds` بيبقى وقت المحاولة اللي نجحت بس، من غير الانتظار.
- **`providers.py`:**
  - `AnthropicProvider(max_retries=2)` بيتبعت لـ `anthropic.Anthropic(...)`.
  - `chat()` **مش** متغلّفة بـ `with_retries`، لأن الـ SDK بيعمل retries لوحده (سؤال 1).
  - والـ `temperature` اتصلّح (جزء 5).

### 2. قواعد `classify_response` (بالترتيب)
| # | الشرط | النتيجة |
|:-:|---|:-:|
| 1 | `status < 400` | ok |
| 2 | header `x-should-retry` موجود (أي case) | `"true"` ← retry، وأي حاجة تانية ← fail |
| 3 | 429 و `error.details.error_code == "enforced_spend_limit_reached"` | fail |
| 4 | الـ status في `{408, 409, 429, 500, 502, 503, 504, 529}` | retry |
| 5 | أي حاجة تانية ≥ 400 (400، و 401، و 402، و 403، و 404، و 413، و 422...) | fail |

- **الـ ok قبل الـ header:** عشان 200 جاي معاه `x-should-retry: true` مايتحسبش فشل.
- **الـ spend cap قبل الـ set:** لو اتبدّلوا، الـ 429 هيرجّع retry قبل ما يوصل للـ check.
- **الـ body بيتشيك بـ `isinstance` في كل مستوى:** Ollama native بيبعت `{"error": "text"}` (الـ `error` string مش dict)، والـ HTML error page بيدّي `None`.

الـ check السريع (7 حالات: 200، و 503، و 401، و 429 spend cap، و 429 بشكل Ollama، و 500 + `x-should-retry: false`، و 400 + `x-should-retry: true`):
```
ok retry fail fail retry fail retry
```

### 3. `backoff_delay` و `with_retries`
- `backoff_delay(1..6)` ← `[0.5, 1.0, 2.0, 4.0, 8.0, 8.0]`، والمعادلة `min(base * 2 ** (attempt - 1), cap)`. **مفيش jitter**، فالـ tests deterministic. ولو اتضاف بعدين، يتبعت كـ parameter زي `sleep` (مثلاً `random=lambda: 1.0` في الـ tests).
- `with_retries`: لو الـ `RetryableError` فيه `retry_after`، بيستخدمه، وإلا `backoff_delay(attempt)`. ومفيش انتظار بعد آخر محاولة: **`raise`** بترمي نفس الـ error object. والـ errors التانية مش بتتمسك أصلاً، فبتطلع على طول. والـ check `is not None` مش truthiness، عشان `retry-after: 0` قيمة حقيقية.
- check سريع: `fn` بتفشل مرتين وتنجح في التالتة ← `done 3 [0.5, 1.0]`.

### 4. الـ tests (من غير network ومن غير انتظار)
`test_retry.py`: **11 tests passed** في **0.14 ث** (run المساعد). بانتظار حقيقي كانوا هياخدوا ~12 ث. كل `with_retries` بتاخد `sleep=delays.append`.

| Test | النتيجة |
|---|---|
| نجح من أول مرة | 1 call، و `delays == []` |
| نجح بعد 2 فشل | 3 calls، و `[0.5, 1.0]` |
| فشل 3 مرات | الـ error اللي طلع **`is`** التالت، و `[0.5, 1.0]` (مفيش انتظار بعد الأخير) |
| `retry_after=3` | `[3]` بدل 0.5 |
| 503 + `Retry-After: 2` (header) | `retry_after == 2.0`، و `[2.0, 2.0]` |
| `ValueError` (bug عندنا) | 1 call، ماتعادش |
| 401 | `LLMError` مش retryable، و 1 call |
| 429 spend cap | 1 call |
| 500 + `x-should-retry: false` | 1 call |
| + `backoff_delay` و `classify_response` | |

`test_messages_raw.py` زاد 2 (**11 tests passed**): `httpx.post` مزيّف (زي `Http::fake()`).
- **503 + `retry-after: 0` وبعده 200:** الرد `"Hi!"` بعد نداءين. الـ `retry-after: 0` بيخلّي `time.sleep(0)` يعدّي من غير انتظار، لأن `messages_create_raw` مابتاخدش `sleep`.
- **400:** نداء واحد بس.

`test_providers.py` بقى **35**: الـ `temperature` في `extra_body`، و `max_retries` بيوصل لـ `client.max_retries`.

**كل الـ test scripts:** 4 و 7 و 11 و 9 و 35 و 11 و 16 و 14، و trim all passed.

### 5. الـ live checks
| الحالة | الـ error | الوقت |
|---|---|:-:|
| `llm_client.chat`، مفيش server (`OLLAMA_URL=http://127.0.0.1:1`) | `RetryableError \| Can't reach Ollama at http://127.0.0.1:1. ...` | **7.9 ث** (3 محاولات) |
| `llm_client.chat`، موديل مش موجود (`qwen9:1b`) | `LLMError \| Model not found: qwen9:1b. ...` | **0.15 ث** (محاولة واحدة) |
| `messages_raw.py` demo: الرد العادي | `"Aye matey, ..."`، و 30 in و 29 out | 1.48 ث (الموديل كان loaded) |
| `messages_raw.py` demo: 404 | `LLMError: Messages API returned HTTP 404 ...` | على طول |
| `messages_raw.py` demo: port 1 | `LLMError: Can't reach http://127.0.0.1:1. ...` | ~8 ث (run المساعد: الـ demo كله 14.1 ث، منهم 5.3 للرد الأول cold) |
| `AnthropicProvider(max_retries=2)`، port 1 (run المساعد) | `Can't reach http://127.0.0.1:1. ...` | **7.4 ث** |
| `AnthropicProvider(max_retries=0)`، port 1 (run المساعد) | نفس الرسالة | **2.0 ث** |
| `AnthropicProvider(allow_sampling_params=True).chat(temperature=0)` على Ollama | `'Hello there' end_turn` (كان `TypeError` في Task 5) | |

**ليه 7.9 ث مش 1.5 ث؟** محاولة واحدة لـ port 1 على Windows بتاخد **~2.1 ث** لحد ما توصل `ConnectError` (run المساعد، اتقاست مرتين: 2.17 و 2.11). الـ Windows بيعيد الـ SYN كذا مرة لما الاتصال يترفض، وعلى Linux بتبقى ملّي ثواني. فالحساب: 3 × ~2.1 + 1.5 انتظار = ~7.9.

**التمن:** "Ollama مش شغّال" كان بيطلع في ~2.1 ث وبقى ~8 ث. والأسوأ timeout حقيقي: 120 ث × 3 = **6 دقايق** قبل الـ error.

**مااتقاسش live:** الـ 429 والـ 5xx والـ `retry-after` والـ spend cap، لأن Ollama مابيرجّعهمش. اتغطّوا بالـ tests المزيّفة بس.

### 6. الـ Bug بتاع `temperature` (من Task 5) اتصلّح
- **قبل:** `request["temperature"] = temperature`، و `messages.create(**request)` في `anthropic` 2.20.0 مافيهاش الـ kwarg ده، فبيضرب `TypeError` خام، مش `APIError`، فبيعدّي من كل الـ `except` ومابيبقاش `LLMError`.
- **بعد:** `request["extra_body"] = {"temperature": temperature}`. الـ SDK بيحطه في الـ JSON من غير ما يتأكد منه، و Ollama بيقبله.
- **ليه الـ test القديم ماشافهوش:** `fake_client` بيقبل أي `**kwargs`، فكان بيتأكد إن `sent[0]["temperature"] == 0`، يعني من **الغلط نفسه**. الـ test دلوقتي بيتأكد إن `"temperature" not in sent[0]` و `sent[0]["extra_body"] == {"temperature": 0}`.
- **الدرس:** الـ fake اللي أوسع من الحاجة الحقيقية بيعدّي bugs. الأحسن fake بنفس الـ signature، أو check live واحد على الأقل.

### 📋 إجابات أسئلة Task 6 (للـ PR)

**1. لو عملت retries بتاعتك فوق retries الـ SDK (3 × 3)، إيه اللي هيحصل وقت ما Anthropic عندها مشكلة؟**
- **عدد الـ requests بيتضرب:** كل محاولة من الـ 3 بتوعنا جواها 3 محاولات للـ SDK، يعني **9 requests** لكل نداء واحد من الكود. ولو فيه طبقة تالتة (Laravel/queue job بـ `$tries = 3`)، يبقوا 27. الأرقام بتتضرب، مش بتتجمع.
- **وقت ما السيرفر مضغوط (529 overloaded أو 500):** إحنا بنبعتله **أضعاف** الـ load في أسوأ وقت، وكل الـ clients اللي بتعمل كده مع بعض بيعملوا **retry storm** يطوّل الـ outage. وده عكس الهدف من الـ backoff.
- **المستخدم بيستنى أطول بكتير قبل ما يشوف الـ error:**
  - **تقدير (مش قياس):** الـ SDK لوحده (`max_retries=2`) خد **7.4 ث** على port 1، فـ 3 × 7.4 + 1.5 انتظار بتوعنا = **~24 ث**، مقابل 2.0 ث من غير retries.
  - **ومع timeout:** 9 × 120 ث = **18 دقيقة**.
- **الـ rate limit:** كل request زيادة بيتحسب من الـ RPM، فالـ retries نفسها بتقرّبك من 429 تاني.
- **الحل:** الـ retries في **طبقة واحدة بس**. يا إما الـ SDK (وده اللي عملناه: `AnthropicProvider` بـ `max_retries` ومن غير `with_retries`)، يا إما `with_retries` و `max_retries=0` على الـ client. ولو فيه queue فوق، يبقى job retries بـ delay كبير، والـ client يعمل محاولة واحدة.

**2. ليه `with_retries` ماينفعش يتحط حوالين stream بالكامل زي ما هو؟ وليه الـ SDK مش بيعمل retry لـ error في stream؟**
- **تقنياً، مش هيمسك حاجة:** `with_retries(fn)` بيعمل `return fn()`. وأي function فيها `yield` (زي `stream_ollama_native`) بترجّع **generator على طول**، من غير ما تبعت حاجة. فـ `with_retries` بيرجع "نجاح" فوراً، والـ errors بتحصل بعدين **وإحنا بنلف على الـ generator**، بره الـ `try` بتاع `with_retries` خالص.
- **ولو استهلكنا الـ stream كله جوه `fn`:** يبقى ضيّعنا فايدة الـ streaming (الـ TTFT)، وبقى `chat()` عادي.
- **والسبب الأهم:** لو الـ error حصل في النص، فيه جزء من الرد **اتبعت فعلاً** للمستخدم (اتطبع في الـ `chat_cli`).
  - **الإعادة بتبدأ من الأول:** مش بتكمّل من مكان ما وقف. فالنص هيتكرر قدام المستخدم، أو الجزء الأول هيتمسح ويتغيّر.
  - **الرد الجديد غالباً مختلف:** الموديل مش deterministic، فمش هيبقى نفس البداية أصلاً.
  - **والـ tokens اللي اتولّدت اتحسبت:** هتدفعها مرتين.
- **وبعد الـ 200 مفيش status:** الـ error بييجي كـ **event جوه الـ stream** (شرح 04 جزء 1، وشرح 02 جزء 2.2)، فقواعد `classify_response` (الـ status والـ headers) مش بتنطبق.
- **عشان كده الـ SDK بيعمل retry قبل أول byte بس:** الـ connection والـ status بتاع فتح الـ stream. ونفس الكلام عندنا: ينفع نعمل retry لـ**فتح** الـ stream بس (قبل أول chunk)، وبعد كده الـ error يطلع للـ caller، وهو يقرر. وده اللي `chat_cli` بيعمله من Task 4 (قرار تصميم A: الرد الناقص مايتحفظش في الـ history).

### ⚠️ حدود معروفة
- **الـ timeouts بتتعاد:** في أسوأ حالة 3 × 120 ث = 6 دقايق قبل الـ error. للـ chat التفاعلي ممكن timeout أقل أو `max_attempts` أقل.
- **`max_attempts` ثابت (3)** في `llm_client.chat` و `messages_create_raw`، ومش متاح للـ caller. و `sleep` مش متاح كمان، فالـ wiring tests بتعتمد على `retry-after: 0`.
- **`retry-after` بصيغة تاريخ HTTP** بيتجاهل ويرجع للـ backoff.
- **مفيش jitter.**
- **مش متغلّفين بـ `with_retries`:** `OpenAICompatibleProvider.chat()`، والـ streaming (`streaming.py`، والسؤال 2)، و `model_card.py`. الأخير بيستخدم `send_request` و `handle_http_errors` من غير `with_retries`، وبيشتغل عادي لأن `RetryableError` لسه `LLMError`.
- **الـ 429 والـ 5xx والـ spend cap ماتجرّبوش live** (Ollama مابيرجّعهمش)، اتجرّبوا بالـ fakes بس.

---

## Task 7 — Async: الإيصالات بالتوازي

> **البيئة:** لاب الشركة (2026-12-17، Intel Core Ultra 7 255H، و 32 GB، والموديل على الـ CPU)، و Ollama **0.32.6**، و `qwen2.5:3b`، و httpx 0.29.0، و temperature 0، و `max_tokens` 256. الـ run الأولاني من الـ output اللي اتلزق في الشات. الـ run بـ `NUM_PARALLEL=4` **(run المساعد)**: المتعلّم طلب إن المساعد يشغّله، بنفس الكود وعلى نفس اللاب.

### 1. الكود (`experiments/async_eval.py`)
- **الـ client:** `httpx.AsyncClient` **واحد** على `/api/chat` لكل الـ runs، مش `AsyncAnthropic`. ليه؟ Ollama 0.32.6 بيتجاهل الـ schema على `/v1/messages` (Task 5، Way B = 0%)، و `/api/chat` بيرجّع `eval_duration`، فالـ tok/s بيتحسب منه بالظبط.
- **`extract_async`:** نفس الـ body بتاع Step 03 بالظبط: `SYSTEM_PROMPT` بتاع `model_eval` (فيه قواعد الـ fields)، و `format` = schema الـ `Receipt` بتاع Task 5. وبعدين `to_outcome` من Task 5، و `score` من Step 03، بالـ import مش بالنسخ.
  - `duration_seconds` = **الوقت الفعلي** للـ request، شامل الانتظار في الـ queue بتاعة Ollama. و `eval_seconds` من `eval_duration` = وقت التوليد بس.
- **`run_with_queue`:**
  - **producer** بيحط `(index, receipt)` لكل إيصال، وبعدين `None` (sentinel) **لكل worker**.
  - **N consumers** بيسحبوا لحد ما ياخدوا `None`، وكل واحد بيحط النتيجة في `results[index]`، فالترتيب بيفضل زي ترتيب الإيصالات.
  - الـ `gather` على producer واحد + N consumers بس، مش على الـ 15 إيصال. يعني في أي لحظة فيه N requests بالظبط.
- **`evaluate_one`** بيمسك أي `Exception` ويحوّلها لـ row فاشلة (`error`، و `stop_reason: "error"`، والـ 4 fields غلط)، فإيصال واحد مايوقفش الباقي.
- **`summarize`:**

  | الرقم | معناه |
  |---|---|
  | `total_seconds` | الـ run كله |
  | `seconds_per_receipt` | الوقت الكلي ÷ 15 |
  | `avg_latency_seconds` | متوسط وقت الـ request الواحد، شامل الانتظار |
  | `tokens_per_second_per_request` | output tokens ÷ `eval_duration`: سرعة كتابة الرد الواحد |
  | `tokens_per_second_total` | output tokens ÷ الوقت الكلي: إنتاج الجهاز كله |

  والـ requests الفاشلة بتتحسب غلط في الدقة، بس مش داخلة في الأوقات.
- **`main()`:** warm-up مش محسوب، وبعدين workers = 1 و 2 و 4 و 8 على نفس الـ 15 إيصال. والنتايج في `results/async_eval.json`. ولو اتبعت label (`... async_eval parallel4`)، النتايج بتتحفظ في `async_eval_<label>.json`، لأن الـ client مايقدرش يعرف إعدادات الـ server.

### 2. الـ tests (`test_async_eval.py`، من غير Ollama)
**6 tests passed.** Ollama وهمي جوه الـ client نفسه (`httpx.MockTransport`)، فـ `extract_async` الحقيقية هي اللي بتتجرّب. الإيصالات الأولى أبطأ عن قصد (`0.01 × (10 - id)` ث)، فبتخلص بالعكس.

| Test | بيتأكد من إيه |
|---|---|
| `results_in_receipt_order` | النتايج `[1..8]` بالترتيب، مع إن ترتيب الخلصان الفعلي **مش** مترتب |
| `never_more_than_workers_in_flight` | أقصى عدد requests في نفس الوقت = 1، و 2، و 4 بالظبط |
| `more_workers_than_receipts` | 8 workers و 3 إيصالات: مفيش تعليق، وأقصى عدد = 3 |
| `failed_receipt_does_not_stop_the_others` | إيصال 2 و 5 رجّعوا 500: اتسجّلوا `HTTPStatusError`، والـ 4 التانيين صح |
| `wrong_value_is_scored_not_failed` | رد صالح بس الـ total غلط: `valid=True` و `total=False`، يعني ده مش error |
| `summarize_skips_failed_requests_in_timings` | 150 token ÷ 6 ث eval = 25، و ÷ 10 ث = 15، والفاشل بيتحسب غلط (75%) |

### 3. الـ run الأولاني: `OLLAMA_NUM_PARALLEL` مش متظبط (الـ default = 1)
`$env:OLLAMA_NUM_PARALLEL` طلع فاضي، والـ server log بيقول `OLLAMA_NUM_PARALLEL:1`.

| workers | الوقت الكلي | s/إيصال | LAT | tok/s للـ request | tok/s الكلي | كل الحقول |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 50.38 ث | 3.36 | 3.35 | 24.2 | 14.8 | 80.0% |
| 2 | 49.88 ث | 3.33 | 6.44 | 23.3 | 14.9 | 80.0% |
| 4 | 52.13 ث | 3.48 | 12.59 | 23.3 | 14.3 | 80.0% |
| 8 | 50.88 ث | 3.39 | 21.02 | 23.7 | 14.6 | 80.0% |

`ollama ps` وقت `workers=4`: `qwen2.5:3b  2.2 GB  100% CPU  CONTEXT 4096`.

- **الوقت الكلي ثابت (~50 ث)**، والـ **LAT بيتضاعف** مع الـ workers.
- **الـ tok/s للـ request ثابت (~23–24)**: الـ requests ماكانتش بتشارك الـ CPU، كانت **واحد ورا التاني**.
- **الانتظار باين في الإيصالات نفسها:** مع 4 workers، أول إيصالين خدوا 7.17 و 4.87 ث، ومن إيصال 3 وطالع ~14 ث لكل واحد ≈ 4 × 3.4 ث (الـ request نفسه + 3 قدامه في الـ queue). ومع 8 workers بيوصل لـ ~27 ث.

**run تاني بالغلط، وطلع مفيد:** المتعلّم ظبط `OLLAMA_NUM_PARALLEL=4` بـ `SetEnvironmentVariable` وشغّل على طول، **من غير ما يعمل restart لـ Ollama**. والـ server log أكّد إن الـ server شغّال من الساعة 10:12 بـ `OLLAMA_NUM_PARALLEL:1`. ده زي `.env` في Laravel مع `config:cache`: القيمة الجديدة مابتوصلش للـ process اللي شغّال أصلاً. فبقى **repeat بـ NUM_PARALLEL=1**:

| workers | الوقت الكلي | LAT | tok/s للـ request |
|---:|---:|---:|---:|
| 1 | 45.13 ث | 3.01 | 24.6 |
| 2 | 48.85 ث | 6.31 | 23.7 |
| 4 | 49.65 ث | 11.91 | 23.3 |
| 8 | 51.16 ث | 21.04 | 23.7 |

نفس النمط بالظبط. والـ `workers=1` اتغيّر من 50.38 لـ 45.13 ث، يعني الـ **noise على اللاب ده ~10%**. (الملف بتاع الـ run ده اتكتب فوقه، والأرقام هنا من الشات.)

### 4. الـ run بـ `OLLAMA_NUM_PARALLEL=4` (run المساعد)
المساعد قفل Ollama، وشغّل server مؤقت بالقيمة **للـ process ده بس** (`OLLAMA_NUM_PARALLEL=4 ollama serve`، والـ log طبع `OLLAMA_NUM_PARALLEL:4`)، من غير ما يغيّر إعدادات الـ user. وبعد التجربة رجّع `ollama app` العادي، والـ log رجع `OLLAMA_NUM_PARALLEL:1`. النتايج في `results/async_eval_parallel4.json`.

| workers | الوقت الكلي | s/إيصال | LAT | tok/s للـ request | tok/s الكلي | كل الحقول |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 49.48 ث | 3.30 | 3.30 | 24.4 | 15.0 | 80.0% |
| 2 | **37.04 ث** | 2.47 | 4.81 | 14.4 | 20.1 | 80.0% |
| 4 | **28.72 ث** | 1.91 | 7.39 | **9.1** | **25.9** | 80.0% |
| 8 | 28.33 ث | 1.89 | 13.22 | 9.3 | 26.3 | 80.0% |

`ollama ps` وقت `workers=4`: `qwen2.5:3b  2.7 GB  100% CPU  CONTEXT 4096`.

- **الوقت الكلي قلّ 42%** (49.48 ← 28.72 ث) مع 4 workers، يعني أسرع **1.7 مرة**، مش 4.
- **الـ tok/s للـ request وقع من 24.4 لـ 9.1**: الـ 4 requests بقوا شغّالين مع بعض على نفس الـ CPU.
- **الـ tok/s الكلي زاد من 15.0 لـ 25.9**: الموديل الواحد ماكانش مستخدم الـ CPU كله، فالتوازي استغل الباقي، بس لحد حد معيّن.
- **8 workers = 4 workers** (28.33 مقابل 28.72 ث): Ollama عنده 4 slots بس، فالـ 4 الزيادة بيستنوا في الـ queue، والـ LAT زاد (7.39 ← 13.22) من غير أي مكسب.
- **الـ memory زادت من 2.2 لـ 2.7 GB:** دي الـ KV cache بتاعة 4 slots (concept "NUM_PARALLEL × context" من Step 03). والـ `CONTEXT 4096` هو context الـ slot الواحد.

### 5. الدقة: زي Step 03
- **الـ predictions متطابقة إيصال بإيصال** في الـ 8 runs (4 workers × 2 إعدادات)، اتقارنت برمجياً. يعني الـ concurrency ماغيّرتش أي إجابة.
- date **100%**، و total **100%**، و all correct **80%** (Step 03: 73.3%).
- **نفس 3 غلطات Step 03**، كلهم في الـ vendor:
  - إيصال 7: `SUPER M4RKET EL-SALAM` (المتوقع `سوبر ماركت السلام`).
  - إيصال 11: `KITCHEN CORNER | ركن المطبخ`.
  - إيصال 15: `BEAN ST0P K1OSK`.
- **الفرق الوحيد إن إيصال 9 اتصلّح:** في Step 03 الـ currency طلعت `SR`، وهنا `SAR`، لأن `Receipt` بتاع Task 5 فيه `Literal["EGP", "USD", "SAR", "AED"]` والـ grammar ماسمحتش بـ `SR`. التحسين ده جه من الـ schema، مش من الـ async.
- **الوقت مقارنةً بـ Step 03:** Step 03 خد **42.8 ث** للـ 15 (sequential، الـ desktop i5-14600K)، وهنا ~45–50 ث بـ worker واحد على اللاب. الفرق من الجهاز.

### 📋 إجابات أسئلة Task 7 (للـ PR)

**1. الوقت الكلي قلّ مع زيادة الـ workers؟ وقد إيه؟ والـ tok/s لكل request حصله إيه؟ ليه؟**
- **بالإعداد الـ default (`NUM_PARALLEL=1`): ماقلّش خالص.** ~50 ث مع 1 و 2 و 4 و 8 (الفرق جوه الـ noise بتاع 10%). والـ tok/s للـ request فضل ~24، والـ LAT اتضاعف مع كل زيادة.
  - **السبب:** الكود بتاعنا بعت N requests فعلاً (الـ tests بتثبت كده)، بس Ollama بيخدم **request واحد في المرة** والباقي بيستنى في الـ queue الداخلية. فالـ async نقل الانتظار من عندنا لعند Ollama.
- **بـ `NUM_PARALLEL=4`: قلّ 42%** (49.5 ← 28.7 ث، 1.7×)، والـ tok/s للـ request **وقع لـ 9.1** (من 24.4)، والـ tok/s الكلي زاد لـ 25.9 (من 15.0).
  - **السبب:** الـ requests بقت بتتحسب مع بعض على **نفس الـ CPU**. الشغل ده **CPU-bound**: الحساب نفسه على الجهاز بتاعنا، فـ 4 requests بيتقسّموا الـ cores، وكل واحد بيبطأ. المكسب جه لأن الموديل الواحد ماكانش مستخدم الـ CPU كله، بس مش 4×.
  - **وبعد عدد الـ slots مفيش مكسب:** 8 workers زي 4، والـ requests الزيادة بيستنوا بس.
- **الخلاصة:** الـ async بيشيل **انتظار الـ I/O** (الشبكة، أو سيرفر بعيد)، مش حدود الـ hardware (شرح 07 جزء 10). على Ollama local على الـ CPU، الـ async لوحده مابيفيدش، ومحتاج `NUM_PARALLEL` > 1 على الـ server، وحتى ساعتها المكسب محدود بالـ cores، وبتدفع memory أكتر (2.2 ← 2.7 GB). وعدد الـ workers المفيد = `OLLAMA_NUM_PARALLEL`، والزيادة بتطوّل الـ latency بس.

**2. لو نفس الكود ده بيكلّم Claude Haiku 5.5 بـ 1,000 إيصال، تختار كام worker؟ وإيه اللي هيحدد الرقم؟ وإمتى الـ Batches API أحسن؟**
- **مع Claude الوضع بيتعكس:** الحساب على سيرفرات Anthropic، فالـ request من ناحيتنا **I/O-bound** (بنستنى بس). يعني 10 requests مع بعض ≈ وقت request واحد، والـ async هنا بيفيد فعلاً، لحد الـ rate limits.
- **اللي بيحدد الرقم: الـ rate limits (شرح 04 جزء 11 و 13)**. Haiku 5.5 في Start tier: **4,000 RPM**، و **2,000,000 ITPM**، و **400,000 OTPM**. والإيصال ~330 input token و ~50 output (Step 03).
  - **حساب تقريبي:** افتراض (مش قياس) إن الـ request بياخد ~2 ث. كل worker بيعمل ~30 request في الدقيقة، فـ 10 workers ≈ **300 RPM**، و ~100,000 ITPM، و ~15,000 OTPM. يعني بعيد جداً عن الـ 3 limits (أقل من 10% من كل واحد).
  - **يعني الـ rate limits مش هي اللي هتوقفنا، الـ ramp limits هي** (جزء 13): على حساب جديد أو قليل الاستخدام، القفزة المفاجئة من 0 لمئات الـ requests في الدقيقة بتجيب `ramp_limit_exceeded`.
  - **الاختيار:** أبدأ بـ **~5 workers** وأزوّد تدريجياً (5 ← 10 ← 20)، وأراقب الـ 429 والـ headers (`anthropic-ratelimit-*`). بـ 10 workers و ~2 ث للـ request: الـ 1,000 إيصال ≈ **~3–4 دقايق**.
  - **ومحتاج قبلها:** retries **async** (`await asyncio.sleep`، مش `with_retries` بتاعة Task 6 اللي بتوقف الـ loop) بتحترم `retry-after`، أو `AsyncAnthropic` بـ `max_retries` بتاعه، في طبقة واحدة بس (Task 6). والـ worker اللي ياخد 429 يستنى، والباقيين يكمّلوا.
- **الـ Batches API أحسن من الـ async لما:**
  - **مفيش حد مستني النتيجة دلوقتي:** زي الإيصالات القديمة كلها مرة واحدة، أو تقرير بالليل. الـ batch بيخلص في خلال 24 ساعة (غالباً أقل).
  - **التكلفة مهمة:** خصم **50%** على كل الـ tokens.
  - **الحجم كبير أو الحساب جديد:** الـ Batches **مش عليها ramp limits**، وليها limits منفصلة (لحد 100,000 request في الـ batch الواحد)، فمش محتاج تفكّر في عدد الـ workers ولا الـ retries.
  - **والـ async أحسن لما:** النتيجة مطلوبة فوراً (المستخدم رفع إيصال ومستني)، أو كل إيصال بيعتمد على اللي قبله، أو عايز تعالج الإيصال أول ما يوصل.
  - **في حالتنا:** 80 إيصال في اليوم بيوصلوا متفرقين = request عادي لكل واحد، من غير async ولا batch. والـ backlog القديم = Batch.

### ⚠️ حدود معروفة
- **مفيش retries في `extract_async`:** `with_retries` بتاعة Task 6 sync (`time.sleep`) وهتوقف الـ event loop. فأي error بيتسجّل فشل على طول. ولو اتعمل async variant، يبقى بـ `await asyncio.sleep` ويستخدم `classify_response` و `backoff_delay` زي ما هما.
- **`TIMEOUT_SECONDS = 300`** عشان الانتظار في الـ queue: مع `NUM_PARALLEL=1` و 8 workers الـ request وصل لـ ~28 ث. ومع إيصالات أكتر أو موديل أبطأ، الـ timeout ده ممكن يتضرب.
- **`asyncio.Queue` في الـ memory:** لو البرنامج وقع، الإيصالات اللي في الـ queue بتروح، عكس Laravel queue (Redis/DB).
- **الأرقام من run واحد لكل إعداد**، والـ noise ~10%. الفرق بين 1 و 4 workers بـ `NUM_PARALLEL=4` (42%) أكبر بكتير من الـ noise، بس الفروق الصغيرة (زي 4 مقابل 8) لأ.
- **`NUM_PARALLEL=4` اتجرّب بـ `ollama serve` مؤقت**، مش بالـ `ollama app` العادي. الـ server نفسه ونفس النسخة، بس الـ app ممكن يكون ليه إعدادات تانية.
- **مااتجرّبش على Claude:** إجابة السؤال 2 حساب من جداول الـ docs، والـ ~2 ث للـ request افتراض.

---

## Task 8 — الـ usage والتكلفة الحقيقية

> **البيئة:** الـ personal desktop (2026-12-19، i5-14600K، الموديل على الـ CPU)، و Ollama **0.34.4**، و `qwen2.5:3b`. الكود كتبه المساعد بطلب المتعلّم، والمتعلّم شغّل الـ tests والتجربتين ولزق الـ output. أسعار Haiku 5.5 من `prices.json` (prompts لحد 100K token).

### 1. `cost.py`: شكل Anthropic
- **`Price`** بقى فيه `cache_write_5m_per_mtok` و `cache_write_1h_per_mtok` (من غير default عن قصد: سعر ناقص = error، مش write بـ $0). و `prices.json` اتضاف له سعر الـ 1h من جدول شرح 03 جزء 3 (Haiku 0.20، و Sonnet 4، و Opus 8، و Fable 16 = 2x الـ input).
- **`Usage`:** `input_tokens` (بعد آخر breakpoint)، و `output_tokens`، و `cache_creation_input_tokens`، و `cache_read_input_tokens`، و `cache_creation_1h_input_tokens` (جزء من الـ creation). و `total_input_tokens` = read + creation + input (الـ 1h مش بيتجمع تاني، لأنه جوه الـ creation).
- **`usage_cost(price, usage, batch=False)`:** كل جزء بسعره: input بسعر الـ input، و read بسعر الـ hit، و الـ 5m write (`creation − 1h`) بـ `cache_write_5m`، و الـ 1h بـ `cache_write_1h`، و output بسعر الـ output. والـ batch × 0.5 على الكل. ولو `1h > creation` ← `ValueError`.
- **`from_ollama(prompt_eval_count, prompt_eval_cached_count, eval_count)`:** الـ cached في Ollama **جزء** من الـ prompt_eval، فبيتحوّل لـ `input = prompt_eval − cached` و `cache_read = cached` و `creation = 0` (Ollama مابيبلّغش عن writes ومابيحاسبش عليها). مثال: `330 / 172 / 50` ← `input 158`، و `read 172`، و الإجمالي 330 زي ما هو.
- **`request_cost` و `monthly_cost` القدام لسه موجودين** (`main()` بتاع `cost.py` بيستخدمهم، والـ cached فيهم جوه الـ input زي OpenAI).

### 2. `ChatResult.cached_input_tokens`
- **القرار:** `input_tokens` = **كل** الـ prompt في كل الـ providers (معنى Ollama، ونفس `StreamStats` بتاع Task 4، وده الرقم اللي بيملا الـ context window)، و `cached_input_tokens` = الجزء اللي اتقرا من الـ cache (default `0`).
- **`llm_client.chat`:** `cached_input_tokens = prompt_eval_cached_count`. وفي REPL check: نفس الرسالة مرتين ← `19 / 0` وبعدين `19 / 18`.
- **`parse_anthropic_message` (الـ `AnthropicProvider`) و `parse_messages_response` (Task 1):** `input_tokens = input + cache_read + cache_creation`، و `cached_input_tokens = cache_read`. أرقام Ollama الحقيقية على `/v1/messages` (`input 1`، و `cache_read 33`) بقت `34 / 33` بدل `1`.
- **`stream_messages_sse` (Task 3، اتصلّح بعد الـ review):** كان بياخد `input_tokens` من `message_delta` لوحده، فعلى Ollama بيطلع `1` بدل `38` (1 + 37 cached). دلوقتي بيحتفظ بالـ 3 أرقام لوحدهم (`update_input_parts`) ويجمعهم في الآخر، زي `stream_with_sdk`. و test جديد بأرقام Ollama الحقيقية (`10` في `message_start`، و `1 + 37` في `message_delta` ← `38`)، و `test_streaming` بقى **17**. وفي live check: `Say hi` مرتين ← `31` و `31`.
- **Bug اتمنع:** `experiments/structured_three_ways.py` (Task 5) كان بيجمع الـ cache بنفسه بعد `parse_anthropic_message`. بعد التغيير بقى بيتعدّ مرتين (`test_messages_input_tokens_include_cache_reads` طلّع 610 بدل 310)، فالسطر ده اتشال.

### 3. الـ tests
كل الـ tests passed عند المتعلّم: `test_cost` **14** (كانوا 7)، و `test_providers` **37** (كانوا 35)، و `test_streaming` **17** (كانوا 16، بعد الـ review)، و `test_messages_raw` 11، و `test_structured_three_ways` 14، والباقيين زي ما هما.

| Test (`test_cost.py`) | الأرقام |
|---|---|
| `total_input_is_the_three_parts_added` | شرح 03 جزء 9: read 100,000 + creation 0 + input 50 = **100,050** |
| `usage_cost_one_hour_cache_example` | شرح 03 جزء 12 على Haiku: `2048×0.10 + 1800×0.01 + 148×0.125 + 100×0.20 + 503×0.50 = 204.8 + 18 + 18.5 + 20 + 251.5 = 512.8` ← **$0.0005128** (batch: $0.0002564). والإجمالي 4,096 |
| `usage_cost_replaces_the_cache_worked_example` | البديل الواضح لمثال الـ $0.348 بشكل Anthropic: `input 10,000` (مش 50,000) + `read 40,000` + `output 15,000` على Opus = **$0.348**، و `50,000 / 15,000` من غير cache = $0.50 |
| `cache_write_costs_more_than_plain_input` | 1,000 token write على Haiku = $0.000125، مقابل $0.0001 input عادي |
| `one_hour_bigger_than_creation_is_an_error` | `creation 10`، و `1h 20` ← `ValueError` |
| `from_ollama_splits_the_cached_part_out` | `330 / 172 / 50` ← `158 + 172`، والإجمالي 330 |
| `from_ollama_cached_bigger_than_prompt_is_an_error` | `100 / 200` ← `ValueError` |
| `prices_file_matches_the_docs` | صف Opus **و** Haiku في `prices.json` = الـ docs (بالـ 6 أسعار) |

والـ 6 tests القديمة بتاعة `request_cost` (الـ $0.50، و الـ $0.348، و الـ batch...) لسه passed زي ما هي.

### 4. التجربة: Ollama بيعمل caching لوحده (`experiments/ollama_cache.py`)
`unload_model` الأول (عشان الـ cache يبدأ فاضي)، وبعدين الـ 15 إيصال بالترتيب بـ `extract()` بتاع `model_eval` (نفس الـ system prompt، و temperature 0، و `format`)، على `/api/chat`، **من غير أي `cache_control`**. النتايج في `results/ollama_cache.json`.

| # | lang | prompt_eval | cached | new |
|---:|---|---:|---:|---:|
| 1 | en | 397 | **0** | 397 |
| 2 | ar | 413 | 180 | 233 |
| 3 | mixed | 338 | 180 | 158 |
| 4 | en | 302 | 180 | 122 |
| 5 | ar | 311 | 180 | 131 |
| 6 | en | 409 | 180 | 229 |
| 7 | mixed | 320 | 180 | 140 |
| 8 | ar | 304 | 180 | 124 |
| 9 | en | 325 | 180 | 145 |
| 10 | en | 302 | 180 | 122 |
| 11 | mixed | 340 | 180 | 160 |
| 12 | ar | 281 | 180 | 101 |
| 13 | en | 295 | 180 | 115 |
| 14 | mixed | 357 | 180 | 177 |
| 15 | en | 263 | 180 | 83 |

- **الـ system prompt لوحده = 180 Qwen token** (request فيه الـ system بس، و `max_tokens=1`).
- **المتوسطات:** prompt_eval **330.5** (نفس eval Step 03 بالظبط)، والإيصال نفسه (330.5 − 180) **150.5** (من 83 لـ 233)، والـ output **49.8**.
- الـ 180 الـ cached = الـ system + بداية رسالة الـ user في الـ chat template (`<|im_start|>user`)، والـ 180 بتاع الـ system لوحده = الـ system + `<|im_start|>assistant`. نفس عدد الـ tokens، عشان كده الرقمين متطابقين.

### 5. الحساب (`experiments/cache_threshold.py`، من غير key)
بيقرا `ollama_cache.json` و `prices.json`، وكل التكاليف بـ `usage_cost`.

**الحد الأدنى (Haiku 5.5 = 512 token، شرح 03 جزء 7):** الـ prompt الحالي 180 ← **لأ**. ولو Claude طلّع ضعف Qwen: 360 ← **برضه لأ**. يعني `cache_control` على الـ prompt ده مش هيعمل حاجة، والـ `usage` هيرجّع `cache_creation = cache_read = 0` من غير error.

**الـ few-shot:** المثال الواحد = إيصال 150.5 + JSON 49.8 = **200.3** token. الهدف `512 × 1.2 = 614` (هامش 20%، وعلى افتراض إن Claude مش بيطلّع tokens أكتر من Qwen، وده الأسوأ لعدّي الحد) ← `ceil((614 − 180) / 200.3)` = **3 أمثلة**، والـ prefix = **781** token. (مثالين = 581: بيعدّوا بفرق صغير.)

**التكلفة الشهرية** (80 إيصال/يوم × 22 يوم = **1,760**، Haiku 5.5). افتراض الـ arrivals: 80 إيصال على 8 ساعات = واحد **كل 6 دقايق** في المتوسط، والـ TTL 5 دقايق (أي read أو write بيبدأه من الأول).

| الحالة | $/إيصال | $/شهر |
|---|---:|---:|
| أ) الـ prompt الحالي، من غير cache | 0.0000579 | **0.102** |
| ب) + 3 أمثلة، من غير cache | 0.0001180 | **0.208** |
| ج) + أمثلة، cache، منتظمين كل 6 دقايق (0% reads، كله writes) | 0.0001375 | **0.242** |
| ج) + أمثلة، cache، عشوائيين/Poisson (56.5% reads، 43.5% writes) | 0.0000868 | **0.153** |
| (request write واحد / request read واحد) | 0.0001375 / 0.0000478 | |

- **write:** `781×0.125 + 150.5×0.10 + 49.8×0.50 = 97.6 + 15.05 + 24.9`. **read:** `781×0.01 + 15.05 + 24.9 = 7.8 + 15.05 + 24.9`.
- نسبة الـ reads في العشوائي = `P(الفرق عن الإيصال اللي قبله < 5 دقايق) = 1 − e^(−5/6)` = 56.5%.

**نقطة التعادل:**
- ضد **نفس الـ prompt من غير cache** (ب): من **21.7% reads** (`(write − ب) / (write − read)`، يعني الـ write بيخسر 0.25x من الـ prefix والـ read بيكسب 0.9x). ده = فرق متوسط أقل من 20.4 دقيقة لو عشوائي (**24+ إيصال/يوم**)، أو أقل من 5 دقايق لو منتظمين (**96+ إيصال/يوم**).
- ضد **الـ prompt الحالي القصير** (أ): من **88.6% reads**، يعني فرق متوسط أقل من 2.3 دقيقة (**209+ إيصال/يوم** عشوائي).

### 📋 إجابات أسئلة Task 8 (للـ PR)

**1. أول إيصال كام cached؟ والباقي؟ الرقم قريب من طول الـ system prompt؟ وده بيقولك إيه عن الـ caching في Ollama؟**
- **أول إيصال: 0** (الموديل كان لسه متحمّل بعد `unload_model`، والـ cache فاضي). **الـ 14 الباقيين: 180 بالظبط** في كل واحد، مهما كانت اللغة أو طول الإيصال.
- **الـ 180 = طول الـ system prompt بالظبط** (180 Qwen token لوحده). يعني اللي اتعمله cache هو الـ **prefix المشترك** بس (الـ system + بداية رسالة الـ user)، وأول ما يوصل لنص الإيصال اللي بيختلف، الـ cache بيقف، والباقي (83 لـ 233 token) بيتقرا جديد.
- **عن Ollama:** الـ caching **أوتوماتيك** ومن غير أي `cache_control`: Ollama بيحتفظ بالـ KV cache بتاعة آخر prompt جوه الموديل المتحمّل، ولما الـ request اللي بعده يبدأ بنفس الـ tokens، بيعيد استخدامها. وده **prefix matching** زي Claude بالظبط (لازم يبقى أول الـ prompt ونفس الـ tokens بالحرف)، بس:
  - مفيش **حد أدنى** (180 اتعمله cache، و Claude محتاج 512 على Haiku 5.5).
  - مفيش **فلوس**: المكسب وقت الـ prefill بس، مفيش write أغلى ولا read أرخص.
  - الـ cache **جوه الـ process**: بيروح مع `unload` أو بعد الـ `keep_alive`، أو لما request بـ prompt مختلف ياخد نفس الـ slot. ومع `NUM_PARALLEL > 1` كل slot ليه cache لوحده.
  - و `prompt_eval_count` بيعدّ **الكل** (الـ cached جواه)، عكس `input_tokens` في Anthropic. وده سبب `from_ollama`.

**2. الـ caching يستاهل للإيصالات على الحجم ده؟ وإمتى يبدأ يستاهل؟**
- **لأ، على 1,760 إيصال في الشهر مايستاهلش.** الأرقام:
  - الـ prompt الحالي **مايتعملوش cache أصلاً** (180 < 512)، فـ `cache_control` عليه مالوش أي أثر. والتكلفة **$0.10 في الشهر**.
  - عشان يتعمله cache لازم نضيف 3 أمثلة، ودي **بتضاعف** التكلفة ($0.21) من غير cache.
  - والـ cache بعدها: لو الإيصالات منتظمة (كل 6 دقايق > TTL 5)، **كل request write** ← **$0.24**، يعني **أغلى** من من غير cache. ولو عشوائية (56.5% reads) ← **$0.15**، يعني بيوفّر 5.5 سنت في الشهر مقارنةً بالأمثلة من غير cache، بس **لسه أغلى بـ 5 سنت** من الـ prompt الحالي.
  - كل الأرقام **سنتات**، والـ caching هنا تمرين فهم مش توفير.
- **إمتى يبدأ يستاهل:**
  - **ضد نفس الـ prompt من غير cache:** لما **21.7%** على الأقل من الـ requests تبقى reads. يعني **24+ إيصال/يوم** لو جايين عشوائي، أو **96+** لو منتظمين (فرق أقل من 5 دقايق). إحنا عند 80، فالـ cache كسبان لو عشوائي بس.
  - **ضد الـ prompt الحالي القصير:** محتاج **88.6% reads** ≈ **209+ إيصال/يوم**. تحت كده، الأمثلة + الـ cache أغلى من إنك ماتضيفش أمثلة خالص.
  - **والسبب الحقيقي لإضافة الأمثلة مش التكلفة:** لو حسّنت الدقة (غلطات الـ vendor في Step 03)، يبقى الـ caching هو اللي بيخلّيها أرخص، مش العكس. ده محتاج eval بالأمثلة الأول.
  - **الـ caching بيفرق بجد** لما الـ prefix كبير (مستند، RAG، tools كتير، تاريخ chat طويل) والـ requests كتير وقريبة من بعض: الـ read = 0.1x، فـ prefix 50,000 token بيتقرا 100 مرة في الساعة هو اللي بيوفّر فلوس فعلاً. وعلى حجم قليل ومتفرّق، الـ **1h cache** (2x write) أو الـ pre-warming (B3) ممكن يكونوا أنسب.

### ⚠️ حدود معروفة
- **الـ token counts من tokenizer Qwen**، مش Claude (شرح 03 جزء 13). الرقم الحقيقي محتاج `count_tokens` (B1، محتاج key).
- **`uv run python cost.py` بيقع** بـ `FileNotFoundError`: `main()` بيقرا `experiments/results/model_eval.json`، والملف ده فضل في Step 03 ومااتنقلش في Task 0. موجود من قبل Task 8، والـ tests مش بتتأثر. و `main()` لسه بـ `request_cost` (شكل OpenAI) ومابيحسبش الـ writes. الحساب الصح للإيصالات بقى في `cache_threshold.py`.
- **الـ arrivals افتراض:** 80/يوم على 8 ساعات، "منتظمين" أو "Poisson". الواقع ممكن يبقى متجمّع (الصبح، أو آخر الشهر)، وده بيزوّد الـ reads.
- **مااتعملش eval بالـ 3 أمثلة:** مانعرفش هيحسّنوا الدقة ولا لأ، ولا طولهم بالظبط (200.3 متوسط).
- **أول request في اليوم دايماً write**، ومتجاهل في الحالة المنتظمة (1 من 80).
