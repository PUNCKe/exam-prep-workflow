"""Exercise the standard-library CLIs with fictional course data only."""

import csv
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "examples" / "demo_course"


def run_script(script, *args, check=True):
    return subprocess.run(
        [sys.executable, str(script), *(str(arg) for arg in args)],
        encoding="utf-8",
        env={**os.environ, "PYTHONUTF8": "1"},
        capture_output=True,
        check=check,
    )


class DemoScriptTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.sandbox = Path(temp.name)
        self.course = self.sandbox / "demo"
        shutil.copytree(DEMO, self.course)

    def test_citation_audit_accepts_demo_and_rejects_bad_timestamp(self):
        script = ROOT / "scripts" / "check_citations.py"
        self.assertIn("GRAND BAD 0", run_script(script, self.course).stdout)
        notes = self.course / "04_考点" / "synthetic.md"
        notes.write_text("【2026-09-15 23:59:59】\n", encoding="utf-8")
        result = run_script(script, self.course, check=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn("GRAND BAD 1", result.stdout)

    def test_index_lists_the_manifest_lecture(self):
        index = self.course / "course_index.md"
        index.unlink()
        run_script(ROOT / "scripts" / "make_index.py", self.course)
        with (self.course / "course_manifest.csv").open(encoding="utf-8", newline="") as file:
            lecture = next(csv.DictReader(file))
        config = json.loads((self.course / "course_config.json").read_text(encoding="utf-8"))
        text = index.read_text(encoding="utf-8")
        for value in (config["course"], lecture["date"], lecture["topic"], lecture["transcript"]):
            self.assertIn(value, text)

    def test_mindmap_outputs_preserve_three_nodes(self):
        content = {"title": "Synthetic course", "children": [{"title": "Key term"}, {"title": "Practice"}]}
        source = self.sandbox / "map.json"
        source.write_text(json.dumps(content), encoding="utf-8")
        result = run_script(
            ROOT / "scripts" / "make_mindmap.py", source, "--outdir", self.sandbox, "--name", "overview"
        )
        self.assertIn("nodes=3", result.stdout)
        for suffix in ("md", "html"):
            rendered = (self.sandbox / f"overview.{suffix}").read_text(encoding="utf-8")
            self.assertIn("Key term", rendered)
            self.assertIn("Practice", rendered)
        with ZipFile(self.sandbox / "overview.xmind") as archive:
            xml = ElementTree.fromstring(archive.read("content.xml"))
        self.assertEqual(len(xml.findall(".//{*}topic")), 3)

    def test_package_contains_instructions_and_a_readable_archive(self):
        output = self.sandbox / "course.zip"
        run_script(ROOT / "scripts" / "package_course.py", self.course, "--out", output)
        with ZipFile(output) as archive:
            self.assertIsNone(archive.testzip())
            self.assertIn("00_先看这里_使用说明.md", archive.namelist())
            self.assertIn("03_配置/course_config.json", archive.namelist())

    def test_clean_applies_the_course_glossary(self):
        (self.course / "scripts").mkdir()
        script = self.course / "scripts" / "clean.py"
        shutil.copyfile(ROOT / "scripts" / "clean.py", script)
        transcript = self.course / "sample.txt"
        transcript.write_text("[00:00:00 --> 00:00:05] 社会想像力\n", encoding="utf-8")
        run_script(script, transcript)
        self.assertIn("社会学的想象力", (self.course / "sample_clean.txt").read_text(encoding="utf-8"))

    def test_hygiene_check_detects_a_synthetic_drive_path(self):
        tools = self.sandbox / "tools"
        tools.mkdir()
        script = tools / "check_repo_hygiene.py"
        shutil.copyfile(ROOT / "scripts" / "check_repo_hygiene.py", script)
        sample = self.sandbox / "sample.md"
        sample.write_text("See ./notes\n", encoding="utf-8")
        self.assertEqual(run_script(script).returncode, 0)
        sample.write_text(":".join(("Q", "/fictional/notes")), encoding="utf-8")
        result = run_script(script, check=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn("sample.md:1", result.stdout)
