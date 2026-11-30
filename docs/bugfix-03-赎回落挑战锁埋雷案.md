# 卷宗 · 赎回落挑战锁埋雷案（bridgeguard-bugfix-03）

- 缺陷标题：赎回落挑战锁埋雷
- 缺陷定性：赎回入账漏检挑战锁仍 posted 致账实漂移
- 埋雷点：赎回服务与挑战期服务跨文件跳过挑战锁仍 posted
- 类目：其它垂类行业 · 多链铸造赎回对账
- 修链类目锁：其它垂类，不越界动跨链修包鉴权
- 修复枪：bridgeguard-bugfix-03

## 口径声明 · 赎回落挑战锁修复口径

本修包**只落甲侧**：无挑战锁仍入账时整笔拒写，赎回正式册零增。

- 甲侧（已落）：`POST /api/xchain/redeem-books/post` 落库同窗核验挑战锁——锁须存在、`status='active'`、且 `intent_id` 与赎回意图一致；任一不满足整笔 409 回滚，`redeem_books` 正式册零增。
- 乙侧（未落，且不得拼缝）：无锁入账意图只落影子赎草案、锁生效后升正。本修包不启用乙侧，不与甲侧双写拼接。
- 禁：无锁 posted；禁赎册叠绿；禁只改过账色而不把挑战锁校验写回赎册落库。

## 埋雷侧分服务修（不一气救齐三红）

| 文件 | 修复 |
| --- | --- |
| `backend/policies.py` | 新增 `require_challenge_for_redeem`（锁存在 + active + 本意图同键核验）与 `redeem_challenge_state`（active/cleared/foreign/missing 锁态） |
| `backend/redeems_svc.py` | 入账同窗调用 `require_challenge_for_redeem`；失败整笔回滚；读视图附 `challenge_state / lock_ok / effective_status`，无锁 posted 不再映成已过账 |
| `backend/challenges_svc.py` | 开挑战期补意图阶段闸（`locked/minting/redeeming`），堵草案意图跨文件跳锁入口 |
| `backend/paint_03.py` | 页灯按锁态核账：`drift_count>0` 见红「账实漂移」，`should_block` 随账实漂移置真 |
| `backend/dashboard_svc.py` | `posted_redeems` 只计有本意图 active 锁的入账；新增 `unbacked_posted_redeems` 漂移计数 |
| `backend/reconcile_svc.py` | 对账跑批并入无锁 posted 漂移；命中置 `drift` 状态并回报 `unbacked_posted_redeems` |
| `backend/history_svc.py` | 新增 `GET /api/history/redeem-drift`：沿革服务回看无锁 posted 账实漂移 |
| `backend/audit_svc.py` | 新增 `GET /api/audit/redeem-ledger`：审计视角逐笔附锁态，无锁 posted 显 `unbacked` |

## 并发位 · 修链redeem_skip_chal争用

- 争用键：`修链redeem_skip_chal争用`
- 语义：入账写路径先取争用键，持锁方独占写入；取锁失败方 409 整笔拒写、零正式改。写毕（无论提交或回滚）释放争用键，`lock_events` 可回看 acquire/release 序列。
- 压测：`duel_bug_redeem_skip_chal`（两轮争用，败方均零正式改）。
- 本口径另起，不与甲/乙写路径口径混句。

## 修链赎账补页

- 只叙：挑战锁被跳过时赎回仍 posted，导致账实漂移。
- 本页不并入释放路径话术；释放链路口径不在本卷展开。
- 赎册附锁态截图：见下「锁态快照」。

## 挑战期戳与赎回册索引

- 挑战期戳：`challenge_locks.started_at / ends_at`，核验取 `status='active'` 且 `intent_id` 同键。
- 赎回册索引：`redeem_books.challenge_lock_id → challenge_locks.id`，`redeem_books.intent_id → lock_intents.id`。
- 漂移判据：`redeem_books.status='posted' AND NOT EXISTS(本意图 active 挑战锁)`。

## 锁态快照（复现夹具 `fixtures/redeem_skip_chal.json`）

- `challenge_lock_required = true`
- `formal_redeem_delta_without_lock = 0`
- `forbidden_state = 无挑战锁 posted`
- 夹具内 `RDM-BUG03-FAKE-*`：意图 3 的赎回册挂在意图 1 的挑战锁上、历史 posted —— 复现「无锁仍过账」假绿。

## 红测闭环（先见红，后动刀）

| 轨 | 文件 | 初始 | 修复后 |
| --- | --- | --- | --- |
| 甲 无挑战锁仍 posted 赎回 | `tests/bug_redeem_skip_chal_red.py` | 3 failed | 3 passed |
| 乙 无锁赎映成已过账假绿 | `tests/bug_redeem_skip_chal_fake.py` | 4 failed | 4 passed |
| 丙 并发双路抢争用键 | `tests/bug_redeem_skip_chal_race.py` | 2 failed | 3 passed |

`pytest.ini` 增补 `python_files = test_*.py bug_*.py` 以纳入三条跨链轨；`pytest -q` 全绿 18 passed。

## 跨链消缺五页核销

| 页 | 视图文件 | 核销点 |
| --- | --- | --- |
| 赎回过账页 | `frontend/js/views/redeems_view.js` | 附锁态列与漂移提示，`effective_status` 显 unbacked |
| 挑战期锁页 | `frontend/js/views/challenges_view.js` | 显锁号/意图，非 active 置红标 |
| 对账跑批页 | `frontend/js/views/reconcile_view.js` | 显对账差异与 drift 状态 |
| 中继节点页 | `frontend/js/views/relayers_view.js` | 显中继码/桥/状态核销 |
| 铸造凭证页 | `frontend/js/views/mints_view.js` | 显凭证/意图，非正式或非 active 置红标 |

`frontend/js/paint_overlay.js` 同步按后端锁态取灯，禁前端硬编码叠绿。

## 修链夜巡 · 赎账过账台

- 夜班纸只挂本修卷（赎回落挑战锁埋雷案），不与他卷并纸。
- 恢复挑战锁校验与入账同窗：校验在写事务内完成，失败回滚，无「先 posted 后补校验」窗口。
- 禁删注释齐绿式糊弄：本次为删除注释式的两张 `pass` 占位已替换为实闸（`challenges_svc` 意图阶段闸、赎回锁核验），并非仅改过账色。

## 桥卫修缺札23

- 旗标与绑证埋雷同窗：页灯 `chip/aligned/drift`、赎回册 `lock_ok`、沿革 `redeem-drift` 同窗核账，非各页各口径。
- 不粘桥态邻句：本札只叙赎回挑战锁口径，不并入桥状态旁句。

## 修复完成定义对照

- 赎回落挑战锁埋雷：已修，校验写回赎册落库。
- 无锁败方禁过账：争用键败方 409 零正式改；无锁入账 409 零正式改。
- 账实漂移可见：总览/对账/沿革/审计/页灯一致见 `unbacked/drift`，漂移时见红。
