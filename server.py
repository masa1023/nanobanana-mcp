#!/usr/bin/env python3
"""Nano Banana MCP Server — Gemini画像生成をClaude Codeに提供する."""

import base64
import json
import os
import re
import urllib.request
import urllib.error
from datetime import datetime
from pathlib import Path

from fastmcp import FastMCP
from fastmcp.utilities.types import Image


def _load_dotenv():
    """複数の候補パスから .env ファイルを探して環境変数を読み込む."""
    candidates = [
        Path.cwd() / ".env",                            # cwd
        Path(__file__).parent / ".env",                  # server.py と同階層
    ]
    dotenv_override = os.environ.get("DOTENV_PATH")
    if dotenv_override:
        candidates.insert(0, Path(dotenv_override))
    for env_path in candidates:
        if env_path.is_file():
            for line in env_path.read_text().splitlines():
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if "=" not in line:
                    continue
                key, _, value = line.partition("=")
                key = key.strip()
                value = value.strip().strip("\"'")
                if key and key not in os.environ:
                    os.environ[key] = value
            return


_load_dotenv()

mcp = FastMCP("nanobanana")

API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"

SUPPORTED_MODELS = [
    "gemini-2.5-flash-image",           # デフォルト、高速
    "gemini-3.1-flash-image-preview",   # NB2、4K対応
    "gemini-3-pro-image-preview",       # Pro、高品質
]

SUPPORTED_ASPECT_RATIOS = [
    "1:1", "2:3", "3:2", "3:4", "4:3",
    "4:5", "5:4", "9:16", "16:9", "21:9",
]

SUPPORTED_SIZES = ["1K", "2K", "4K"]


def _get_api_key() -> str:
    key = os.environ.get("GEMINI_API_KEY", "")
    if not key:
        raise ValueError("GEMINI_API_KEY environment variable is not set")
    return key


def _call_gemini(
    prompt: str,
    model: str,
    aspect_ratio: str,
    size: str,
    input_image_bytes: bytes | None = None,
    input_mime_type: str = "image/png",
) -> tuple[bytes, str]:
    """Gemini APIを呼び出し、生成画像のバイトとテキストレスポンスを返す."""
    api_key = _get_api_key()
    url = f"{API_BASE}/{model}:generateContent?key={api_key}"

    parts: list[dict] = [{"text": prompt}]
    if input_image_bytes:
        parts.append({
            "inline_data": {
                "mime_type": input_mime_type,
                "data": base64.b64encode(input_image_bytes).decode("utf-8"),
            }
        })

    body = {
        "contents": [{"parts": parts}],
        "generationConfig": {
            "responseModalities": ["TEXT", "IMAGE"],
            "imageConfig": {
                "aspectRatio": aspect_ratio,
                "imageSize": size,
            },
        },
    }

    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            result = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        error_body = e.read().decode("utf-8") if e.fp else ""
        raise RuntimeError(f"Gemini API error {e.code}: {error_body}") from e

    candidates = result.get("candidates", [])
    if not candidates:
        raise RuntimeError(f"No candidates in response: {json.dumps(result)[:500]}")

    image_bytes = None
    text_response = ""

    for part in candidates[0].get("content", {}).get("parts", []):
        if "inlineData" in part:
            image_bytes = base64.b64decode(part["inlineData"]["data"])
        elif "inline_data" in part:
            image_bytes = base64.b64decode(part["inline_data"]["data"])
        elif "text" in part:
            text_response = part["text"]

    if not image_bytes:
        raise RuntimeError(f"No image in response. Text: {text_response[:500]}")

    return image_bytes, text_response


def _save_image(image_bytes: bytes, output_dir: str, suffix: str = "img") -> str:
    """画像をファイルに保存し、パスを返す."""
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    filename = f"{timestamp}_{suffix}.png"
    filepath = out_path / filename
    filepath.write_bytes(image_bytes)
    return str(filepath)


@mcp.tool
def generate_image(
    prompt: str,
    suffix: str = "generated",
    aspect_ratio: str = "1:1",
    size: str = "1K",
    model: str = "gemini-2.5-flash-image",
    output_dir: str = "nanobanana-output",
) -> Image:
    """テキストプロンプトから画像を生成する.

    Args:
        prompt: 画像の説明（英語推奨）
        suffix: ファイル名の末尾に付くkebab-case識別子（例: flow-inc-matrix, cat-illustration）
        aspect_ratio: アスペクト比。1:1, 16:9, 9:16, 4:3, 3:4, 21:9 等
        size: 解像度。1K, 2K, 4K
        model: 使用モデル。gemini-2.5-flash-image（高速）, gemini-3.1-flash-image-preview（NB2/4K）, gemini-3-pro-image-preview（Pro/高品質）
        output_dir: 出力ディレクトリパス
    """
    if model not in SUPPORTED_MODELS:
        raise ValueError(f"Unsupported model: {model}. Choose from: {SUPPORTED_MODELS}")
    if aspect_ratio not in SUPPORTED_ASPECT_RATIOS:
        raise ValueError(f"Unsupported aspect_ratio: {aspect_ratio}. Choose from: {SUPPORTED_ASPECT_RATIOS}")
    if size not in SUPPORTED_SIZES:
        raise ValueError(f"Unsupported size: {size}. Choose from: {SUPPORTED_SIZES}")

    image_bytes, text_response = _call_gemini(prompt, model, aspect_ratio, size)
    saved_path = _save_image(image_bytes, output_dir, suffix=suffix)

    return Image(data=image_bytes, format="png")


@mcp.tool
def edit_image(
    prompt: str,
    input_path: str,
    suffix: str = "edited",
    aspect_ratio: str = "1:1",
    size: str = "1K",
    model: str = "gemini-2.5-flash-image",
    output_dir: str = "nanobanana-output",
) -> Image:
    """既存の画像をプロンプトに基づいて編集する.

    Args:
        prompt: 編集指示（英語推奨）
        input_path: 編集元の画像ファイルパス
        suffix: ファイル名の末尾に付くkebab-case識別子
        aspect_ratio: アスペクト比
        size: 解像度
        model: 使用モデル
        output_dir: 出力ディレクトリパス
    """
    if model not in SUPPORTED_MODELS:
        raise ValueError(f"Unsupported model: {model}. Choose from: {SUPPORTED_MODELS}")

    input_file = Path(input_path)
    if not input_file.exists():
        raise FileNotFoundError(f"Input image not found: {input_path}")

    input_bytes = input_file.read_bytes()

    # MIMEタイプを拡張子から判定
    ext = input_file.suffix.lower()
    mime_map = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
    mime_type = mime_map.get(ext, "image/png")

    image_bytes, text_response = _call_gemini(
        prompt, model, aspect_ratio, size,
        input_image_bytes=input_bytes, input_mime_type=mime_type,
    )
    saved_path = _save_image(image_bytes, output_dir, suffix=suffix)

    return Image(data=image_bytes, format="png")


if __name__ == "__main__":
    mcp.run(transport="stdio")
