# 初始数据库架构

首次运行由 FastAPI 启动流程调用 SQLAlchemy metadata 建立数据库。表定义位于 src/models/，同时适用于本项目的 Compose 数据库。

| 表 | 持久化内容 |
|---|---|
| datasets | 不可变导入快照，规范化行的 SHA-256 唯一 |
| runs | 数据版本和计算参数、队列状态、结果或错误 |
| reviews | 每个计算单一条签审，含签审人、意见和结论 |
| releases | 每个计算单一份交接，含收件组和筛选动作 |
| audit | 计算及业务变更的追溯记录 |

数据库使用命名卷。保存数据时用 docker compose down 停止系统，恢复运行会复用命名卷。只有确定要清空本地数据时才使用 docker compose down -v。
