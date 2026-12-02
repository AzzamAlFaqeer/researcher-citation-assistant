import sys; sys.path.insert(0,"/home/sandbox/build/researcher-citation-assistant/src")
from rca import Assistant, NoRelevantPassagesError
from rca.index import LexicalIndex
import os
from rca.embeddings import STEmbedder
R=float(os.environ.get("RATIO","1.5"))
a=Assistant(prefer_ml=False,reranker=STEmbedder(),rerank_ratio=R)
a.index=LexicalIndex.load("/tmp/real_full2.pkl", a.embedder)
Q=[(46,"كيف سيطر العبيديون على الثغور والسواحل في المغرب والشام؟"),
(61,"هل كان الدرهم والدينار الشرعيان معلومين في عصر الصحابة؟"),
(91,"لماذا يزداد خرج الدولة وتكثر نفقات السلطان بعد ترك البداوة؟"),
(120,"كيف تستغني الدولة عن القوة بعد أن ينقاد أهلها سنين طويلة؟"),
(300,"كيف يزداد كسب الإنسان بحسب جاهه في طبقته؟"),
(380,"كيف يستدل على العالم الروحاني من الرؤيا في النوم؟")]
h1=h3=0
for pg,q in Q:
    try: got=[x.page for x in a.ask(q,top_k=3).quotes]
    except NoRelevantPassagesError: got=[]
    h1+=bool(got and got[0]==pg); h3+=pg in got
    print(pg,got,q)
print("top1",h1,"top3",h3,"of",len(Q))
