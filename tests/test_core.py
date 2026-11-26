import unittest

from toml_checker._vendor import tomli
from toml_checker.core import TOMLError, load_text, summary, validate

# 注意：TOML 规范要求非 ASCII 键加引号（["项目"]["名称"] 形式）
DATA = """
title = "演示配置"
version = 3
rate = 0.8
enabled = true
tags = ["alpha", "beta", "alpha"]

["项目"]
"名称" = "浙里"
"负责人" = ""
"数量" = 5

["发布"]
"日期" = 2026-03-04
"邮箱" = "dev#example.com"
"""

SCHEMA = """
[title]
type = "string"
required = true
min = 2

[version]
type = "integer"
min = 1
max = 10

[rate]
type = "float"

[enabled]
type = "boolean"

[tags]
type = "array"
unique = true

[tags.items]
type = "string"
pattern = "^[a-z]+$"

["项目"."名称"]
type = "string"
required = true

["项目"."负责人"]
type = "string"
required = true
pattern = "@"

["项目"."数量"]
type = "integer"
min = 1

["发布"."邮箱"]
type = "string"
pattern = "@"

["缺失字段"]
type = "integer"
required = true
"""

BAD = """
title = 123
version = 99
tags = ["OK", "OK", "1"]
["项目"]
"数量" = "many"
"""


class TestLoad(unittest.TestCase):
    def test_syntax_error_position(self):
        with self.assertRaises(TOMLError) as ctx:
            load_text("a = \nbroken")
        msg = str(ctx.exception)
        self.assertTrue("line" in msg.lower() or "行" in msg, msg)

    def test_load_ok(self):
        self.assertEqual(load_text("a = 1")["a"], 1)

    def test_vendored_parser_fallback(self):
        parsed = tomli.loads('title = "演示"\nversion = 2\n')
        self.assertEqual(parsed, {"title": "演示", "version": 2})
        with self.assertRaises(tomli.TOMLDecodeError):
            tomli.loads("a = \nbroken")


class TestValidate(unittest.TestCase):
    def setUp(self):
        self.data = load_text(DATA)
        self.schema = load_text(SCHEMA)

    def test_types_all_good(self):
        kinds = {v.kind for v in validate(self.data, self.schema)}
        self.assertNotIn("type", kinds)     # 各字段类型均合规
        self.assertEqual(kinds, {"unique", "pattern", "missing"})

    def test_missing_required(self):
        violations = validate(self.data, self.schema)
        paths = [v.path for v in violations if v.kind == "missing"]
        self.assertEqual(paths, ["缺失字段"])

    def test_unique_flagged_per_item(self):
        violations = validate(self.data, self.schema)
        uniq = [v for v in violations if v.kind == "unique"]
        self.assertEqual([v.path for v in uniq], ["tags[2]"])

    def test_pattern_checks(self):
        violations = validate(self.data, self.schema)
        pattern_paths = [v.path for v in violations if v.kind == "pattern"]
        self.assertEqual(sorted(pattern_paths), ["发布.邮箱", "项目.负责人"])

    def test_bad_data_types(self):
        bad = load_text(BAD)
        kinds = [f"{v.kind}:{v.path}" for v in validate(bad, self.schema)]
        self.assertIn("type:title", kinds)
        self.assertIn("range:version", kinds)
        self.assertIn("pattern:tags[0]", kinds)
        self.assertIn("pattern:tags[2]", kinds)
        self.assertIn("type:项目.数量", kinds)

    def test_unknown_constraint_warned(self):
        schema = load_text("""
[title]
type = "string"
oops = true
""")
        violations = validate(load_text('title = "x"'), schema)
        self.assertEqual(violations[0].kind, "schema")
        self.assertIn("oops", violations[0].message)

    def test_bad_type_in_schema_rejected(self):
        schema = load_text("""
[title]
type = "magic"
""")
        with self.assertRaises(TOMLError):
            validate(load_text('title = "x"'), schema)


class TestSummary(unittest.TestCase):
    def test_counts_and_tree(self):
        s = summary(load_text(DATA))
        self.assertIn("TOML 摘要", s)
        self.assertIn("项目（table，3 键）", s)
        self.assertIn('名称: str = "浙里"', s)
        self.assertIn("tags: array（3 项）", s)

    def test_nested_tree(self):
        deep = load_text('["a"."b"."c"]\nd = 1')
        s = summary(deep)
        self.assertIn("a（table，1 键）", s)
        self.assertIn("b（table，1 键）", s)
        self.assertIn("c（table，1 键）", s)

    def test_max_depth_limit(self):
        deep = load_text('["a"."b"."c"]\nd = 1')
        s = summary(deep, max_depth=1)
        self.assertIn("已达最大深度", s)


if __name__ == "__main__":
    unittest.main()
