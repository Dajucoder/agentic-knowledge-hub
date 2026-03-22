from app.utils.text import chunk_text, deterministic_embedding, keyword_score


def test_chunk_text_should_split_long_content():
    content = "a" * 1200
    chunks = chunk_text(content, chunk_size=500, chunk_overlap=100)
    assert len(chunks) >= 3


def test_deterministic_embedding_should_be_stable():
    first = deterministic_embedding("企业知识中台")
    second = deterministic_embedding("企业知识中台")
    assert first == second


def test_keyword_score_should_match_query_terms():
    score = keyword_score("报销流程", "员工报销流程需要审批")
    assert score > 0
