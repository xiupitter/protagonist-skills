---
name: doc-api-caller
description: 基于项目根目录 doc 目录下的接口 markdown 文档，自动解析接口元数据并通过内置的 Python 或 Node.js 脚本真实发起 HTTP 请求，返回原始 JSON 结果。用于当用户需要调用商品、订单、仓库等后端接口进行查询时。
---

# Doc API Caller

## 适用场景

当用户需要**真实调用当前系统的后端接口**（例如查询商品、订单、仓库、成品档案等），并且项目根目录下的 `doc/` 目录已经存在对应的接口 Markdown 文档（每个 `.md` 文件描述一个接口，包括 URL、HTTP 方法、请求参数、示例 Body、Postman 信息等）时，使用此 Skill。

该 Skill 的目标：

- 从 `doc/` 目录中定位合适的接口文档
- 解析接口的**URL、HTTP 方法、请求头、请求体/查询参数示例**
- 明确向用户索要 **Cookie**（放入 HTTP Header）
- 在 **Python 脚本** 和 **Node.js 脚本** 之间二选一，实际发起 HTTP 请求
- 将接口返回的 **原始 JSON 字符串**（不做结构转换）返回给用户

## 总体流程

1. 在项目根目录的 `doc/` 目录中查找目标接口对应的 `.md` 文档。
2. 从文档中提取：业务说明、HTTP 方法、完整 URL、Headers 建议、请求参数示例。
3. 向用户获取运行时信息，**至少包含 Cookie 值**，以及必要的动态参数。
4. 在 Python 脚本 `scripts/doc_api_call.py` 与 Node.js 脚本 `scripts/doc_api_call.js` 中选择一个执行（默认 Python）。
5. 使用 Shell 工具在项目根目录执行脚本，将 URL、方法、Cookie、Headers、Body 作为命令行参数传入。
6. 读取脚本标准输出（stdout）作为接口返回的**原始 JSON 文本**，直接返回给用户（必要时可以额外给出简短说明，但不要修改 JSON 结构）。

## 使用步骤（给 Agent）

### 1. 定位接口文档（doc 目录）

1. 进入项目根目录，关注相对路径 `doc/`。
2. 根据用户的需求（如“成品档案列表”、“订单详情”、“仓库列表”等）：
   - 若用户直接给出了文档文件名（例如 `ProductArchivesController-Read-listProductArchives-api.md`），优先打开该文件。
   - 否则，在 `doc/` 目录下搜索所有 `.md`，根据：
     - `接口名称`
     - `业务说明`
     - Controller 名称
     - 章节标题（例如 “接口详情”、“Postman 调用信息”）
   来匹配最合适的接口文档。
3. 若有多个候选文档，可以列出 2~3 个最相关的文件名，让用户选择一个。

### 2. 从接口文档中提取请求信息

打开选定的 `.md` 文档，按以下要点提取信息（示例结构参考 `ProductArchivesController-Read-listProductArchives-api.md`）：

- **HTTP 方法**：例如一行中包含 `HTTP 方法：\`POST\``。
- **URL**：优先使用文档中给出的完整 URL，例如 `URL：\`https://api.test.com/productArchives/page\``。
- **Headers 建议**：
  - 从类似“Headers”“Postman 调用信息”小节中提取，通常包括：
    - `Content-Type: application/json`
    - `Cookie: <登录态 Cookie>` 或 `Authorization: Bearer <token>`
- **请求体/查询参数示例**：
  - 对于 `POST`/`PUT` 等有 Body 的接口，文档通常会有一个 JSON 示例；
  - 对于 `GET` 接口，则可能有查询参数说明表或示例 URL。

提取完成后，构造一个**待发送请求的草稿**（不必立刻发出），方便下一步与用户确认：

- 方法：如 `POST`
- URL：如 `https://api.test.com/productArchives/page`
- Headers：至少包含 `Content-Type: application/json`，以及将来要放 Cookie 的位置
- Body 或 Query 参数：以文档中的 JSON 示例为基础，可根据用户输入进行调整

### 3. 向用户收集运行时信息（特别是 Cookie）

在真正调用接口之前，**必须向用户索要 Cookie 值**，并将其放到 HTTP Header 中：

