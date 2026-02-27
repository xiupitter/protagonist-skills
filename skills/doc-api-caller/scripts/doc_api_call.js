#!/usr/bin/env node

/**
 * Generic HTTP caller based on CLI arguments, implemented with Node.js fetch.
 *
 * Expected arguments (all passed as `--key value` pairs):
 *   --url      (required)  Request URL
 *   --method   (optional)  HTTP method, default: GET
 *   --cookie   (optional)  Cookie header value
 *   --headers  (optional)  Extra headers as JSON string
 *   --body     (optional)  Request body as JSON string
 *   --timeout  (optional)  Timeout in milliseconds
 */

function parseArgs(argv) {
  const args = {};
  for (let i = 2; i < argv.length; i++) {
    const arg = argv[i];
    if (arg.startsWith("--")) {
      const key = arg.slice(2);
      const next = argv[i + 1];
      if (next && !next.startsWith("--")) {
        args[key] = next;
        i += 1;
      } else {
        args[key] = "true";
      }
    }
  }
  return args;
}

/**
 * 尝试把形如 {currentPage:1,pageSize:20} 这类未加引号的 key 补成合法 JSON。
 * 规则：把 {key: 或 ,key: 或 [key: 前面的 key 用双引号包裹。
 */
function tryFixUnquotedKeys(bodyText) {
  if (!bodyText) return bodyText;
  const pattern = /([{\[,]\s*)([A-Za-z_][A-Za-z0-9_]*)\s*:/g;
  return bodyText.replace(pattern, (match, prefix, key) => `${prefix}"${key}":`);
}

/**
 * 尝试将 value 位置上类似 [TE26022731] 或 :TE26022731, 这种裸标识符补成字符串。
 * 仅针对字母开头的 token，且排除 true/false/null 及纯数字。
 */
function fixUnquotedStringValues(bodyText) {
  if (!bodyText) return bodyText;
  const pattern = /([:\[]\s*)([A-Za-z_][A-Za-z0-9_-]*)(\s*[,}\]])/g;
  return bodyText.replace(pattern, (match, prefix, value, suffix) => {
    if (value === "true" || value === "false" || value === "null") {
      return match;
    }
    if (/^\d+(\.\d+)?$/.test(value)) {
      return match;
    }
    return `${prefix}"${value}"${suffix}`;
  });
}

/**
 * 尽量把传入的原始 body 文本规范化成合法 JSON 文本：
 * 1. 先直接 JSON.parse，成功则 JSON.stringify 一遍以去除壳层转义问题；
 * 2. 失败则尝试修复未加引号的 key / 简单字符串 value 后再 parse；
 * 3. 最终返回字符串形式的 JSON；如果始终失败，则原样返回输入文本。
 */
function buildBodyText(rawBody) {
  if (!rawBody) return undefined;

  let text = rawBody;
  let parsed = null;

  try {
    parsed = JSON.parse(text);
  } catch (e) {
    parsed = null;
  }

  if (!parsed) {
    let fixed = tryFixUnquotedKeys(text);
    fixed = fixUnquotedStringValues(fixed);
    try {
      parsed = JSON.parse(fixed);
      text = fixed;
    } catch (e) {
      parsed = null;
    }
  }

  if (parsed) {
    // 重新 stringify，确保发送给后端的是标准 JSON 文本
    text = JSON.stringify(parsed);
  }

  return text;
}

async function main() {
  const args = parseArgs(process.argv);

  if (!args.url) {
    console.error("Missing required argument: --url");
    process.exit(1);
  }

  const method = (args.method || "GET").toUpperCase();
  let headers = {};

  if (args.headers) {
    try {
      const extra = JSON.parse(args.headers);
      if (extra && typeof extra === "object") {
        headers = { ...headers, ...extra };
      }
    } catch (e) {
      console.error("Failed to parse --headers as JSON:", e && e.message ? e.message : e);
      process.exit(1);
    }
  }

  if (args.cookie) {
    headers.Cookie = args.cookie;
  }

  const body = buildBodyText(args.body);
  if (body !== undefined) {
    // If Content-Type is not set and we send a body, default to JSON
    const hasContentType = Object.keys(headers).some(
      (k) => k.toLowerCase() === "content-type"
    );
    if (!hasContentType) {
      headers["Content-Type"] = "application/json";
    }
  }

  const controller = args.timeout
    ? new AbortController()
    : null;

  if (controller && args.timeout) {
    const timeoutMs = Number(args.timeout) || 0;
    if (timeoutMs > 0) {
      setTimeout(() => controller.abort(), timeoutMs);
    }
  }

  const fetchOptions = {
    method,
    headers,
    body,
    signal: controller ? controller.signal : undefined,
  };

  try {
    // Node 18+ has global fetch; if not available, script will fail fast.
    if (typeof fetch !== "function") {
      console.error("Global fetch is not available. Please use Node.js 18+.");
      process.exit(1);
    }

    const resp = await fetch(args.url, fetchOptions);
    const text = await resp.text();

    if (!resp.ok) {
      console.error(`HTTPError: ${resp.status} ${resp.statusText}`);
      if (text) {
        console.error(text);
      }
      process.exit(1);
    }

    // Print raw response body to stdout without decoration
    process.stdout.write(text);
  } catch (e) {
    if (e && e.name === "AbortError") {
      console.error("Request aborted due to timeout.");
    } else {
      console.error("Unexpected error:", e && e.message ? e.message : e);
    }
    process.exit(1);
  }
}

main();

