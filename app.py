"""Streamlit UI for the Researcher Citation Assistant.

Run with:  streamlit run app.py
(needs: pip install -r requirements-app.txt)
"""

import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))


def main():
    import streamlit as st

    from rca import Assistant, RCAError

    st.set_page_config(page_title="مساعد توثيق الباحث", page_icon="📚", layout="centered")
    st.title("📚 مساعد توثيق الباحث")
    st.caption("Researcher Citation Assistant: verbatim quotes with page and paragraph, "
               "APA references, and a clearly marked machine explanation.")

    uploaded = st.file_uploader(
        "ارفع كتاباً أو بحثاً (PDF) / Upload a book or paper (PDF)",
        type=["pdf"],
        accept_multiple_files=True,
    )
    question = st.text_input("موضوع بحثك أو سؤالك / Your research topic or question")
    use_ocr = st.checkbox(
        "قراءة المستندات الممسوحة ضوئياً (OCR) / Read scanned documents (OCR)",
        value=True,
    )

    if st.button("ابحث / Search", type="primary"):
        if not uploaded:
            st.warning("ارفع ملف PDF واحداً على الأقل أولاً. / Upload at least one PDF first.")
            return
        assistant = Assistant(allow_ocr=use_ocr)
        try:
            with st.spinner("نقرأ المستندات ونبحث... / Reading and searching..."):
                for up in uploaded:
                    # keep the original file name so citations read naturally
                    tmp = os.path.join(tempfile.mkdtemp(), up.name)
                    with open(tmp, "wb") as fh:
                        fh.write(up.read())
                    try:
                        report = assistant.add_document(tmp)
                    finally:
                        os.unlink(tmp)
                    st.caption(
                        f"✅ {report.file}: {report.pages} صفحة/pages، "
                        f"{report.chunks} مقطعاً/chunks"
                        + (f" (OCR: {report.ocr_pages})" if report.ocr_pages else "")
                    )
                answer = assistant.ask(question)
        except RCAError as err:
            st.error(err.user_message("ar"))
            st.markdown(err.user_message("en"))
            return

        st.subheader("الاقتباسات / Quotes")
        for q in answer.quotes:
            label = f"{q.file} — صفحة/page {q.page}، فقرة/paragraph {q.paragraph_label}"
            if q.method == "ocr":
                label += " (OCR، راجع صورة الصفحة / check the page image)"
            st.markdown(f"> {q.text}")
            st.caption(label)

        if answer.explanation:
            ar, en = answer.explanation_label
            st.subheader("الشرح / Explanation")
            st.caption(f"{ar} / {en}")
            st.write(answer.explanation)

        if answer.references:
            st.subheader("المراجع / References (APA)")
            for ref in answer.references:
                st.markdown(f"- {ref}")

        for ar, en in answer.notices:
            st.info(f"{ar}\n\n{en}")


if __name__ == "__main__":
    main()
else:
    # `streamlit run app.py` executes the module without __main__
    main()
