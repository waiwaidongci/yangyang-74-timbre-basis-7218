# 弦窗音源·数字管风琴采样补录分流

非负矩阵分解降维。核心算法为 **非负矩阵分解 NMF**。业务人员导入固定版本、启动后台计算、核对业务动作，并将复核通过的结果交给执行组。场景、数据字段、业务参数及演示剧本见 [DOMAIN.md](DOMAIN.md)。

## 启动

```sh
cp .env.example .env
docker compose up -d --build --wait
curl -fsS http://127.0.0.1:18243/api/health
docker compose exec -T backend python -m scripts.seed_demo
```

| 服务 | 职责 |
|---|---|
| gateway · Nginx | 本机 REST API 入口 `http://127.0.0.1:18243` |
| backend · Python 3.12 / FastAPI | 直连 `http://127.0.0.1:19243`，接口定义为 `/api/openapi.json` |
| worker · NumPy / SciPy / scikit-learn | 领取持久化计算单，在隔离进程计算并回写 |
| db · MySQL 8.0 | 本机直连 `127.0.0.1:17743`，保存数据版本、计算结果、复核与交接 |
| redis · Redis 7 | 排队唤醒、登录限流、进程心跳 |

环境变量见 `.env.example`。数据库与 Redis 使用命名卷。正常停服运行 `docker compose down`；清空本项目演示卷使用 `docker compose down -v`。演示账号为预置的本机测试账号。

| 角色 | 账号 | 密码 | 权限 |
|---|---|---|---|
| analyst | analyst@demo.local | Analyst-2026! | 查看导入版本和结果，创建数据版本与计算 |
| supervisor | supervisor@demo.local | Supervisor-2026! | 查看计算、复核、交接及审计 |
| viewer | viewer@demo.local | Viewer-2026! | 查看复核通过的结果，下载交接清单 |

## API 工作流

1. `POST /api/auth/login` 传入 `{"email":"analyst@demo.local","password":"Analyst-2026!"}`，从返回的 `token` 取 Bearer 令牌。
2. `GET /api/project` 获取字段、分组、可选参数与动作。用 `GET /api/datasets` 取演示版本，或向其 POST `{"name":"本班记录","rows":[...]}` 导入。每行含 `key`、`group` 和 `values`，同一版本内记录键唯一。同一批规范化内容复用已有版本。输入版本按规范化 JSON 原文保存，避免跨引擎重新编码浮点值。
3. `POST /api/runs` 发送 `{"dataset_id":1,"settings":{}}`，轮询 `GET /api/runs/{id}`。结果包括 `metrics` 与含 `key`、`action` 的 `items`。直接结果下载为 `GET /api/runs/{id}/results.csv`。
4. 以主管账号登录，`PUT /api/runs/{id}/review` 发送 `{"decision":"approved","note":"已核对留出样本与现场口径"}`。可用 `returned` 打回复核，重跑后再审。
5. `PUT /api/runs/{id}/release` 发送 `{"recipient":"下一班执行组","actions":[]}`。空动作列表表示交接全部，也可以填入结果中的动作代码。在 `GET /api/runs/{id}/release.csv` 下载交接清单，`GET /api/audit` 查询审计。

本地开发可在 `backend/` 创建虚拟环境、安装 `requirements.txt`，设置指向已有数据库和 Redis 的 `DATABASE_URL`、`REDIS_URL`、`JWT_SECRET`，分别运行 `uvicorn src.main:app --reload` 和 `python -m src.worker`。初次启动由 ORM 建表。业务算法与种子在 `src/domain/`，权限与计算状态枚举在 `src/constants/enums.py`，请求验证在 `src/schemas/` 和 `src/services/validation.py`。路由按数据版本、计算、复核及交接分组。

## 棚次版本与交接单领取

同名 `datasets.name` 的各版数据属于同一棚次；内容按规范化 JSON 的 SHA-256 去重，晚到补测以新版本导入，只改有差异的记录键。

- `GET /api/sessions` 与 `GET /api/sessions/{name}`：棚次版本谱系、每版计算/复核/交接状态，以及相邻版本按 `key` 对齐的差异键。
- `POST /api/runs/{run_id}/handover-claims`（兼容别名 `POST /api/runs/{run_id}/release/claim`、`POST /api/releases/{release_id}/claim`，可带 `Idempotency-Key` 或 body 的 `claim_key`）：录音棚领取第一张交接单。返回体与 `snapshot` 固化领单瞬间的版本戳（`version`：`dataset_id/name/sha256`）、全部补录条目、争议键与每条 `dispatch_state`。
- 与更新版本存在差异的补录键标记为 `withheld`（`dispatched=false`），即“有争议的那条先不派工”；其余条目为 `dispatch`，见 `snapshot.dispatch_keys`/`first_wave_keys`。`GET /api/handovers/{id}/csv` 下载清单，`?wave=first` 只导出首波派工条目；`GET /api/handovers/{id}`、`GET /api/runs/{run_id}/handover` 用于重试取回。
- 一个计算单至多开出一张交接单（`run_id` 唯一）。重复领取/重试一律返回同一行与同一份快照，不随新版签字改换内容；工时按领单时实际快照核。
- 签字边界：同一棚次的更新版本一旦有 `approved` 复核提交生效，旧计算单再领取第一张交接单（含既有 `PUT /api/runs/{id}/release` 入口）返回 `409 code=old_run_superseded_by_signed_session_version`；签字前已领到的单子不受影响。复核签字与领单临界区按棚次加进程锁与数据库行锁串行化。
- 现场批算口径：每批 128 条演示参考 + 2400 条候选，设备单位缩放（×1000、×10⁻⁶、×10⁻⁹ 等整体频带倍率）不影响归一化后的比例判定；`python -m scripts.batch_load_check` 复跑负载并断言单批 ≤300ms。也可 `POST /api/batches/analyze` 同步算一批，响应带 `elapsed_ms`。

本地无 Redis/MySQL 时，可设 `REDIS_URL=memory://` 使用进程内替身，并以 `DATABASE_URL=sqlite:///./desk.db` 运行；`JWT_SECRET` 缺省为仅用于本地演示的开发密钥。

许可协议见 [LICENSE](LICENSE)。
