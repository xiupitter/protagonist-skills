---
name: controller-api-doc-generator
description: Generate detailed Chinese Markdown API documentation for backend controller endpoints by analyzing controller code. Each endpoint generates one .md file named <ControllerName>-Read/Write-<MethodName>-api.md. Includes business domain, endpoint functionality, request/response parameters with required flags and enum options, Postman request signatures, and call examples. Output to project root doc directory.
---

# Controller 接口详细文档生成器

## 使用场景

- 当用户提到需要“生成 controller 接口文档”“接口详细说明”“Postman 文档”“接口 markdown 文档”等。
- 当用户在当前项目中给出一个或多个 controller 类（通常是 Spring MVC / Spring Web 的 `*Controller`），希望自动生成接口文档。
- 当用户想要把接口信息整理为可直接在 Postman 中使用的签名和调用示例。

## 总体目标

1. 自动分析指定 controller 及其相关代码，生成 **高质量中文接口文档（Markdown）**。
2. 文档需要包含：
   - 接口所属业务域与整体说明
   - 每个接口的详细功能描述（接口做什么、在哪个业务场景下使用）
   - 入参/出参字段说明：字段含义、类型、是否必填、备注
   - 如果有枚举字段，列出所有可选枚举值及其含义
   - 对应的 **Postman 请求签名**（URL、HTTP Method、Headers、Body/query/path 参数结构）
   - 若干典型调用样例（请求示例与响应示例）
3. 生成的文档以 `.md` 格式输出到项目根目录下的 `doc` 目录中。**每个接口必须单独生成一个 md 文档**，文件名为 `doc/<ControllerName>-<ReadOrWrite>-<MethodName>-api.md`，禁止使用按 controller 汇总的 `doc/<ControllerName>-api.md` 格式。

## 工作流程

### 1. 收集输入

1.1 确认以下信息：

- 用户希望生成文档的 controller 类或接口路径：
  - 可以是一个或多个具体文件（例如 `ProductController.java`）。
  - 也可以是某个目录（例如 `metadata-interface/src/main/java/com/zbycorp/metadata/web/`）。
  - 要求用户给到具体接口方法级别。
- Postman 使用的 **基础域名 / base URL**（例如 `https://api.example.com`）。

1.2 如果用户未在问题中提供 base URL：

- 使用 `AskQuestion` 工具或自然语言对话，明确询问：
  - “请提供接口在 Postman 中使用的基础域名（例如 `https://api.xxx.com`），我会把它写入文档。”
- 在拿到 base URL 之前，不要输出最终文档，只能先进行代码分析或准备草稿。
- 如果用户不输入，直接用占位符代替`${baseUrl}`

### 2. 定位并分析 controller 代码

2.1 定位文件：

- 使用 `Glob` / `Grep` / `SemanticSearch` / `Read` 等工具，在项目中查找用户指定的 controller 文件或目录。
- 优先匹配：
  - 路径包含 `controller` / `web` / `rest` / `resource` 的 Java（或其他后端语言）文件。
  - 文件名以 `Controller` 结尾的类。

2.2 分析 controller 类：

- 识别类级别注解，例如：
  - `@RestController`、`@Controller`
  - `@RequestMapping`（提取类级别 path 前缀）
  - 其他与权限、版本、模块相关的注解（如 `@PreAuthorize`、`@Api`、`@Tag` 等）。
- 提取类信息：
  - 完整类名（带包路径）
  - 所属业务模块/包（可以根据包名和注释进行合理推断）
  - 类级别描述（若有注释或 Swagger/OpenAPI 注解）。

2.3 分析 controller 方法：

- 对于每个公开的接口方法，识别方法级别注解，例如：
  - `@GetMapping`、`@PostMapping`、`@PutMapping`、`@DeleteMapping`、`@PatchMapping`
  - `@RequestMapping`（提取 method 与 path）
  - 接口描述注解（如 `@ApiOperation`、`@Operation(summary=...)` 等）
- 对每个方法提取：
  - HTTP 方法
  - **Read/Write 类型**（用于文档命名）：**根据接口业务含义判断**，不以 HTTP 方法为准。
    - **Read**：只读/查询类接口——获取、查询、列表、搜索、导出等，不改变数据状态。
    - **Write**：写入类接口——创建、新增、修改、更新、删除、导入等，会改变数据状态。
    - 判断依据：方法名（如 `getById`、`list`、`search`→Read；`create`、`update`、`delete`→Write）、`@ApiOperation`/注释描述、入参 DTO 命名（如 `QueryDTO`/`SearchDTO`→Read；`CreateDTO`/`UpdateDTO`→Write）、是否修改持久化数据。
  - 完整 URL 路径（类级别 path 前缀 + 方法级别 path）
  - 方法名
  - 可能的功能描述（从注解、方法注释中提取）

