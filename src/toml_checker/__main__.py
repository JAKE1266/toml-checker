"""命令行入口：

    python -m toml_checker check app.toml                    # 仅语法校验
    python -m toml_checker check app.toml --schema schema.toml
    python -m toml_checker summary app.toml
    python -m toml_checker get app.toml 项目.名称
"""
from __future__ import annotations

import argparse
import sys

from . import __version__
from .core import TOMLError, load_file, load_text, summary, validate


def _configure_standard_streams() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")


def main(argv=None) -> int:
    _configure_standard_streams()
    ap = argparse.ArgumentParser(prog="toml-checker", description="TOML 语法校验、schema 校验与结构摘要")
    ap.add_argument("--version", action="version", version=f"toml-checker {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("check", help="语法校验（可选叠加 schema 校验）")
    sp.add_argument("file", help="TOML 文件")
    sp.add_argument("--schema", help="schema TOML 文件（[路径] 表 = 字段约束）")

    sp = sub.add_parser("summary", help="树状结构摘要")
    sp.add_argument("file")
    sp.add_argument("--max-depth", type=int, default=6)

    sp = sub.add_parser("get", help="按点分路径取值")
    sp.add_argument("file")
    sp.add_argument("path", help="点分路径，如 项目.名称")

    args = ap.parse_args(argv)
    try:
        data = load_file(args.file)
    except TOMLError as e:
        print(f"✗ 语法错误：{e}", file=sys.stderr)
        return 1

    if args.cmd == "check":
        print(f"✓ 语法合法（{args.file}）")
        if args.schema:
            try:
                schema = load_file(args.schema)
            except TOMLError as e:
                print(f"✗ schema 语法错误：{e}", file=sys.stderr)
                return 1
            violations = validate(data, schema)
            if violations:
                print(f"✗ 违规 {len(violations)} 处：")
                for v in violations:
                    print(f"  {v}")
                return 1
            print("✓ schema 校验通过")
        return 0

    if args.cmd == "summary":
        print(summary(data, max_depth=args.max_depth))
        return 0

    # get
    cur = data
    for part in args.path.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            print(f"✗ 路径不存在：{args.path}", file=sys.stderr)
            return 1
    if isinstance(cur, dict):
        print(f"table（{len(cur)} 键）")
    elif isinstance(cur, list):
        print(f"array（{len(cur)} 项）")
    else:
        print(cur)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
