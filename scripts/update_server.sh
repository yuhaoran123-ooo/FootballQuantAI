#!/usr/bin/env bash
set -euo pipefail

APP_DIR="/root/FootballQuantAI/yuhaoran123-ooo-FootballQuantAI-c6841c9"
SERVICE="footballquantai"
ZIP_URL="https://api.github.com/repos/yuhaoran123-ooo/FootballQuantAI/zipball/main"

if [ "$(id -u)" -ne 0 ]; then
  echo "请使用 root 执行：bash scripts/update_server.sh"
  exit 1
fi
if [ ! -d "$APP_DIR/backend/app" ] || [ ! -x "$APP_DIR/.venv/bin/python" ]; then
  echo "未找到现有 FootballQuantAI 部署目录或虚拟环境：$APP_DIR"
  exit 1
fi

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT
export APP_DIR ZIP_URL TMP_DIR

python3 - <<'PY'
import io, os, pathlib, shutil, urllib.request, zipfile
app = pathlib.Path(os.environ["APP_DIR"])
url = os.environ["ZIP_URL"]
request = urllib.request.Request(url, headers={
    "User-Agent": "FootballQuantAI-deployment-updater/1.0",
    "Accept": "application/vnd.github+json",
})
with urllib.request.urlopen(request, timeout=90) as response:
    archive = zipfile.ZipFile(io.BytesIO(response.read()))
names = [name for name in archive.namelist() if name and not name.endswith("/")]
if not names:
    raise SystemExit("GitHub 返回的项目压缩包为空")
prefix = archive.namelist()[0].split("/")[0] + "/"
written = 0
for info in archive.infolist():
    name = info.filename
    if not name.startswith(prefix) or info.is_dir():
        continue
    relative = pathlib.PurePosixPath(name[len(prefix):])
    parts = relative.parts
    if not parts or ".git" in parts or ".venv" in parts or "__pycache__" in parts:
        continue
    if len(parts) >= 2 and parts[0] == "backend" and parts[1] == "data":
        continue
    destination = app.joinpath(*parts)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with archive.open(info) as source, destination.open("wb") as target:
        shutil.copyfileobj(source, target)
    if relative.name.endswith(".sh"):
        destination.chmod(destination.stat().st_mode | 0o111)
    written += 1
print(f"已更新项目文件：{written} 个；保留原有 .venv 和 SQLite 数据库")
PY

"$APP_DIR/.venv/bin/pip" install -r "$APP_DIR/backend/requirements.txt"
systemctl restart "$SERVICE"
sleep 3
systemctl --no-pager --full status "$SERVICE" | sed -n '1,18p'
echo
curl --fail --silent --show-error --max-time 15 http://127.0.0.1:8000/health
echo
echo "更新完成。历史赛果自动同步将在服务启动后后台执行。"
