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
