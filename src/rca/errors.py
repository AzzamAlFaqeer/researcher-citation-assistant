"""Polite, apologetic user-facing errors with concrete suggested fixes.

Every error carries an Arabic and an English message plus numbered
suggestions, so the app can apologize clearly and tell the user exactly
what to try next instead of showing a raw exception.
"""


class RCAError(Exception):
    """Base class for all user-facing assistant errors."""

    def __init__(self, detail_ar="", detail_en="", suggestions=None):
        super().__init__(detail_en or detail_ar)
        self.detail_ar = detail_ar
        self.detail_en = detail_en
        # suggestions: list of (arabic, english) tuples
        self.suggestions = suggestions or []

    def short_message(self, lang="ar"):
        """Apology plus detail only; suggestions travel separately."""
        if lang == "ar":
            return "نعتذر منك. " + self.detail_ar
        return "We are sorry. " + self.detail_en

    def user_message(self, lang="ar"):
        if lang == "ar":
            lines = ["نعتذر منك. " + self.detail_ar]
            if self.suggestions:
                lines.append("حلول مقترحة:")
                lines += [f"{i}. {ar}" for i, (ar, _en) in enumerate(self.suggestions, 1)]
        else:
            lines = ["We are sorry. " + self.detail_en]
            if self.suggestions:
                lines.append("Suggested fixes:")
                lines += [f"{i}. {en}" for i, (_ar, en) in enumerate(self.suggestions, 1)]
        return "\n".join(lines)


class UnsupportedFileTypeError(RCAError):
    def __init__(self, filename):
        super().__init__(
            detail_ar=f"الملف «{filename}» ليس بصيغة PDF، والأداة تقبل ملفات PDF فقط حالياً.",
            detail_en=f"The file '{filename}' is not a PDF. Only PDF files are supported right now.",
            suggestions=[
                ("حوّل الملف إلى PDF ثم أعد رفعه.",
                 "Convert the file to PDF and upload it again."),
            ],
        )


class UnreadableFileError(RCAError):
    def __init__(self, filename):
        super().__init__(
            detail_ar=f"تعذّرت قراءة الملف «{filename}»؛ يبدو أنه تالف أو ليس ملف PDF صالحاً.",
            detail_en=f"The file '{filename}' could not be read. It looks damaged or not a valid PDF.",
            suggestions=[
                ("أعد تنزيل الملف من مصدره ثم حاول مجدداً.",
                 "Download the file again from its source and retry."),
                ("افتحه في قارئ PDF وأعد تصديره أو حفظه كنسخة جديدة.",
                 "Open it in a PDF reader and re-export or save a fresh copy."),
            ],
        )


class EncryptedPDFError(RCAError):
    def __init__(self, filename):
        super().__init__(
            detail_ar=f"الملف «{filename}» محمي بكلمة مرور ولا نستطيع فتحه.",
            detail_en=f"The file '{filename}' is password-protected and cannot be opened.",
            suggestions=[
                ("افتح الملف في قارئ PDF وأعد حفظه بدون حماية، ثم ارفع النسخة الجديدة.",
                 "Open it in a PDF reader, save a copy without the password, and upload that copy."),
            ],
        )


class NoTextNoOCRError(RCAError):
    """Raised when a document has no extractable text on any page."""

    def __init__(self, filename, pages, ocr_available, ocr_allowed):
        suggestions = []
        if not ocr_allowed:
            suggestions.append(
                ("فعّل خيار قراءة المستندات الممسوحة (OCR) ثم أعد المحاولة.",
                 "Enable the scanned-document (OCR) option and try again."))
        elif not ocr_available:
            suggestions.append(
                ("ثبّت Tesseract مع حزمة اللغة العربية (مثلاً tesseract-ocr-ara) ثم أعد المحاولة.",
                 "Install Tesseract with the Arabic language data (e.g. tesseract-ocr-ara) and try again."))
        suggestions.append(
            ("أو وفّر نسخة نصية من الملف: PDF فيه نص قابل للتحديد والنسخ.",
             "Or provide a text-based copy of the file: a PDF whose text can be selected and copied."))
        suggestions.append(
            ("تنبيه: دقة OCR للعربية أقل من الإنجليزية، فراجع الاقتباسات مع صورة الصفحة الأصلية.",
             "Note: Arabic OCR is less accurate than English, so double-check quotes against the page image."))
        super().__init__(
            detail_ar=(f"لم نعثر على أي نص قابل للقراءة في «{filename}» ({pages} صفحة)؛ "
                       "يبدو أنه مستند ممسوح ضوئياً (صور فقط)."),
            detail_en=(f"No readable text was found in '{filename}' ({pages} pages). "
                       "It looks like a scanned document (images only)."),
            suggestions=suggestions,
        )


class EmptyQueryError(RCAError):
    def __init__(self):
        super().__init__(
            detail_ar="خانة السؤال فارغة، ولا نستطيع البحث بدون سؤال.",
            detail_en="The question field is empty, and we cannot search without a question.",
            suggestions=[
                ("اكتب موضوع بحثك أو سؤالك، مثلاً: «أثر النوم على ترسيخ الذاكرة».",
                 "Type your research topic or question, e.g. 'the effect of sleep on memory consolidation'."),
            ],
        )


class NoRelevantPassagesError(RCAError):
    def __init__(self, question):
        super().__init__(
            detail_ar=f"لم نعثر على مقاطع متعلقة بسؤالك «{question}» في المستندات المفهرسة.",
            detail_en=f"No passages related to '{question}' were found in the indexed documents.",
            suggestions=[
                ("أعد صياغة السؤال بكلمات مختلفة أو مرادفات.",
                 "Rephrase the question with different words or synonyms."),
                ("جرّب كلمات مفتاحية أعم من سؤالك الحالي.",
                 "Try broader keywords than the current question."),
                ("تأكد أن المستندات المرفوعة تغطي الموضوع فعلاً.",
                 "Check that the uploaded documents actually cover the topic."),
            ],
        )


class FileTooLargeError(RCAError):
    def __init__(self, filename, limit_mb):
        mb = f"{limit_mb:g}"
        super().__init__(
            detail_ar=f"الملف «{filename}» أكبر من الحد المسموح ({mb} ميغابايت).",
            detail_en=f"The file '{filename}' is larger than the allowed {mb} MB.",
            suggestions=[
                ("قسّم الكتاب إلى أجزاء (مثلاً فصول) وارفع كل جزء على حدة.",
                 "Split the book into parts (for example chapters) and upload each part."),
                ("اضغط الملف أو أعد تصديره بجودة أقل ثم أعد المحاولة.",
                 "Compress the file or re-export it at lower quality, then retry."),
            ],
        )