2.4 全量字段信息收集（多层嵌套）：

- 在开始生成任何 Markdown 文档之前，必须先对 **当前 controller 中所有接口方法** 进行一次“全量字段扫描”和记录：
  - 对每个方法的所有入参（含 `@RequestBody`、`@RequestParam`、`@PathVariable`、`@RequestHeader`、`@ModelAttribute` 以及自定义参数）：
    - 若为简单类型，直接记录字段名、类型及说明。
    - 若为 DTO/VO/实体或集合中的对象，递归展开其字段；若字段中再次引用自定义对象、集合中的对象或嵌套 DTO/VO，继续递归，直至叶子字段。
  - 对每个方法的出参（统一包装类型的泛型参数、直接返回的 DTO/VO/实体、分页中的数据对象等），采用与入参相同的递归展开策略：
    - 确保记录所有层级上每一个字段的名称、类型和字段说明（若无说明则根据命名推断并标明“根据命名推断”）。
- 形成一份内部使用的“字段全集”视图（可以是心中模型或临时表格），作为后续生成“请求参数说明”“返回结果说明”和“Postman 示例 Body”的强约束来源：
  - 在任何接口的小节中，**绝对禁止省略该方法入参/出参中任意一层的字段说明**，包括多层嵌套对象的内部字段。
  - 生成 Postman 请求 Body 示例时，必须体现这些多层嵌套字段的完整结构，不得为了简化示例而删除或省略嵌套字段。

### 3. 分析请求入参

3.1 方法参数级别：

- 对每个接口方法形参，识别其来源注解：
  - `@RequestBody`
  - `@RequestParam`
  - `@PathVariable`
  - `@RequestHeader`
  - `@ModelAttribute`
  - 其他项目自定义注解（如登录用户、分页等）。
- 对每个参数记录：
  - 参数名
  - 类型（Java 类型或使用语言的类型）
  - 参数来源（Body / Query / Path / Header / Form 等）
  - 是否必填：
    - 注解中显式指定（如 `required = true`、`@NotNull`、`@NotBlank`、`@Valid` 等）
    - 若无明确约束，可标记为“可选（默认）”
  - 描述信息：
    - 优先从注解提取（如 `@ApiParam`、`@Parameter` 或字段上的 `@ApiModelProperty`、`@Schema` 等）
    - 若无注解，根据变量名和上下文进行合理推断，并在文档中注明“（根据命名推断）”。

3.2 复杂对象参数（DTO/VO 等）：

- 若参数类型为自定义对象（如 `ProductCreateDTO` 等）：
  - 使用 `Read` / `SemanticSearch` 查找该类型定义文件。
  - 读取类字段，提取：
    - 字段名
    - 字段类型
    - 校验注解（`@NotNull`、`@Size`、`@Min`、`@Max` 等）
    - 文档注解（`@ApiModelProperty`、`@Schema` 等）中的说明和是否必填标记
  - 将这些信息整理为“字段说明表”，输出到文档中的“Body 参数字段表”或类似小节，**不得省略任何字段的说明**。
  - 若字段本身为自定义对象、集合中的对象或嵌套 DTO/VO：
    - 继续查找该类型定义，递归读取其字段，并同样整理为字段说明表。
    - 在文档中明确标出层级关系（例如 `address.city`、`address.detail.street`），确保嵌套对象中的每个字段在文档中都有清晰的说明。

3.3 枚举类型参数：

- 若参数或字段类型为枚举（例如 `ProductStatusEnum`）：
  - 使用 `Read` 查找并打开对应 enum 类型定义文件。
  - 列出所有枚举常量：
    - 枚举值名称
    - 若枚举类中有描述字段（如 `code`、`desc`、`message` 等），一并给出其含义
    - 若有注释，提取并写入文档
  - 在文档中为该字段单独增加“枚举可选值”小节，以表格形式列出。

### 4. 分析返回结果

4.1 返回类型识别：

