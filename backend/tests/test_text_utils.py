from app.utils.text import chunk_text, deterministic_embedding, keyword_score, normalize_vector


def test_chunk_text_should_split_long_content():
    content = "a" * 1200
    chunks = chunk_text(content, chunk_size=500, chunk_overlap=100)
    assert len(chunks) >= 3


def test_chunk_text_should_split_markdown_sections_even_when_total_text_is_short():
    content = """
    # 产品能力说明书

    ## A 产品
    A 产品适合中小企业标准化流程。

    ## B 产品
    B 产品适合集团型组织和复杂权限隔离。

    ## 适用场景
    - A 产品适用于轻量协同
    - B 产品适用于复杂运营
    """
    chunks = chunk_text(content, chunk_size=500, chunk_overlap=80)
    assert len(chunks) >= 2


def test_deterministic_embedding_should_be_stable():
    first = deterministic_embedding("企业知识中台")
    second = deterministic_embedding("企业知识中台")
    assert first == second


def test_deterministic_embedding_should_support_custom_dimensions():
    vector = deterministic_embedding("企业知识中台", dims=16)
    assert len(vector) == 16


def test_normalize_vector_should_keep_unit_norm():
    normalized = normalize_vector([3.0, 4.0])
    assert round(sum(value * value for value in normalized), 6) == 1.0


def test_keyword_score_should_match_query_terms():
    score = keyword_score("报销流程", "员工报销流程需要审批")
    assert score > 0
