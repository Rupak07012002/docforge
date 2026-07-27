from uuid import uuid4

from app.retrieval.search import _reciprocal_rank_fusion


def test_rrf_favors_items_ranked_high_in_both_lists():
    a, b, c = uuid4(), uuid4(), uuid4()

    fused = _reciprocal_rank_fusion([a, b, c], [a, c, b])
    fused_ids = [chunk_id for chunk_id, _score in fused]

    assert fused_ids[0] == a  # rank 1 in both lists


def test_rrf_includes_items_present_in_only_one_list():
    a, b = uuid4(), uuid4()

    fused = dict(_reciprocal_rank_fusion([a], []))

    assert a in fused
    assert b not in fused


def test_rrf_combines_scores_across_lists():
    a = uuid4()

    fused_one_list = dict(_reciprocal_rank_fusion([a]))
    fused_two_lists = dict(_reciprocal_rank_fusion([a], [a]))

    assert fused_two_lists[a] == fused_one_list[a] * 2


def test_rrf_empty_lists_returns_empty():
    assert _reciprocal_rank_fusion([], []) == []