- 对每个接口方法，分析其返回类型：
  - 若是统一包装类型（如 `Result<T>`、`Response<T>`、`CommonResult<T>` 等）：
    - 说明统一包装的结构（code / msg / data 等字段含义）
    - 进一步分析泛型 `T` 的结构，列出其所有字段的说明，不得只列出部分代表字段。
  - 若返回类型本身是实体/DTO/VO：
    - 类似入参对象处理，列出字段表及其含义，**覆盖该对象的全部字段**。
    - 若字段为嵌套对象、集合中的对象或嵌套 DTO/VO，同样递归展开，补充这些嵌套字段的说明，保证任何一层的字段都不会在文档中被省略。
  - 若使用分页包装（如 `Page<T>`、`PageInfo<T>` 等）：
    - 说明分页字段：pageNum、pageSize、total、pages 等。

4.2 错误码与异常：

- 若项目中存在错误码枚举或常量类：
  - 识别与当前接口相关的错误码（若能从抛出的异常、返回值中看出）。
  - 将常见错误码及含义整理为表格放入“通用说明”或该接口的“错误码说明”小节。

### 5. 生成 Markdown 文档

**强制规则**：必须为每个接口单独生成一个 md 文件，禁止使用 `<ControllerName>-api.md` 单文件格式。仅当用户明确说“合并到一个文件”或“输出到 xxx.md 单一文件”时，才可例外。

5.1 确保输出目录存在：

- 目标目录：项目根目录下的 `doc/`。
- 若目录不存在：
  - 使用 `Shell` 工具执行平台兼容的创建命令（例如在 Windows 下 `mkdir doc`），避免破坏现有结构。

5.2 文档命名规则（按接口维度，每个接口一个文档）：

- **命名格式**：`doc/<ControllerName>-<ReadOrWrite>-<MethodName>-api.md`
  - `ControllerName`：controller 类名（不含 `.java`），如 `ProductController`
  - `ReadOrWrite`：接口读写类型，**按接口业务含义判断**（不以 HTTP 方法为准）
    - **Read**：只读/查询类（获取、查询、列表、搜索、导出等）
    - **Write**：写入类（创建、修改、删除、导入等）
  - `MethodName`：接口对应的方法名，如 `getById`、`create`、`update`
- **示例**：
  - `doc/ProductController-Read-getById-api.md`（按含义：查询详情）
  - `doc/ProductController-Read-search-api.md`（按含义：搜索，即使用 POST 也为 Read）
  - `doc/ProductController-Write-create-api.md`（按含义：创建）
  - `doc/ProductController-Write-update-api.md`（按含义：更新）
- **禁止**：不得使用 `doc/<ControllerName>-api.md` 这种按 controller 汇总的命名。
- 仅当用户**明确**说出“合并”“输出到单个文件”“生成一个文件”等时，才可产出单文件，并遵从用户指定的文件名。

5.3 建议的文档结构（按单个接口，每个文档只描述一个接口）：

> 以下为建议结构模板，生成实际文档时根据真实代码填充内容。每个接口对应一个独立文件。

```markdown
# [业务域] 接口文档 - [Controller 名称] - [MethodName]（Read/Write）

## 1. 概览

- **业务域**：……
- **Controller**：`com.xxx.xxx.ProductController`
- **接口类型**：Read（只读）/ Write（写入）
- **基础域名**：`https://api.example.com`
- **统一前缀**：`/product`

---

## 2. 接口详情

- **接口名称**：创建商品
- **业务说明**：用于在指定业务场景下创建一个新的商品记录。
- **HTTP 方法**：`POST`
- **URL**：`https://api.example.com/product/create`
- **是否需要登录/权限**：是 / 否 / 视代码中的权限注解而定。

#### 2.1 请求参数

##### Body 参数（`application/json`）

| 字段名 | 类型 | 是否必填 | 说明 | 备注 |
| ------ | ---- | -------- | ---- | ---- |
| name   | String | 是 | 商品名称 | 长度 1-50 字符 |
| status | ProductStatusEnum | 是 | 商品状态 | 见下方“枚举说明” |

##### Query / Path / Header 参数（如有）

| 参数位置 | 参数名 | 类型 | 是否必填 | 说明 |
| -------- | ------ | ---- | -------- | ---- |
| path     | id     | Long | 是 | 商品 ID |
| query    | lang   | String | 否 | 语言代码（如 `zh_CN`） |

#### 2.2 枚举说明

**`ProductStatusEnum`**

