from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def run(command, *, cwd: Path, expect: int = 0) -> subprocess.CompletedProcess:
    result = subprocess.run(
        [str(item) for item in command],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != expect:
        raise RuntimeError(
            "Command failed: {}\nexit={}\n{}\n{}".format(
                " ".join(str(item) for item in command),
                result.returncode,
                result.stdout,
                result.stderr,
            )
        )
    return result


def main() -> int:
    wheels = sorted((ROOT / "dist").glob("toml_checker-*.whl"))
    if len(wheels) != 1:
        raise RuntimeError("Expected exactly one toml-checker wheel in dist/, found {}".format(len(wheels)))
    wheel = wheels[0].resolve()

    with zipfile.ZipFile(wheel) as archive:
        names = set(archive.namelist())
        required = {
            "toml_checker/core.py",
            "toml_checker/_vendor/tomli/__init__.py",
            "toml_checker/_vendor/tomli/_parser.py",
            "toml_checker/_vendor/tomli/LICENSE",
        }
        if not required.issubset(names):
            raise RuntimeError("Wheel is missing toml-checker or vendored tomli: {}".format(required - names))
        metadata_name = next(name for name in names if name.endswith(".dist-info/METADATA"))
        metadata = archive.read(metadata_name).decode("utf-8")
        requirements = [line for line in metadata.splitlines() if line.startswith("Requires-Dist:")]
        if requirements:
            raise RuntimeError("Wheel must not declare runtime dependencies: {}".format(requirements))

    with tempfile.TemporaryDirectory() as temp:
        base = Path(temp)
        work = base / "work"
        work.mkdir()
        venv = base / "venv"
        scripts = venv / ("Scripts" if os.name == "nt" else "bin")
        python = scripts / ("python.exe" if os.name == "nt" else "python")
        executable = scripts / ("toml-checker.exe" if os.name == "nt" else "toml-checker")

        run([sys.executable, "-m", "venv", str(venv)], cwd=work)
        run([python, "-m", "pip", "install", "--no-index", "--no-deps", wheel], cwd=work)

        module_info = run(
            [python, "-c", "import toml_checker; from toml_checker._vendor import tomli; print(toml_checker.__file__); print(tomli.__file__); print(toml_checker.__version__); print(tomli.__version__)"],
            cwd=work,
        ).stdout.splitlines()
        if len(module_info) != 4 or any("site-packages" not in line for line in module_info[:2]):
            raise RuntimeError("Installed modules did not resolve from the clean virtual environment")
        if module_info[2].strip() != "0.1.1" or module_info[3].strip() != "2.2.1":
            raise RuntimeError("Installed package versions are incorrect: {}".format(module_info[2:]))

        version = run([executable, "--version"], cwd=work).stdout.strip()
        if version != "toml-checker 0.1.1":
            raise RuntimeError("Console script version mismatch: {}".format(version))
        help_text = run([executable, "--help"], cwd=work).stdout
        if "check" not in help_text or "summary" not in help_text or "get" not in help_text:
            raise RuntimeError("Console script help output is incomplete")

        app = work / "app.toml"
        schema = work / "schema.toml"
        bad = work / "bad.toml"
        app.write_text('title = "演示配置"\nversion = 3\n\n["项目"]\n"名称" = "浙里"\n', encoding="utf-8")
        schema.write_text('[title]\ntype = "string"\nrequired = true\nmin = 2\n\n[version]\ntype = "integer"\nmax = 10\n', encoding="utf-8")
        bad.write_text('title = 123\nversion = 99\n', encoding="utf-8")

        checked = run([executable, "check", app, "--schema", schema], cwd=work).stdout
        if "语法合法" not in checked or "schema 校验通过" not in checked:
            raise RuntimeError("Installed CLI did not validate the sample configuration")
        tree = run([executable, "summary", app], cwd=work).stdout
        if "TOML 摘要" not in tree or "演示配置" not in tree:
            raise RuntimeError("Installed CLI did not render the configuration summary")
        value = run([executable, "get", app, "项目.名称"], cwd=work).stdout.strip()
        if value != "浙里":
            raise RuntimeError("Installed CLI returned an incorrect value: {!r}".format(value))
        violation = run([executable, "check", bad, "--schema", schema], cwd=work, expect=1).stdout
        if "[type] title" not in violation or "[range] version" not in violation:
            raise RuntimeError("Installed CLI did not report schema violations")

    print("Installed wheel smoke test: PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
