from rca.citations import apa_reference


def test_full_metadata():
    meta = {"title": "Deep Work", "author": "Smith, J.", "creationDate": "D:20200101000000"}
    assert apa_reference(meta, "whatever.pdf") == "Smith, J. (2020). Deep Work."


def test_missing_author():
    meta = {"title": "Deep Work", "creationDate": "D:20200101000000"}
    assert apa_reference(meta, "whatever.pdf") == "Deep Work. (2020)."


def test_missing_year_becomes_nd():
    meta = {"title": "Deep Work", "author": "Smith, J."}
    assert apa_reference(meta, "whatever.pdf") == "Smith, J. (n.d.). Deep Work."


def test_year_from_moddate_when_no_creation_date():
    meta = {"title": "T", "modDate": "D:19990505"}
    assert apa_reference(meta, "f.pdf") == "T. (1999)."


def test_empty_metadata_falls_back_to_filename():
    assert apa_reference({}, "my_thesis-draft.pdf") == "my thesis draft. (n.d.)."
    assert apa_reference(None, "paper.pdf") == "paper. (n.d.)."