| 枚举值 | 含义 | 备注 |
| ------ | ---- | ---- |
| ENABLED  | 启用   | 可正常使用 |
| DISABLED | 禁用   | 不可用     |

#### 2.3 返回结果

- **返回类型**：`Result<ProductDetailVO>`
- **说明**：成功时返回创建成功后的商品详情；失败时返回错误码及错误信息。
- 在实际生成文档时，需要为本接口返回体增加“返回字段说明表”，**列出 `Result` 统一包装字段以及 `ProductDetailVO` 的所有字段说明**：
  - 包括 `data` 中的多层嵌套对象字段（例如 `skuList[].price`、`skuList[].attributeList[].code` 等），不得省略任何一层的字段。
  - 若返回体中存在枚举字段（例如 `status` 为枚举），需要在本节引用上文“枚举说明”或增加对应的枚举说明小节，确保每个枚举字段都有完整的枚举值及含义说明。

##### 返回结果对象（`application/json`）

| 字段名 | 类型 | 是否必填 | 说明 | 备注 |
| ------ | ---- | -------- | ---- | ---- |
| name   | String | 是 | 商品名称 | 长度 1-50 字符 |
| status | ProductStatusEnum | 是 | 商品状态 | 见下方“枚举说明” |

##### 示例返回结构（根据实际代码调整）：

```json
{
  "code": 0,
  "msg": "OK",
  "data": {
    "id": 123,
    "name": "示例商品",
    "status": "ENABLED"
  }
}
```

#### 2.4 Postman 调用信息

- **Method**：`POST`
- **URL**：`https://api.example.com/product/create`
- **Headers（下列两项为必填，请求必须携带）**：
  - `Content-Type: application/json`
  - `Cookie: <登录态或会话信息>`（调用接口时由调用方传入，例如 `Cookie: SESSION=xxxx`）
- **Body（raw, JSON）示例**：

```json
{
  "name": "示例商品",
  "status": "ENABLED"
}
```

#### 2.5 调用样例说明

- 使用 Postman：
  1. 新建请求，Method 选择 `POST`
  2. URL 设置为 `https://api.example.com/product/create`
  3. 在 `Headers` 中设置必要头信息
  4. 在 `Body` 选择 `raw` + `JSON`，填写上述示例
  5. 点击发送，预期返回 `code = 0` 且 `data` 包含新建商品信息

---

## 3. 通用说明（可选）

- 错误码列表
- 公共请求头
- 统一响应包装结构说明
```

> 实际生成文档时，需要根据真实 controller 代码对以上结构进行内容填充与删减。

### 6. 输出与用户反馈

- 文档写入完成后：
  - 在对话中向用户说明：
    - 生成了哪些文档文件（列出相对路径，如 `doc/ProductController-Read-getById-api.md`、`doc/ProductController-Write-create-api.md` 等）。
    - 每个文档对应哪个 controller 的哪个接口（含 Read/Write 类型）。
- 若在分析中存在业务含义不确定的字段或行为：
  - 在文档中使用“TODO”或“待确认”标记。
  - 在对话中提示用户这些字段/行为需要补充业务说明。

## 编写风格要求

- **语言**：说明文字全部使用中文，保留必要的英文技术术语（如类名、字段名、枚举值、字段名等）。
- **格式**：
  - 使用 Markdown 标题、表格和代码块，确保结构清晰易读。
  - 接口之间使用 `---` 分隔，便于阅读。
- **稳妥假设**：
  - 当代码中缺少明确注释时，可以根据字段名、方法名和上下文进行合理推断。
  - 对推断信息，用“（推测）”或“（根据命名推断）”等字样标记，避免误导。
  - 不要编造与代码完全无关的功能或业务行为。

## 使用示例

**用户输入示例：**

> 请帮我根据 `metadata-interface` 模块里的 `ProductController` 和 `ProductCategoryController` 生成接口文档，并给出 Postman 调用示例，域名是 `https://api.test.com`。

**期望行为：**

1. 在项目中找到上述两个 controller。
2. 按本技能说明的流程分析每个接口、入参、出参以及相关枚举。
3. **为每个接口单独生成一个文档**，按命名规则 `doc/<ControllerName>-<ReadOrWrite>-<MethodName>-api.md` 输出，例如：
   - `doc/ProductController-Read-getById-api.md`
   - `doc/ProductController-Write-create-api.md`
   - `doc/ProductCategoryController-Read-list-api.md`
4. 在对话中简要总结文档生成结果，并指出所有文档路径。

