# Step 05 — Prompt Engineering + الأمان والـ Guardrails

> **Branch المواد:** `step/05-prompting-and-guardrails` · **Branch شغلك:** `work/05-prompting-and-guardrails` · **المدة المتوقعة:** أسبوع لأسبوع ونص

## 🧱 المشروع اللي بيكبر: مساعد المصاريف

من الخطوة دي، كل التاسكات بتتبني على مشروع واحد هيكمّل معاك لحد الـ Capstone.

**المشروع:** مساعد لنظام مصاريف الموظفين. الموظف بيرفع إيصال، والمساعد بيطلّع منه المورّد والتاريخ والإجمالي والعملة في JSON. والموظف أو المحاسب يقدر يسأله: "صرفت كام على التاكسي الشهر ده؟".

وده مش من الصفر. الفكرة اتكتبت في `steps/01-introduction/work/use_case.md`. والاستخراج اتقاس في Step 03 على 15 إيصال. والـ providers (Ollama أو Claude من الـ env) اتعملت في Step 04.

**اللي بيتضاف في Step 05:** الـ prompts تبقى ملفات ليها versions وتتقاس. وسؤال وجواب عن المصاريف بـ router. وأهم حاجة: حماية من الإيصالات اللي فيها تعليمات (prompt injection)، بأرقام.

## 🎯 بعد الخطوة دي هتقدر
- تكتب prompt بالطريقة اللي الكتاب و Anthropic بيقولوا عليها: تعليمات واضحة، وأمثلة متنوعة، و XML tags، والداتا مفصولة عن التعليمات.
- تعامل الـ prompt كـ **ملف ليه version**، وتقيس كل version على نفس الداتا قبل ما تقول "أحسن".
- تقسم مهمة لـ **chain**: router يحدد نوع السؤال، وبعدين prompt مخصوص يجاوب.
- تشرح الفرق بين الـ **direct** والـ **indirect prompt injection**، وليه مفيش حل كامل ليه.
- تعمل **red team** لتطبيقك، وتقيس **violation rate** و **false refusal rate** مع بعض.
- تبني **guardrails** في الكود قبل الموديل وبعده، وتعرف إن الكود هو خط الحماية الحقيقي، مش الـ prompt.
- تربط كل ده بـ **OWASP Top 10 for LLM Applications** وبالحماية اللي تعرفها من Laravel.

## 📚 المصادر (بالترتيب)

