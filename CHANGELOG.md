# 更新日志

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 格式,
版本号遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

## [0.1.1] - 2026-11-26

### 修复
- 最低支持版本统一为 Python 3.9，3.11+ 使用标准库 `tomllib`，低版本回退到内嵌 `tomli 2.2.1`
- 迁移到 src 布局，CI 改为构建并离线安装真实 wheel 后运行测试与干净环境 CLI 冒烟
- Ubuntu 固定为 24.04，确保 Python 3.9 在 CI 可用
- Windows 旧代码页环境下统一 UTF-8 输出，避免中文摘要崩溃
- 修正 README 的 Python 版本、安装命令、项目结构与测试数量
- 发布包保持零第三方运行时依赖，内嵌解析器 MIT 许可证随包分发

## [0.1.0] - 2026-11-21

### 新增
- 核心功能实现(纯标准库,零第三方依赖)
- CLI 命令行入口
- 21 个单元测试
- GitHub Actions 三系统 × 多版本 CI
- 中文 README 与 MIT 许可证

### 变更
- 补齐徽章、项目结构与本日志,与其他仓库文档标准统一
