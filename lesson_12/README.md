# الدرس الثاني عشر: اختيار النموذج

قارن جودة الإجابة والزمن والتكلفة على السؤال نفسه. إعداد النموذج في NotesApp/.env، والقيمة الافتراضية claude-opus-5-6. الملف NotesApp/compare_models.py ينفذ المقارنة عند وجود مفتاح API واتصال.

يمكن إعداد Ollama محليًا باستخدام ANTHROPIC_BASE_URL=http://localhost:11434 وANTHROPIC_API_KEY=ollama وAI_MODEL=gemma4:e2b. مثال الإعداد موجود كتعليقات في NotesApp/.env.example. لم أنزّل نموذجًا محليًا أو أرسل طلبات مدفوعة.
