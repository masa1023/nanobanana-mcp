# nanobanana-mcp

Gemini の画像生成・編集機能を MCP ツールとして提供するサーバー。

## Tools

| Tool | Description |
|------|-------------|
| `generate_image` | テキストプロンプトから画像を生成 |
| `edit_image` | 既存画像をプロンプトに基づいて編集 |

### Parameters

両ツール共通:

- `prompt` — 画像の説明（英語推奨）
- `suffix` — ファイル名の識別子（kebab-case）
- `aspect_ratio` — `1:1`, `16:9`, `9:16`, `4:3`, `3:4`, `21:9` 等
- `size` — `1K`, `2K`, `4K`
- `model` — 使用モデル（下記参照）
- `output_dir` — 出力ディレクトリ（デフォルト: `nanobanana-output`）

`edit_image` のみ:

- `input_path` — 編集元の画像ファイルパス

### Models

| Model | 特徴 |
|-------|------|
| `gemini-2.5-flash-image` | デフォルト、高速 |
| `gemini-3.1-flash-image-preview` | NB2、4K 対応 |
| `gemini-3-pro-image-preview` | Pro、高品質 |

## Setup

```bash
# GEMINI_API_KEY を .env に設定
echo 'GEMINI_API_KEY=your-api-key' > .env
```

## Usage with Claude Code

`~/.claude/settings.json`:

```json
{
  "mcpServers": {
    "nanobanana": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/nanobanana", "python", "server.py"]
    }
  }
}
```

## Requirements

- Python >= 3.14
- [uv](https://docs.astral.sh/uv/)
- [Gemini API key](https://aistudio.google.com/apikey)
