"""U 盘便携模式必须从 U 盘 Klei 根目录发现服务器和本地存档。"""

from __future__ import annotations

import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _harness import run  # noqa: E402

from dstools.models import SaveSource
from dstools.shared.discovery import discover_environment
from dstools.shared.app_settings import get_klei_root_override


def test_portable_mode_discovers_server_and_local_saves_from_usb() -> None:
    with tempfile.TemporaryDirectory() as temp:
        data_root = Path(temp) / "USB" / "Data"
        klei_root = data_root / "Klei" / "DoNotStarveTogether"
        server_cluster = klei_root / "Server_1"
        local_cluster = klei_root / "123456789" / "Cluster_1"

        for cluster in (server_cluster, local_cluster):
            shard = cluster / "Master"
            shard.mkdir(parents=True)
            (cluster / "cluster.ini").write_text("[NETWORK]", encoding="utf-8")
            (shard / "server.ini").write_text("[NETWORK]", encoding="utf-8")
        (local_cluster.parent / "client_save").mkdir()
        (local_cluster.parent / "client_save" / "cached_userid").write_text("123456789", encoding="utf-8")

        # Isolate the path contract from the Windows test harness environment.
        # The launcher sets PORTABLE_HOME to Data; settings live in Data/DSTCamp,
        # while Klei must be a sibling at Data/Klei.
        with patch("dstools.shared.app_settings.portable_mode_enabled", return_value=True), \
             patch("dstools.shared.app_settings.get_settings_dir", return_value=data_root / "DSTCamp"):
            assert get_klei_root_override() == klei_root

        with patch.dict(os.environ, {
            "DSTCAMP_PORTABLE": "1",
            "DSTCAMP_PORTABLE_HOME": str(data_root),
        }), patch("dstools.shared.discovery.get_klei_root_override", return_value=klei_root), \
             patch("dstools.shared.discovery.read_active_steam_account", return_value=""), \
             patch("dstools.shared.discovery.get_selected_account", return_value=("", "")):
            env = discover_environment()

        assert env.klei_root == klei_root
        assert env.client_klei_root == klei_root
        assert any(c.path == server_cluster and c.source == SaveSource.SERVER for c in env.clusters)
        assert any(c.path == local_cluster and c.source == SaveSource.LOCAL for c in env.clusters)


if __name__ == "__main__":
    run(globals())
