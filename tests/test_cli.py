from setuscan.cli import main


def test_demo_survey_and_report(tmp_path, capsys):
    assert main(["demo", str(tmp_path / "d")]) == 0
    assert main(["survey", str(tmp_path / "d" / "survey.csv"), "--report", str(tmp_path / "r.html"), "--json", str(tmp_path / "r.json")]) == 0
    out = capsys.readouterr().out
    assert "Inspect first" in out and "Inspect span 4 first" in (tmp_path / "r.html").read_text(encoding="utf-8")
    assert main(["analyse", str(tmp_path / "d" / "visit01_span1.csv")]) == 0


def test_missing_file_is_a_clean_error(tmp_path, capsys):
    assert main(["survey", str(tmp_path / "none.csv")]) == 2
    assert "error:" in capsys.readouterr().err
