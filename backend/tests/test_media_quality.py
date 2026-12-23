def test_basic_quality_report_flags_missing_audio(monkeypatch):
    fake = {
        "format": {"duration": "10.0"},
        "streams": [{"codec_type": "video", "width": 1280, "height": 720}],
    }
    monkeypatch.setattr("app.services.media_quality.ff.probe", lambda path: fake)
    monkeypatch.setattr("app.services.media_quality.ff.FFMPEG", None)
    from app.services.media_quality import basic_quality_report
    report = basic_quality_report("fake.mp4")
    assert report["passed"] is False
    assert "missing audio stream" in report["issues"]
    assert report["width"] == 1280
