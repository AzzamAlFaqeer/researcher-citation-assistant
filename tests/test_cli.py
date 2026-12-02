from rca.cli import main


def test_demo_runs_end_to_end(tmp_path, capsys):
    exit_code = main(["demo", "--dir", str(tmp_path)])
    assert exit_code == 0
    out = capsys.readouterr().out
    assert "Quotes" in out
    assert "page 1" in out
    assert "R. Searcher (2024). Sample Research Collection." in out
    assert (tmp_path / "sample_research.pdf").exists()


def test_ask_command(tmp_path, capsys):
    assert main(["demo", "--dir", str(tmp_path)]) == 0
    capsys.readouterr()
    code = main(["ask", str(tmp_path / "sample_research.pdf"), "sleep and memory"])
    assert code == 0
    assert "صفحة/page 1" in capsys.readouterr().out


def test_cli_error_path_is_polite(tmp_path, capsys):
    code = main(["ask", str(tmp_path / "missing.pdf"), "anything"])
    assert code == 2
    err = capsys.readouterr().err
    assert "نعتذر" in err
    assert "We are sorry" in err
