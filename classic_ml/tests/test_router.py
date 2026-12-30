from shared.router import use_llm


def test_route_boundary():
    assert use_llm(0.83, 0.84)
    assert use_llm(0.84, 0.84)
    assert not use_llm(0.85, 0.84)
