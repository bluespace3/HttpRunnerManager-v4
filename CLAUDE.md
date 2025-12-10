# HttpRunnerManager 架构文档

## 项目愿景
HttpRunnerManager 是一个基于 Django 和 HttpRunner 的 API 测试管理平台，旨在提供完整的 API 测试生命周期管理，包括测试用例管理、环境配置、定时任务执行和测试报告生成。

## 架构总览
- **前端**: Django 模板 + jQuery + Bootstrap
- **后端**: Django 3.2 框架
- **测试引擎**: HttpRunner 4.3.5
- **任务调度**: Celery + django-celery-beat
- **数据库**: SQLite (开发) / PostgreSQL (生产)
- **WebSocket**: dwebsocket (用于远程命令执行)

## 模块结构图
```mermaid
graph TD
    A["(根) HttpRunnerManager"] --> B["ApiManager"];
    A --> C["HttpRunnerManager"];
    A --> D["templates"];
    A --> E["static"];

    click B "./ApiManager/CLAUDE.md" "查看 ApiManager 模块文档"
    click C "./HttpRunnerManager/CLAUDE.md" "查看 HttpRunnerManager 模块文档"
```

## 模块索引

| 模块路径 | 职责描述 |
|---------|---------|
| [ApiManager](./ApiManager/CLAUDE.md) | 核心业务逻辑模块，包含模型、视图、任务和工具函数 |
| [HttpRunnerManager](./HttpRunnerManager/CLAUDE.md) | Django 项目配置模块，包含设置、URL 路由和 WSGI 配置 |

## 运行与开发
### 环境要求
- Python 3.10+
- Django 3.2.25
- HttpRunner 4.3.5
- Celery 5.3.6

### 启动步骤
1. 安装依赖: `pip install -r requirements.txt`
2. 数据库迁移: `python manage.py migrate`
3. 创建超级用户: `python manage.py createsuperuser`
4. 启动开发服务器: `python manage.py runserver`
5. 启动 Celery worker: `celery -A HttpRunnerManager worker --loglevel=info`

### 生产部署
- 使用 uWSGI + Nginx 部署
- 配置 PostgreSQL 数据库
- 设置 Celery Beat 定时任务

## 测试策略
当前项目缺乏完整的单元测试和集成测试。主要测试方式是通过 HttpRunner 执行 API 测试用例，测试结果存储在 TestReports 模型中。

测试用例以 YAML/JSON 格式存储，通过 Web 界面进行管理。支持单个用例执行、批量执行和定时任务执行。

## 编码规范
- Python 代码遵循 PEP 8 规范
- Django MTV 模式组织代码
- 前端使用 Bootstrap 4 样式
- API 请求数据使用 JSON 格式

## AI 使用指引
- 分析现有代码结构和依赖关系
- 识别潜在的安全问题（如硬编码密钥、CSRF 保护禁用）
- 建议测试覆盖改进方案
- 提供 Django 和 HttpRunner 最佳实践

## 变更记录 (Changelog)
- **2025-12-05**: 初始化架构文档，完成基础模块分析