- 明确向用户提问：
  - “请提供当前环境可用的登录态 Cookie 字符串（原样复制浏览器请求里的 Cookie 字段）。”
- 将用户提供的 Cookie 原样用作 Header：
  - `Cookie: <用户提供的 Cookie>`

同时，根据接口的请求参数情况，询问用户是否需要覆盖示例中的某些字段，例如：

- 分页参数：`currentPage`、`pageSize`
- 查询条件：如 `tenantId`、`productCodeList`、`status` 等

若用户未给出某些可选字段，可以使用文档中的示例值或留空（取决于业务需要）；对于标记为“是否必填 = 是”的字段，优先向用户确认。

### 4. 选择调用脚本（Python 或 Node.js）

本 Skill 提供两个脚本，功能等价，仅运行环境不同：

- **默认脚本（推荐）**：Python 版本 `scripts/doc_api_call.py`
  - 使用 Python 标准库进行 HTTP 调用，无需额外三方依赖。
- **备选脚本**：Node.js 版本 `scripts/doc_api_call.js`
  - 使用 Node.js（推荐 Node 18+，支持内置 `fetch`）。

**选择策略：**

- 若用户没有指定，默认使用 **Python 脚本**。
- 若用户明确表示“希望通过 Node/JS 调用”、“希望用 JavaScript 脚本”，则选择 **Node.js 脚本**。

脚本的相对路径均以项目根目录为基准：

- Python：`.cursor/skills/doc-api-caller/scripts/doc_api_call.py`
- Node：`.cursor/skills/doc-api-caller/scripts/doc_api_call.js`

### 5. 通过脚本发起 HTTP 请求

构造好请求信息和 Cookie 后，通过 Shell 工具在**项目根目录**执行脚本。

#### 5.1 使用 Python 脚本（默认）

命令行参数约定见下文“脚本接口约定”，典型调用形式如下（示例）。为减少在不同 Shell（尤其是 PowerShell）中的转义问题，**优先使用 `--header` 追加简单 Header，避免用 `--headers` 传 JSON**：

```bash
python .cursor/skills/doc-api-caller/scripts/doc_api_call.py \
  --url "https://api.test.com/productArchives/page" \
  --method POST \
  --cookie "<用户提供的 Cookie 字符串>" \
  --header "Content-Type: application/json" \
  --body '{"currentPage":1,"pageSize":20,"query":{"tenantId":"1555...","status":"ENABLED"}}'
```

注意：

- `--body` 需要是一个**合法的 JSON 字符串**；在 PowerShell 中推荐整体用单引号包裹，例如：`--body '{\"currentPage\":1,...}'`，以减少转义复杂度。
- 如无特殊需求，可以**不传 `--header` / `--headers`**，脚本在存在 `--body` 时会自动补充 `Content-Type: application/json`。
- 脚本的标准输出（stdout）为服务端响应的原始文本（通常是 JSON），标准错误（stderr）仅用于错误信息。

#### 5.2 使用 Node.js 脚本（可选）

在安装了 Node.js 且运行环境支持 `node` 命令的前提下，可以使用：

```bash
node .cursor/skills/doc-api-caller/scripts/doc_api_call.js \
  --url "https://api.test.com/productArchives/page" \
  --method POST \
  --cookie "<用户提供的 Cookie 字符串>" \
  --header "Content-Type: application/json" \
  --body '{"currentPage":1,"pageSize":20,"query":{"tenantId":"1555...","status":"ENABLED"}}'
```

同样地：

- stdout 为接口返回的原始文本（通常是 JSON）。
- stderr 仅打印错误信息。

### 6. 将返回结果提供给用户

脚本执行成功时：

- 读取脚本的 **标准输出** 作为接口返回结果；
- 将这段文本视作**原始 JSON 字符串**返回给用户，不改变字段名、不包一层新的结构。

你可以额外补充一段简短说明，例如：

- “上面是服务端返回的原始 JSON。若需要我可以再帮你解析其中的某些字段。”

但**不要修改 JSON 本身**。

若脚本执行失败（非 2xx 响应或脚本异常）：

- 可以将 stderr 中的错误信息一并返回给用户，并说明调用失败的原因（HTTP 状态码、响应体等）。

## 脚本接口约定

### Python 脚本：scripts/doc_api_call.py

