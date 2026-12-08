def test_planning_keeps_every_character():
    from app.services.happywan import plan_segments

    text = "甲" * 25000 + "最后一条"
    parts = plan_segments(text, 46)
    assert "".join(chunk for chunk, _ in parts) == text
    assert sum(duration for _, duration in parts) == 46
    assert all(len(chunk) <= 24000 and 2 <= duration <= 45 for chunk, duration in parts)
    assert plan_segments("一条资料", 10) == [("一条资料", 10)]
