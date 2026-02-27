#!/usr/bin/env python
import argparse
import json
import re
import sys
import urllib.request
import urllib.error


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generic HTTP caller based on CLI arguments.")
    parser.add_argument("--url", required=True, help="Request URL, e.g. https://api.test.com/path")
    parser.add_argument("--method", default="GET", help="HTTP method, e.g. GET/POST/PUT/DELETE")
    parser.add_argument("--cookie", help="Cookie header value")
    # 保持向后兼容：仍然支持 JSON 字符串形式的 headers
    parser.add_argument(
        "--headers",
        help="Extra headers as JSON string, e.g. '{\"Content-Type\":\"application/json\"}'",
    )
    # 新增：支持多次传入 --header "Key: Value" 或 "Key=Value" 来设置简单 Header，
    # 避免在不同 Shell 中处理 JSON 转义的麻烦。
    parser.add_argument(
        "--header",
        dest="header_list",
        action="append",
        help="Extra header in 'Key: Value' or 'Key=Value' format. "
             "Can be specified multiple times.",
    )
    parser.add_argument(
        "--body",
        help="Request body as JSON string. Will be sent as bytes. "
             "If Content-Type is not set, defaults to application/json.",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=30,
        help="Request timeout in seconds (default: 30)",
    )
    return parser.parse_args()


def build_headers(args: argparse.Namespace) -> dict:
    headers = {}

    if args.headers:
        try:
            extra_headers = json.loads(args.headers)
            if isinstance(extra_headers, dict):
                headers.update({str(k): str(v) for k, v in extra_headers.items()})
        except json.JSONDecodeError as exc:
            print(f"Failed to parse --headers as JSON: {exc}", file=sys.stderr)
            sys.exit(1)

    # 处理通过 --header 传入的简单 K/V 头信息
    header_list = getattr(args, "header_list", None)
    if header_list:
        for item in header_list:
            if not item:
                continue
            # 支持 "Key: Value" 或 "Key=Value" 两种格式
            if ":" in item:
                key, value = item.split(":", 1)
            elif "=" in item:
                key, value = item.split("=", 1)
            else:
                print(f"Invalid --header format: {item!r}. "
                      "Expected 'Key: Value' or 'Key=Value'.", file=sys.stderr)
                sys.exit(1)
            headers[str(key).strip()] = str(value).strip()

    if args.cookie:
        headers["Cookie"] = args.cookie

    # If there is a body but no explicit Content-Type, default to JSON.
    if args.body and not any(k.lower() == "content-type" for k in headers.keys()):
        headers["Content-Type"] = "application/json"

    return headers


def _try_fix_unquoted_keys(body_text: str) -> str:
    """
    尝试把形如 {currentPage:1,pageSize:20} 这类未加引号的 key 补成合法 JSON。
    规则：把 {key: 或 ,key: 或 [key: 前面的 key 用双引号包裹。
    """

    def repl(match: re.Match) -> str:
        prefix = match.group(1)
        key = match.group(2)
        return f'{prefix}"{key}":'

    pattern = r'([{\[,]\s*)([A-Za-z_][A-Za-z0-9_]*)\s*:'
    return re.sub(pattern, repl, body_text)


def build_body_bytes(raw_body: str | None) -> bytes | None:
    if not raw_body:
        return None

    text = raw_body

    # 尝试按 JSON 解析一遍，成功则重新 dump 成合法 JSON 字符串，
    # 避免因为 Shell 转义导致的细微格式问题。
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        parsed = None

    if parsed is None:
        # 第一次失败后，尝试修复未加引号的 key 和部分简单字符串 value
        fixed = _try_fix_unquoted_keys(text)

        def _fix_unquoted_string_values(body_text: str) -> str:
            """
            尝试将 value 位置上类似 [TE26022731] 或 :TE26022731, 这种裸标识符补成字符串。
            仅针对字母开头的 token，且排除 true/false/null 等 JSON 关键字及纯数字。
            """

            def repl(match: re.Match) -> str:
                prefix, value, suffix = match.groups()
                if value in {"true", "false", "null"}:
                    return match.group(0)
                if re.fullmatch(r"\d+(\.\d+)?", value):
                    return match.group(0)
                return f'{prefix}"{value}"{suffix}'

            pattern_values = r'([:\[]\s*)([A-Za-z_][A-Za-z0-9_-]*)(\s*[,}\]])'
            return re.sub(pattern_values, repl, body_text)

        fixed = _fix_unquoted_string_values(fixed)

        try:
            parsed = json.loads(fixed)
            text = fixed
        except json.JSONDecodeError:
            parsed = None

    if parsed is not None:
        text = json.dumps(parsed, ensure_ascii=False)

    try:
        return text.encode("utf-8")
    except Exception as exc:  # noqa: BLE001
        print(f"Failed to encode body as UTF-8: {exc}", file=sys.stderr)
        sys.exit(1)


def main() -> None:
    args = parse_args()

    method = (args.method or "GET").upper()

    data = build_body_bytes(args.body)

    headers = build_headers(args)

    request = urllib.request.Request(
        url=args.url,
        data=data,
        headers=headers,
        method=method,
    )

    try:
        with urllib.request.urlopen(request, timeout=args.timeout) as resp:
            resp_body = resp.read()
            # Print raw response body as text (UTF-8), without extra decoration
            text = resp_body.decode("utf-8", errors="replace")
            sys.stdout.write(text)
    except urllib.error.HTTPError as http_err:
        # Print HTTP error details and body to stderr, then exit non-zero
        err_body = http_err.read()
        text = err_body.decode("utf-8", errors="replace")
        print(f"HTTPError: {http_err.code} {http_err.reason}", file=sys.stderr)
        if text:
            print(text, file=sys.stderr)
        sys.exit(1)
    except urllib.error.URLError as url_err:
        print(f"URLError: {url_err.reason}", file=sys.stderr)
        sys.exit(1)
    except Exception as exc:  # noqa: BLE001
        print(f"Unexpected error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

