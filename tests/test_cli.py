import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable

APP = """\
title = "演示配置"
version = 3

["项目"]
"名称" = "浙里"
"负责人" = "dev@example.com"
"""

BAD_APP = """\
title = 123
version = 99
"""

SCHEMA = """\
[title]
type = "string"
required = true
min = 2

[version]
type = "integer"
min = 1
max = 10

["项目"."名称"]
type = "string"
required = true

["项目"."负责人"]
type = "string"
pattern = "@"
"""


def make(tmp: Path, name: str, content: str) -> str:
    p = tmp / name
    p.write_text(content, encoding="utf-8")
    return str(p)


def run_cli(*args, expect=0):
    r = subprocess.run([PY, "-m", "toml_checker", *args], capture_output=True,
                       text=True, encoding="utf-8", cwd=ROOT)
    if r.returncode != expect:
        raise AssertionError(f"exit={r.returncode} (expect {expect})\n"
                             f"stdout={r.stdout}\nstderr={r.stderr}")
    return r


class TestCli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.app = make(Path(self.tmp.name), "app.toml", APP)
        self.bad = make(Path(self.tmp.name), "bad.toml", BAD_APP)
        self.schema = make(Path(self.tmp.name), "schema.toml", SCHEMA)

    def tearDown(self):
        self.tmp.cleanup()

    def test_check_ok(self):
        r = run_cli("check", self.app)
        self.assertIn("✓ 语法合法", r.stdout)

    def test_check_with_schema_pass(self):
        r = run_cli("check", self.app, "--schema", self.schema)
        self.assertIn("✓ 语法合法", r.stdout)
        self.assertIn("✓ schema 校验通过", r.stdout)

    def test_check_with_schema_violations(self):
        r = run_cli("check", self.bad, "--schema", self.schema, expect=1)
        self.assertIn("✗ 违规", r.stdout)
        self.assertIn("[type] title", r.stdout)
        self.assertIn("[range] version", r.stdout)
        self.assertIn("[missing] 项目.名称", r.stdout)

    def test_check_syntax_error(self):
        bad_syntax = make(Path(self.tmp.name), "syn.toml", "a = = 1\n")
        r = run_cli("check", bad_syntax, expect=1)
        self.assertIn("语法错误", r.stderr)

    def test_summary(self):
        r = run_cli("summary", self.app)
        self.assertIn("TOML 摘要", r.stdout)
        self.assertIn("项目（table，2 键）", r.stdout)
        self.assertIn('名称: str = "浙里"', r.stdout)

    def test_get_scalar(self):
        r = run_cli("get", self.app, "项目.名称")
        self.assertEqual(r.stdout.strip(), "浙里")

    def test_get_table_and_missing(self):
        r = run_cli("get", self.app, "项目")
        self.assertIn("table（2 键）", r.stdout)
        r = run_cli("get", self.app, "项目.不存在", expect=1)
        self.assertIn("路径不存在", r.stderr)

    def test_missing_file(self):
        r = run_cli("check", "nope.toml", expect=1)
        self.assertIn("文件不存在", r.stderr)

    def test_utf8_output_under_legacy_windows_encoding(self):
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "cp1252"
        result = subprocess.run(
            [PY, "-m", "toml_checker", "summary", self.app],
            capture_output=True,
            env=env,
            cwd=ROOT,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", errors="replace"))
        self.assertIn("演示配置", result.stdout.decode("utf-8"))

    def test_bad_schema_file(self):
        bad_schema = make(Path(self.tmp.name), "bs.toml", '[title]\ntype = "magic"\n')
        r = run_cli("check", self.app, "--schema", bad_schema, expect=1)
        self.assertIn("type 未知", r.stderr)


if __name__ == "__main__":
    unittest.main()
