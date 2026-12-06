"""从 backend/.env 读取百炼密钥，渲染 Milvus user.yaml 模板。

密钥只存在于本地 .env 与生成物中，二者均不纳入版本控制。
"""

import os
import sys
from pathlib import Path

DEPLOY_DIR = Path(__file__).resolve().parent
ROOT_DIR = DEPLOY_DIR.parent
ENV_PATH = ROOT_DIR / "backend" / ".env"
TEMPLATE_PATH = DEPLOY_DIR / "milvus" / "user.yaml.template"
OUTPUT_PATH = DEPLOY_DIR / "milvus" / "user.yaml"


def load_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip("\"'")
    return values


def main() -> int:
    api_key = os.environ.get("DASHSCOPE_API_KEY") or load_env(ENV_PATH).get(
        "DASHSCOPE_API_KEY", ""
    )
    if not api_key:
        print(
            "错误：未找到 DASHSCOPE_API_KEY，请在 backend/.env 中配置或设置环境变量。",
            file=sys.stderr,
        )
        return 1

    rendered = TEMPLATE_PATH.read_text(encoding="utf-8").replace(
        "${DASHSCOPE_API_KEY}", api_key
    )
    OUTPUT_PATH.write_text(rendered, encoding="utf-8")
    OUTPUT_PATH.chmod(0o600)
    print(f"已生成 {OUTPUT_PATH.relative_to(ROOT_DIR)}（权限 600，不纳入版本控制）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