| # | المصدر | النوع | الشرح | الوقت التقريبي |
|:---:|---|:---:|---|---|
| 1 | 📘 *AI Engineering* — **Ch.5 Prompt Engineering** (ص 211–252) | ⭐ 📘 | [`notes/01-chip-huyen-ch5.md`](notes/01-chip-huyen-ch5.md) ✅ | 4 ساعات |
| 2 | Anthropic docs — [Prompt engineering overview](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/overview)، و [Prompting best practices](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices)، و [Mitigate jailbreaks and prompt injections](https://platform.claude.com/docs/en/test-and-evaluate/strengthen-guardrails/mitigate-jailbreaks) | ⭐ 📚 | [`notes/02-anthropic-prompting-and-guardrails.md`](notes/02-anthropic-prompting-and-guardrails.md) ✅ | ساعتين ونص |
| 3 | [OWASP Top 10 for LLM Applications 2026](https://genai.owasp.org/top-10-for-llm-applications-2026/): LLM01، و LLM02، و LLM08، و LLM10 | ⭐ 📰 | [`notes/03-owasp-llm-top10.md`](notes/03-owasp-llm-top10.md) ✅ | ساعتين |

✅ = الشرح جاهز، ومكتوب من الملفات اللي في `resources/` (مش من الذاكرة).

**📎 اختياري (من غير شرح):**
- 🎓 **Anthropic — [Prompt Engineering Interactive Tutorial](https://github.com/anthropics/prompt-eng-interactive-tutorial)**: تمارين لو عايز تتدرّب أكتر على كتابة الـ prompts. اتكتب لموديلات Claude 3، فلو اتعارض مع الـ best practices، امشي على الـ best practices.
- 📰 **Simon Willison — [Prompt injection series](https://simonwillison.net/series/prompt-injection/)**: أمثلة هجمات حقيقية حصلت. ومنه فكرة الـ "lethal trifecta" اللي في شرح OWASP.

> ⏳ **تنبيه:** مصادر 2 و 3 snapshot يوم **2026-12-19**. الـ docs بتتحدّث كل كام أسبوع، و OWASP بتطلع نسخة كل سنة تقريباً. **اتعلّم الأفكار والقرارات، مش أسماء الموديلات والأرقام.**

### ليه المصادر دي وبالترتيب ده؟
1. **الكتاب** الأول: بيشرح الأفكار لكل الموديلات، ومن الصفر. والنص التاني منه (الحماية) هو الأساس اللي المصدرين التانيين بيبنوا عليه.
2. **Anthropic**: نفس الأفكار من الشركة اللي عاملة الموديل، وبأحدث شكل. وفيها حاجات اتغيّرت من ساعة الكتاب (الـ prefill اتشال، والـ thinking بقى جوه الموديل). وفيها طرق حماية عملية زي الـ JSON encoding للإيصال.
3. **OWASP** في الآخر: بيبص على التطبيق كله، مش الـ prompt بس. الـ logs، والـ output اللي بيروح لـ Laravel، والأسرار. وده بيقفل الخطوة بإنه يوريك إن أقوى حماية في الكود.

## 🧭 خطة المذاكرة
**طريقة كل قعدة:** اقرا الجزء في الأصل، وبعدين شرحه. وفي الآخر جاوب **أسئلة الفهم** بنفسك قبل ما تفتح الإجابات.

| القعدة | تذاكر إيه | الوقت | التاسكات اللي تقدر تعملها بعدها |
|:---:|---|---|---|
| 1 | الكتاب: أجزاء 0–4 (الـ prompt، والـ few-shot، والـ system prompt، والـ context) | ساعة ونص | **Task 0** |
| 2 | الكتاب: أجزاء 5–11 (الـ best practices، والـ versioning) | ساعة ونص | **Task 1** |
| 3 | Anthropic: الجزء الأول والتاني (أجزاء 1–14) | ساعة ونص | **Task 2** |
| 4 | — (تكمّل Task 2 وتبدأ Task 3) | — | **Task 3** |
| 5 | الكتاب: أجزاء 12–14 (الهجمات والحماية) + Anthropic: الجزء التالت (أجزاء 15–19) | ساعتين | **Task 4** |
| 6 | OWASP (الشرح كله) | ساعتين | **Task 5** |

- القعدة 5 أهم حاجة في الخطوة.
- لما تبدأ تاسك: قولّي "Task N"، وهنمشي فيها **خطوة خطوة**. وملفات الداتا الجديدة (`questions.json`، والهجمات الأولانية) أنا اللي هكتبها لما توصل للتاسك.
- **التاسكات كلها على `qwen2.5:3b` اللي عندك.** متنزّلش حاجة. ونفس الكود يشتغل على Claude بتغيير الـ env (Bonus).

## ✅ Checklist
- [ ] قريت الفصل 5 من الكتاب وشرحه، وجاوبت أسئلة الفهم.
- [ ] قريت صفحات Anthropic التلاتة وشرحهم، وجاوبت أسئلة الفهم.
- [ ] قريت بنود OWASP الأربعة وشرحهم، وجاوبت أسئلة الفهم.
- [ ] Task 0 — تجهيز المشروع في Step 05
- [ ] Task 1 — الـ prompts ملفات ليها versions
- [ ] Task 2 — prompt استخراج أحسن، بأرقام
- [ ] Task 3 — Router + سؤال وجواب عن المصاريف
- [ ] Task 4 — Red team: الهجمات والـ baseline
- [ ] Task 5 — Guardrails، والقياس تاني
- [ ] فتحت PR من `work/05-prompting-and-guardrails`، واتعمله merge.
