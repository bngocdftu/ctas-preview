"""
title: CTAS Cookie Manager
author: bngocdftu
version: 0.1.0
description: Quản lý cookie Facebook cho CTAS Watcher. Kiểm tra, refresh, seed cookie, và chạy scan.
"""

import subprocess
import os
from pydantic import BaseModel, Field


class Tools:
    class Valves(BaseModel):
        VENV_PYTHON: str = Field(
            default="/home/dinhngoc/ctas-web/tools/agent/.venv/bin/python",
            description="Đường dẫn Python venv trên ml",
        )
        REPO_DIR: str = Field(
            default="/home/dinhngoc/ctas-web",
            description="Thư mục repo ctas-web trên ml",
        )
        CRON_SCRIPT: str = Field(
            default="/home/dinhngoc/ctas-web/tools/agent/cron-scan.sh",
            description="Đường dẫn cron-scan.sh",
        )

    def __init__(self):
        self.valves = self.Valves()

    def _run(self, cmd: list[str], timeout: int = 120) -> str:
        """Chạy lệnh và trả về output."""
        try:
            r = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd=self.valves.REPO_DIR,
            )
            out = ""
            if r.stdout:
                out += r.stdout.strip()
            if r.stderr:
                if out:
                    out += "\n"
                out += r.stderr.strip()
            status = "OK" if r.returncode == 0 else f"EXIT {r.returncode}"
            return f"[{status}]\n{out}" if out else f"[{status}]"
        except subprocess.TimeoutExpired:
            return "[TIMEOUT] Lệnh chạy quá lâu."
        except Exception as e:
            return f"[ERROR] {e}"

    def _script(self, *args) -> str:
        return self._run(
            [self.valves.VENV_PYTHON,
             os.path.join(self.valves.REPO_DIR, "tools/agent/cookie_refresh.py"),
             *args]
        )

    async def check_cookie(self) -> str:
        """
        Kiểm tra cookie Facebook còn hợp lệ không.
        Trả về trạng thái cookie: có c_user và xs là OK, thiếu là cần refresh.
        Gọi khi muốn biết cookie đang dùng có hoạt động không.
        """
        return self._script("check")

    async def refresh_cookie(self) -> str:
        """
        Làm mới cookie Facebook bằng Playwright headless.
        Mở trình duyệt, vào Facebook, cookie tự refresh, lưu lại.
        Exit 0 = OK, exit 2 = phiên hết hạn cần đăng nhập lại.
        Gọi khi cookie sắp hoặc đã hết hạn.
        """
        return self._script("refresh")

    async def seed_cookie(self) -> str:
        """
        Tạo Playwright profile mới từ file cookies.json đã có.
        Chạy khi vừa copy cookies.json mới từ máy Mac sang mà chưa có profile.
        Không cần VNC hay màn hình.
        """
        return self._script("seed")

    async def run_scan(self) -> str:
        """
        Chạy full pipeline: refresh cookie → scan fanpage Facebook CTAS.FTU → push lên GitHub.
        Tìm bài mới trên fanpage, tự động tạo bài trên website ctas.ftu.edu.vn.
        Mất khoảng 1-2 phút.
        """
        env = os.environ.copy()
        env["CTAS_LLM_URL"] = "http://localhost:8082/v1/chat/completions"
        env["CTAS_LLM_MODEL"] = "Qwen4-35B-A3B"
        try:
            r = subprocess.run(
                ["bash", self.valves.CRON_SCRIPT],
                capture_output=True,
                text=True,
                timeout=300,
                cwd=self.valves.REPO_DIR,
                env=env,
            )
            out = ""
            if r.stdout:
                out += r.stdout.strip()
            if r.stderr:
                if out:
                    out += "\n"
                out += r.stderr.strip()
            status = "OK" if r.returncode == 0 else f"EXIT {r.returncode}"
            return f"[{status}]\n{out}" if out else f"[{status}]"
        except subprocess.TimeoutExpired:
            return "[TIMEOUT] Scan chạy quá 5 phút."
        except Exception as e:
            return f"[ERROR] {e}"

    async def watcher_status(self) -> str:
        """
        Kiểm tra trạng thái toàn bộ hệ thống watcher:
        - Cookie có hợp lệ không
        - Systemd timer có đang chạy không
        - Log gần nhất
        - Git status
        Gọi khi muốn xem tổng quan hệ thống.
        """
        parts = []

        parts.append("=== COOKIE ===")
        parts.append(self._script("check"))

        parts.append("\n=== SYSTEMD TIMER ===")
        parts.append(self._run(
            ["systemctl", "--user", "status", "ctas-watcher.timer"],
            timeout=10
        ))

        parts.append("\n=== LOG GẦN NHẤT ===")
        parts.append(self._run(
            ["journalctl", "--user", "-u", "ctas-watcher.service",
             "-n", "20", "--no-pager"],
            timeout=10
        ))

        parts.append("\n=== GIT STATUS ===")
        parts.append(self._run(["git", "status", "--short"], timeout=10))

        return "\n".join(parts)
