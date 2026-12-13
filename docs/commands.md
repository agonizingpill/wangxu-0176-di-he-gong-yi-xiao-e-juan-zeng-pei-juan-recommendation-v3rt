# 滴合 · 公益小额捐赠配捐推荐接口字段

`POST /login` 接收 role 和 password，取返回的 token 写入 `Authorization: Bearer <token>`。默认会话一小时。`GET /catalog` 列出请求字段。输入不接受多余字段。`list` 是非空字符串的数组，可为空数组。`dict` 是 JSON 对象。时间值由上游提供，示例按同一业务时间基准重放。

`POST /actions/<命令>` 支持可选的 `Idempotency-Key` 与十进制版本头 `If-Match`。同一角色的请求号不可更换内容，重试返回首次提交的回执。读取最新值请查 `GET /records/<表名>?id=<主键>`。省略 id 返回分页结果，支持 limit、after 偏移和 URL 编码的 where 等值过滤 JSON。`GET /history/<表名>?id=<主键>&after=0` 返回版本序列。`GET /changes?after=0` 返回字段差异，后续传入 cursor。viewer 可查当前记录、历史和变更。

### 赞助池拨款

`POST /actions/sponsor`

请求字段为 fund (str)，cause (str)，budget (int)，ratio (int)，ceiling (int)。首字段 `fund` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注frozen、paid、free。

常见拒绝代码包括 `cause_locked`、`donor_cap_in_use`、`committed_budget`。

```json
{
  "fund": "F",
  "cause": "教育",
  "budget": 1000,
  "ratio": 150,
  "ceiling": 800
}
```

### 小额捐赠意向

`POST /actions/pledge`

请求字段为 gift (str)，donor (str)，topics (list)，cents (int)。首字段 `gift` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注原始字段。

常见拒绝代码包括 `invalid_pledge`、`repeated_cause`、`donor_locked`、`gift_locked`。

```json
{
  "gift": "D",
  "donor": "林",
  "topics": [
    "助老",
    "教育"
  ],
  "cents": 600
}
```

### 配捐增益排序

`POST /actions/recommend`

请求字段为 quote (str)，gift (str)。首字段 `quote` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注ranking、grants、gift_rev。

常见拒绝代码包括 `quote_identity`、`already_matched`。

```json
{
  "quote": "Q",
  "gift": "D"
}
```

### 配捐预占

`POST /actions/freeze`

请求字段为 hold_id (str)，quote (str)，fund (str)。首字段 `hold_id` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注donor、gift、amount、phase。

常见拒绝代码包括 `not_offered`、`gift_updated`、`gift_locked`、`refresh_funds`。

```json
{
  "hold_id": "H",
  "quote": "Q",
  "fund": "F"
}
```

### 到账核销

`POST /actions/reconcile`

请求字段为 receipt (str)，hold_id (str)，received (int)。首字段 `receipt` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注outcome。

常见拒绝代码包括 `not_pending`、`amount_mismatch`。

```json
{
  "receipt": "R",
  "hold_id": "H",
  "received": 0
}
```

## 关联写入

`GET /effects/<表名>?id=<主键>&rev=<版本>` 查询同一命令写入的全部行。`before` 为 0 时代表新记录，`superseded` 表示查询时该版本已被后续业务覆盖。
