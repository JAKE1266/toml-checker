"""TOML 加载、轻量 schema 校验与结构摘要。

- 语法解析：Python ≥ 3.11 使用标准库 ``tomllib``，低版本回退到内嵌 ``tomli``
- schema 校验：schema 本身也是 TOML —— 每个 ``[点分路径]`` 表定义一个字段约束
- 摘要：树状列出结构、类型与规模
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, time
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:
    from ._vendor import tomli as tomllib

_TYPE_CHECKS = {
    "string": lambda v: isinstance(v, str),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "float": lambda v: isinstance(v, float),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "boolean": lambda v: isinstance(v, bool),
    "datetime": lambda v: isinstance(v, (datetime, date, time)),
    "array": lambda v: isinstance(v, list),
    "table": lambda v: isinstance(v, dict),
}

_CONSTRAINT_KEYS = {"type", "required", "enum", "min", "max", "pattern",
                    "min_items", "max_items", "items", "unique"}


class TOMLError(Exception):
    """TOML 语法错误（带行列定位）。"""


def load_text(text: str) -> dict:
    """解析 TOML 文本；语法错误抛 TOMLError。"""
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise TOMLError(str(e)) from None


def load_file(path: str | Path) -> dict:
    p = Path(path)
    if not p.exists():
        raise TOMLError(f"文件不存在: {p}")
    try:
        return tomllib.loads(p.read_text(encoding="utf-8-sig"))
    except UnicodeDecodeError:
        raise TOMLError(f"文件不是 UTF-8 编码: {p}") from None
    except tomllib.TOMLDecodeError as e:
        raise TOMLError(str(e)) from None


# ---------- schema 校验 ----------
@dataclass
class Violation:
    kind: str      # missing / type / range / enum / pattern / items / unique
    path: str
    message: str

    def __str__(self) -> str:  # pragma: no cover
        return f"[{self.kind}] {self.path}：{self.message}"


def _type_name(v) -> str:
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, int):
        return "integer"
    if isinstance(v, float):
        return "float"
    if isinstance(v, str):
        return "string"
    if isinstance(v, list):
        return "array"
    if isinstance(v, dict):
        return "table"
    if isinstance(v, datetime):
        return "datetime"
    if isinstance(v, date):
        return "date"
    if isinstance(v, time):
        return "time"
    return type(v).__name__


def _get_at(data: dict, dotted: str):
    """按点分路径取值；缺失返回 _MISSING。"""
    cur = data
    for part in dotted.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return _MISSING
    return cur


_MISSING = object()


def _check_value(path: str, value, rule: dict) -> list[Violation]:
    out: list[Violation] = []
    vtype = rule.get("type")
    if vtype:
        checker = _TYPE_CHECKS.get(vtype)
        if checker is None:
            raise TOMLError(f"schema 中 {path!r} 的 type 未知: {vtype!r}（支持 "
                            f"{'/'.join(_TYPE_CHECKS)}）")
        if not checker(value):
            out.append(Violation("type", path,
                                 f"期望 {vtype}，实际 {_type_name(value)}"))
            return out  # 类型不符时不再做后续比较

    if "enum" in rule and value not in rule["enum"]:
        out.append(Violation("enum", path,
                             f"值 {value!r} 不在枚举 {list(rule['enum'])!r} 内"))
    if "pattern" in rule and isinstance(value, str):
        if not re.search(rule["pattern"], value):
            out.append(Violation("pattern", path,
                                 f"{value!r} 不匹配正则 {rule['pattern']!r}"))
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "min" in rule and value < rule["min"]:
            out.append(Violation("range", path,
                                 f"{value} 小于最小值 {rule['min']}"))
        if "max" in rule and value > rule["max"]:
            out.append(Violation("range", path,
                                 f"{value} 大于最大值 {rule['max']}"))
    if isinstance(value, (str, list)):
        if "min" in rule and len(value) < rule["min"]:
            out.append(Violation("range", path,
                                 f"长度 {len(value)} 小于最小值 {rule['min']}"))
        if "max" in rule and len(value) > rule["max"]:
            out.append(Violation("range", path,
                                 f"长度 {len(value)} 大于最大值 {rule['max']}"))
    if isinstance(value, list):
        if "min_items" in rule and len(value) < rule["min_items"]:
            out.append(Violation("range", path,
                                 f"元素数 {len(value)} 小于 min_items={rule['min_items']}"))
        if "max_items" in rule and len(value) > rule["max_items"]:
            out.append(Violation("range", path,
                                 f"元素数 {len(value)} 大于 max_items={rule['max_items']}"))
        if rule.get("unique"):
            seen = []
            for i, item in enumerate(value):
                if item in seen:
                    out.append(Violation("unique", path + f"[{i}]",
                                         f"元素 {item!r} 重复"))
                seen.append(item)
        items_rule = rule.get("items")
        if isinstance(items_rule, dict):
            for i, item in enumerate(value):
                out.extend(_check_value(f"{path}[{i}]", item, items_rule))
    return out


_CONSTRAINT_HINTS = {"type", "required", "enum"}


def _flatten_schema(schema: dict, prefix: str = ""):
    """把嵌套 schema 表展平为 (点分路径, 约束表)。

    判定规则：表含约束提示键（type / required / enum）或键全部是约束
    保留键 → 视为字段约束；否则视为中间节点，继续向下展平。
    """
    for key, rule in schema.items():
        path = f"{prefix}.{key}" if prefix else key
        is_constraint = (isinstance(rule, dict) and rule
                         and (set(rule) <= _CONSTRAINT_KEYS
                              or set(rule) & _CONSTRAINT_HINTS))
        if isinstance(rule, dict) and not is_constraint:
            yield from _flatten_schema(rule, path)
        else:
            yield path, rule if isinstance(rule, dict) else {}


def validate(data: dict, schema: dict) -> list[Violation]:
    """按 schema（TOML 解析结果）校验数据，返回违规列表。

    schema 形如（中文键按 TOML 规范加引号）::

        [title]
        type = "string"
        required = true
        min = 1

        ["项目"."负责人"]
        type = "string"
        pattern = "@"

    保留键：type / required / enum / min / max / pattern / min_items /
    max_items / items / unique；其余键会被忽略并告警。
    """
    violations: list[Violation] = []
    for path, rule in _flatten_schema(schema):
        if not isinstance(rule, dict):
            raise TOMLError(f"schema 中 {path!r} 的约束必须是表")
        unknown = set(rule) - _CONSTRAINT_KEYS
        if unknown:
            violations.append(Violation(
                "schema", path, f"忽略未知约束键：{'、'.join(sorted(unknown))}"))
        value = _get_at(data, path)
        if value is _MISSING:
            if rule.get("required"):
                violations.append(Violation("missing", path, "必填字段缺失"))
            continue
        violations.extend(_check_value(path, value, rule))
    return violations


# ---------- 摘要 ----------
def _preview(value, limit: int = 24) -> str:
    if isinstance(value, dict):
        return "table"
    if isinstance(value, list):
        return f"array（{len(value)} 项）"
    if isinstance(value, str):
        text = value if len(value) <= limit else value[:limit] + "…"
        return f'str = "{text}"'
    return f"{_type_name(value)} = {value!r}"


def summary(data: dict, max_depth: int = 6) -> str:
    """树状结构摘要（tree 风格）。"""
    lines: list[str] = []

    def walk(d: dict, prefix: str, depth: int) -> None:
        entries = list(d.items())
        for i, (key, value) in enumerate(entries):
            last = i == len(entries) - 1
            branch = "└── " if last else "├── "
            if isinstance(value, dict) and value and depth < max_depth:
                lines.append(f"{prefix}{branch}{key}（table，{len(value)} 键）")
                walk(value, prefix + ("    " if last else "│   "), depth + 1)
            elif isinstance(value, dict):
                lines.append(f"{prefix}{branch}{key}（table，{len(value)} 键，已达最大深度）")
            else:
                lines.append(f"{prefix}{branch}{key}: {_preview(value)}")

    walk(data, "", 0)
    total_keys = _count_keys(data)
    head = f"TOML 摘要：{total_keys} 个键（深度 {_depth(data)}）"
    return head + "\n" + "\n".join(lines)


def _count_keys(d: dict) -> int:
    n = 0
    for v in d.values():
        n += 1
        if isinstance(v, dict):
            n += _count_keys(v)
    return n


def _depth(d: dict) -> int:
    child = [0]
    for v in d.values():
        if isinstance(v, dict):
            child.append(_depth(v))
    return 1 + max(child)
