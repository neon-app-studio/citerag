"""Local demo UI: streamlit run app/app.py"""

from __future__ import annotations

import streamlit as st

from citerag import config
from citerag.errors import SetupError
from citerag.pipeline import load_default

st.set_page_config(page_title="Cited KJV Q&A", page_icon=None, layout="wide")


@st.cache_resource(show_spinner="Loading indexes and models...")
def get_pipeline():
    return load_default(with_llm=True)


try:
    pipe = get_pipeline()
except SetupError as e:
    st.title("Ask the KJV, get cited answers")
    st.error(f"Setup is incomplete.\n\n{e}")
    st.stop()
st.title("Ask the KJV, get cited answers")
st.caption(f"Hybrid search (BM25 + bge-small) with RRF, cross-encoder rerank, {config.LLM_MODEL} answers. "
           f"Every citation is checked in code. Refusal threshold: {pipe.threshold:.2f}")

examples = ["How many times should I forgive someone who keeps wronging me?",
            "What does Proverbs 3:5-6 say?", "What does the Bible say about Bitcoin?"]
cols = st.columns(len(examples))
for c, ex in zip(cols, examples):
    if c.button(ex, use_container_width=True):
        st.session_state["q"] = ex
q = st.text_input("Question", key="q", placeholder="e.g. What are the fruit of the Spirit?",
                  max_chars=config.MAX_QUESTION_CHARS)

if q and q.strip():
    try:
        res = pipe.answer(q)
    except SetupError as e:
        st.error(str(e))
        st.stop()
    except Exception as e:  # network, rate limit, API outage: show a short message instead of a traceback
        st.error(f"The answer step failed ({type(e).__name__}). Please try again in a moment.")
        st.stop()
    if res.refused:
        st.warning(f"{res.answer}  \n*reason: {res.reason}*")
    else:
        st.success(res.answer)
    t = res.timings_ms
    st.caption(f"route: {res.route} | retrieval {t.get('retrieval', 0):.0f} ms | LLM {t.get('llm', 0):.0f} ms"
               f" | top score {res.top_score if res.top_score is not None else float('nan'):.2f}")
    if not res.refused and res.citations.get("valid"):
        st.subheader("Cited verses")
        for uid in res.citations["valid"]:
            u = pipe.corpus.by_uid[uid]
            st.markdown(f"**{u.label}** ({pipe.corpus.label}) {u.text}")
        dropped = res.citations.get("not_in_corpus", []) + res.citations.get("not_retrieved", [])
        if dropped:
            st.caption(f"Removed unsupported citations: {', '.join(dropped)}")
    if res.context:
        st.subheader("Retrieved passages")
        rows = []
        for i, c in enumerate(res.context, 1):
            s = c["scores"]

            def f(x):
                return None if x is None else round(x, 3)

            rows.append({"#": i, "ref": c["label"], "rerank": f(s.get("rerank")), "rrf": f(s.get("rrf")),
                         "dense": f(s.get("dense")), "bm25": f(s.get("bm25")),
                         "text": c["text"][:110]})
        st.table(rows)
