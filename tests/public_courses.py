"""Opt-in integration test. Pass a directory with the four downloads in README."""
import argparse
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/".agents/skills/ari-study-skill/scripts"))
import catalog


def verify(inputs):
    specs = {"lec07.pdf": (31, 16, "Mean-squared error"),
             "lec07.pptx": (31, 16, "Mean-squared error"),
             "lec2.ppt": (38, 38, "Empirical Bayes"),
             "mit.pdf": (29, 2, "advertising")}
    with TemporaryDirectory() as temp:
        course = Path(temp)
        paths = [inputs/name for name in specs]
        catalog.index(course, paths, "COURSE", False)
        docs = catalog.load(course)
        assert len(docs) == len(specs)
        for key, doc in docs.items():
            total, n, expected = specs[doc["file"]]
            assert len(doc["pages"]) == total
            assert not any(p["unreadable"] for p in doc["pages"])
            out = StringIO()
            with redirect_stdout(out):
                catalog.read(course, key, str(n), None, False, "json", 1, 0)
            p, = json.loads(out.getvalue())
            assert p["page"] == n and expected.casefold() in p["text"].casefold()
            if doc["file"].startswith("lec07"):
                assert p["chapter"].startswith("Lecture 7")
            if doc["file"] == "lec07.pptx":
                assert "∑_(" in p["text"] and "^(2)" in p["text"]
            if doc["file"] == "mit.pdf":
                assert "Summer 2003" not in p["text"]
        catalog.index(course, paths, None, False)
        assert catalog.load(course) == docs
        print("Verified 4 public course documents, 129 pages")


if __name__ == "__main__":
    import logging
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("inputs", type=Path)
    verify(args.parse_args().inputs)
