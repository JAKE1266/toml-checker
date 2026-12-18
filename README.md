> **已并入 [pykit](https://github.com/JAKE1266/pykit)，请使用 pykit toml-checker** — 本仓库保留为历史参考。

# toml-checker

![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Tests](https://img.shields.io/badge/tests-23%20passing-success)
![Dependencies](https://img.shields.io/badge/dependencies-0-brightgreen)
![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey)

TOML 校验与摘要工具 —— Python 3.11+ 使用标准库 `tomllib`，Python 3.9/3.10 使用内嵌 `tomli`，零第三方运行时依赖。

- **语法校验**：错误信息带行列定位（来自 tomllib，原文直出）
- **schema 校验**：schema 本身也是 TOML —— 每个 `[路径]` 表定义字段约束，
  支持类型、必填、枚举、区间、正则、数组元素约束与唯一性
- **结构摘要**：tree 风格列出所有键的类型与预览，一眼看清配置全貌
- **取值查询**：`get 项目.名称` 按点分路径取值，方便脚本取配置项
- **中文友好**：约束描述、违规输出全中文；对 TOML 的中文键加引号规范有明确提示

依赖：Python ≥ 3.9，无第三方包。`tomli 2.2.1` 已内嵌在 `src/toml_checker/_vendor/tomli/`，其 MIT 许可证随包分发。

## 安装

```bash
python -m pip install .
toml-checker --help
```

## 真实运行示例

配置 `samples/app.toml` + 约束 `samples/schema.toml`：

```console
$ python -m toml_checker check samples/app.toml --schema samples/schema.toml
✓ 语法合法（samples/app.toml）
✓ schema 校验通过
```

违规时（`title` 写成数字、版本超上限、标签重复）：

```console
$ python -m toml_checker check demo_bad.toml --schema samples/schema.toml
✓ 语法合法（demo_bad.toml）
✗ 违规 3 处：
  [type] title：期望 string，实际 integer
  [range] version：99 大于最大值 10
  [unique] tags[1]：元素 'OK' 重复
（exit code 1）
```

结构摘要：

```console
$ python -m toml_checker summary samples/app.toml
TOML 摘要：9 个键（深度 2）
├── title: str = "演示配置"
├── version: integer = 3
├── rate: float = 0.8
├── enabled: boolean = True
├── tags: array（3 项）
└── 项目（table，3 键）
    ├── 名称: str = "浙里"
    ├── 负责人: str = "dev@example.com"
    └── 数量: integer = 5

$ python -m toml_checker get samples/app.toml 项目.名称
浙里
```

## schema 写法

schema 也是 TOML，`[路径]` 表 = 字段约束，路径逐层拼接（中文键记得加引号）：

```toml
[title]
type = "string"      # string/integer/float/number/boolean/datetime/array/table
required = true      # 缺失时报 missing
min = 2              # 数值下限 或 字符串/数组最小长度

[tags]
type = "array"
unique = true        # 数组元素不重复

[tags.items]         # 数组元素约束
type = "string"
pattern = "^[a-z]+$"

["项目"."负责人"]     # 嵌套路径
type = "string"
pattern = "@"
```

违规分类：`missing`（必填缺失）/ `type`（类型不符）/ `range`（区间越界）/
`enum`（枚举外）/ `pattern`（正则不匹配）/ `unique`（数组重复）/ `schema`（约束本身写错）。

## 作为库使用

```python
from toml_checker import load_text, validate

data = load_text('title = "demo"\nversion = 2\n')
schema = load_text('[title]\ntype = "string"\nmin = 2\n\n[version]\ntype = "integer"\nmax = 1\n')
for v in validate(data, schema):
    print(v.kind, v.path, v.message)
# range version 2 大于最大值 1
```

## 设计取舍

- **schema 用 TOML 写**：被校验的人与写约束的人说同一种语言，不需要再学 JSON Schema
- **类型不符短路**：类型不对时跳过后续比较，避免 `min/max` 对错误类型误报
- **展平判定**：嵌套 schema 表自动展平为点分路径；含 `type/required/enum` 的表视为
  字段约束，否则视为中间节点——混写会在输出中以 `schema` 类违规提示
- **零依赖**：`pip install toml-checker` 不拉任何包

## 运行测试

```bash
python -m pip install .
python -m pip install build
python -m unittest discover -s tests -v
python -m build
python tests/smoke_installed.py
# Ran 23 tests ... OK
```


## 📁 项目结构

```
toml-checker/
├── LICENSE
├── pyproject.toml
├── samples/
├── src/toml_checker/
│   ├── _vendor/tomli/         # Python 3.9/3.10 的内嵌解析器与许可证
│   ├── core.py
│   └── __main__.py
├── tests/                     # 23 个测试与 wheel 安装冒烟
└── README.md
```

## License

MIT。内嵌 `tomli` 同样采用 MIT 许可证，版权归 Taneli Hukkinen 所有。
