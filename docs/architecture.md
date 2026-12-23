# 架构说明

下图展示了 demo（gitkills）项目的高层架构，包括用户入口、应用逻辑、数据存储以及开发交付链路之间的关系。

```mermaid
flowchart TB
    subgraph Client["客户端 / 开发者"]
        U["用户 / 开发者"]
        CLI["命令行 / Git 客户端"]
    end

    subgraph App["应用层"]
        WEB["Web / API 入口"]
        CORE["核心业务逻辑"]
    end

    subgraph Data["数据层"]
        DB[("结构化数据")]
        FS["文件 / 仓库存储"]
    end

    subgraph Delivery["交付与验证"]
        CI["CI 验证 (npm test)"]
        REPO["Git 仓库 (master 基线)"]
    end

    U --> WEB
    U --> CLI
    CLI --> REPO
    WEB --> CORE
    CORE --> DB
    CORE --> FS
    REPO --> CI
    CI --> REPO
    FS -.-> REPO
```

## 分层说明

| 层级 | 职责 |
| --- | --- |
| 客户端 / 开发者 | 通过 Web/API 或 Git 客户端访问系统，提交需求与代码变更。 |
| 应用层 | 提供统一入口，承载核心业务逻辑与流程编排。 |
| 数据层 | 保存结构化业务数据以及仓库文件等持久化内容。 |
| 交付与验证 | 基于基线分支进行变更验证（`npm test`），验证通过后由平台完成提交与推送。 |

> 说明：当前仓库处于初始化阶段，以上为项目的高层架构示意；随着具体模块落地，可继续补充组件级与部署级架构图。