**位置**：`.cursor/skills/doc-api-caller/scripts/doc_api_call.py`

**依赖**：

- 使用 Python 标准库（`argparse`、`json`、`urllib` 等），无需额外安装第三方库。

**命令行参数**：

- `--url`（必填）：完整请求 URL，例如 `https://api.test.com/productArchives/page`。
- `--method`（可选）：HTTP 方法，默认 `GET`，常用如 `GET` / `POST` / `PUT` / `DELETE`。
- `--cookie`（可选但推荐）：登录态 Cookie 字符串，会自动加入到请求 Header 的 `Cookie` 字段。
- `--header`（可选，可多次）：追加简单 Header，格式为 `"Key: Value"` 或 `"Key=Value"`，例如 `--header "Content-Type: application/json"`。推荐优先使用此方式，避免在不同 Shell 中处理 JSON 转义。
- `--headers`（可选，兼容旧用法）：JSON 字符串形式的额外 Header 键值对，例如 `'{"Content-Type":"application/json"}'`。在 PowerShell 中更容易出现转义错误，**不再推荐作为首选方案**。
- `--body`（可选）：JSON 字符串形式的请求体内容（适用于 `POST` / `PUT` 等），脚本会按字节发送。
- `--timeout`（可选）：超时时间（秒），默认 30。

**行为**：

1. 合并 Header：
   - 如果传入了 `--cookie`，设置 `Cookie` 头；
   - 解析 `--headers` 的 JSON 并合并；
   - 若存在 `--body` 且未指定 `Content-Type`，自动设置为 `application/json`。
2. 使用 `urllib.request` 发起 HTTP 请求：
   - 若有 `--body`，按字节发送请求体；
   - 支持 HTTPS。
3. 对于 2xx 响应：
   - 将响应体全文以 UTF-8 文本形式打印到 stdout。
4. 对于非 2xx 响应或异常：
   - 将错误信息和响应体（若有）打印到 stderr，并以非 0 退出码退出。

### Node.js 脚本：scripts/doc_api_call.js

**位置**：`.cursor/skills/doc-api-caller/scripts/doc_api_call.js`

**依赖**：

- 推荐 Node.js 18+，使用内置 `fetch`。
- 不额外依赖 npm 包。

**命令行参数**（与 Python 版本保持一致）：

- `--url`（必填）
- `--method`（可选，默认 `GET`）
- `--cookie`（可选但推荐）
- `--headers`（可选，JSON 字符串）
- `--body`（可选，JSON 字符串）
- `--timeout`（可选，毫秒，若未传则使用缺省超时）

**行为**：

1. 解析命令行参数并构造请求配置对象。
2. 合并 Header（含 `Cookie` 与额外 JSON Header，按需补充 `Content-Type: application/json`）。
3. 使用 `fetch` 发起 HTTP 请求。
4. 对于成功响应（2xx）：
   - 读取响应文本并打印到 stdout。
5. 对于非 2xx 响应或异常：
   - 将错误信息打印到 stderr，并以非 0 退出码退出。

## doc 目录中文档解析建议

为了在 `doc/` 目录中快速找到可用于“查询”的接口，可以：

- 优先匹配以下关键词：
  - “列表”、“分页”、“查询”、“详情”、“Read” 等；
  - Controller 名称中带有 `Query` / `Page` 的方法。
- 结合文档结构：
  - 标题类似 `## 成品档案接口文档 - ProductArchivesController - listProductArchives（Read）`；
  - “接口类型：Read（分页查询成品档案列表）”；
  - “Postman 调用信息”中给出的 Method / URL / Headers。

在多个候选接口中，优先选择：

- 业务说明与用户需求最贴近的那一个；
- HTTP 方法、URL 更明确、示例更完整的文档。

## 总结

使用本 Skill 时，请始终遵守以下要点：

1. **必须从 `doc/` 目录中选定一个具体接口文档**，不凭空猜测 URL 和参数。
2. **必须向用户索要 Cookie 值，并放入请求 Header 中**。
3. 在 Python 与 Node.js 脚本之间**二选一**发起真实 HTTP 请求，默认使用 Python。
4. 将脚本 stdout 视为接口返回的**原始 JSON 字符串**返回给用户，不改变结构。

