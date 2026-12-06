import json
import subprocess
from types import SimpleNamespace

import pytest

from app.services import backup_recovery_service as service


@pytest.fixture
def isolated_backup_config(monkeypatch, tmp_path):
    # Real path resolution, entirely within pytest's temporary directory.
    backend = tmp_path / "backend"
    backend.mkdir()
    (backend / ".env").write_text(
        "DATABASE_NAME=barangay_health_db\n", encoding="utf-8"
    )
    settings_file = tmp_path / "backup-settings.local.json"
    settings_file.write_text(json.dumps({
        "BackupRoot": str(tmp_path / "backups"),
        "Encryption": {"Enabled": True},
        "Cloud": {"Enabled": True},
        "Retention": {"Daily": 7, "Weekly": 4, "Monthly": 6},
    }), encoding="utf-8")
    monkeypatch.setattr(service, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(service, "LOCAL_SETTINGS_FILE", settings_file)
    monkeypatch.setattr(
        service, "EXAMPLE_SETTINGS_FILE", tmp_path / "missing-example.json"
    )
    monkeypatch.delenv("DATABASE_NAME", raising=False)
    monkeypatch.delenv("HEALTHPREDICT_BACKUP_TEST_MODE", raising=False)
    return tmp_path / "backups"


def test_load_json_returns_none_when_file_is_missing(tmp_path):
    assert service._load_json(tmp_path / "missing.json") is None


def test_load_json_returns_none_for_invalid_json(tmp_path):
    path = tmp_path / "invalid.json"
    path.write_text("{not valid json", encoding="utf-8")
    assert service._load_json(path) is None


def test_parse_schtasks_value_extracts_value_and_normalizes_disabled():
    output = "Next Run Time: 09/06/2026 10:00:00 PM\nStatus: Ready\n"
    assert (
        service._parse_schtasks_value(output, "Next Run Time")
        == "09/06/2026 10:00:00 PM"
    )
    assert service._parse_schtasks_value("Next Run Time: N/A", "Next Run Time") is None


def test_parse_task_result_accepts_decimal_hex_and_rejects_invalid():
    assert service._parse_task_result("0") == 0
    assert service._parse_task_result("0x0") == 0
    assert service._parse_task_result("1") == 1
    assert service._parse_task_result("not-a-number") is None


def test_safe_file_summary_returns_only_name_size_and_encryption(tmp_path):
    path = tmp_path / "barangay_health_db_2026-09-06.7z"
    path.write_bytes(b"phase13")

    result = service._safe_file_summary(str(path), encrypted=True)

    assert result == {
        "file_name": path.name,
        "size_bytes": len(b"phase13"),
        "encrypted": True,
    }
    assert str(tmp_path) not in result["file_name"]


def test_count_backup_files_counts_only_sql_and_7z(isolated_backup_config):
    daily = isolated_backup_config / "Daily"
    daily.mkdir(parents=True)
    (daily / "one.sql").write_text("sql", encoding="utf-8")
    (daily / "two.7z").write_bytes(b"archive")
    (daily / "ignore.log").write_text("log", encoding="utf-8")

    assert service._count_backup_files("Daily") == 2
    assert service._count_backup_files("Weekly") == 0


def test_status_contract_combines_settings_status_counts_and_access(
    monkeypatch, isolated_backup_config
):
    root = isolated_backup_config
    status = root / "Status"
    status.mkdir(parents=True)
    latest = root / "Daily" / "latest.7z"
    for name, count in (("Daily", 7), ("Weekly", 4), ("Monthly", 2)):
        folder = root / name
        folder.mkdir()
        for i in range(count):
            (folder / f"backup-{i}.7z").write_bytes(b"archive")
    (root / "Daily" / "backup-0.7z").rename(latest)
    (status / "backup-status.json").write_text(json.dumps({
        "success": True,
        "database": "barangay_health_db",
        "finished_at": "2026-09-06T04:00:00+08:00",
        "duration_seconds": 2.5,
        "message": "Backup completed successfully.",
        "local_backup_path": str(latest),
        "encrypted": True,
        "cloud_status": "COPIED",
    }), encoding="utf-8")
    (status / "restore-test-status.json").write_text(json.dumps({
        "success": True,
        "finished_at": "2026-09-06T03:00:00+08:00",
        "message": "Restore verification passed.",
    }), encoding="utf-8")
    monkeypatch.setattr(
        service,
        "_scheduled_task_info",
        lambda: {
            "installed": True,
            "next_run_time": "09/06/2026 10:00:00 PM",
            "last_run_time": "09/05/2026 10:00:00 PM",
            "last_task_result": 0,
            "healthy": True,
        },
    )

    result = service.get_backup_recovery_status(
        viewer_can_run_actions=False
    )

    assert result["backup_configured"] is True
    assert result["backup_success"] is True
    assert result["database"] == "barangay_health_db"
    assert result["latest_backup"]["file_name"] == "latest.7z"
    assert result["cloud_status"] == "COPIED"
    assert result["encryption_enabled"] is True
    assert result["retention"]["daily_keep"] == 7
    assert result["retention"]["monthly_count"] == 2
    assert result["scheduled_task"]["healthy"] is True
    assert result["restore_test"]["success"] is True
    assert result["viewer_can_run_actions"] is False


def test_run_backup_now_returns_success_for_zero_exit(monkeypatch):
    monkeypatch.setattr(
        service,
        "_run_fixed_script",
        lambda *_args, **_kwargs: subprocess.CompletedProcess(
            args=["powershell"], returncode=0, stdout="ok", stderr=""
        ),
    )

    assert service.run_backup_now() == {
        "success": True,
        "message": "Database backup completed.",
    }


def test_run_backup_now_raises_script_error_on_failure(monkeypatch):
    monkeypatch.setattr(
        service,
        "_run_fixed_script",
        lambda *_args, **_kwargs: subprocess.CompletedProcess(
            args=["powershell"],
            returncode=1,
            stdout="",
            stderr="synthetic dump failure",
        ),
    )

    with pytest.raises(RuntimeError, match="synthetic dump failure"):
        service.run_backup_now()


def test_run_restore_test_success_writes_status_file(
    monkeypatch, isolated_backup_config
):
    status_file = isolated_backup_config / "Status" / "restore-test-status.json"
    monkeypatch.setattr(
        service,
        "_run_fixed_script",
        lambda *_args, **_kwargs: subprocess.CompletedProcess(
            args=["powershell"],
            returncode=0,
            stdout="16 tables restored",
            stderr="",
        ),
    )

    result = service.run_restore_test()
    payload = json.loads(status_file.read_text(encoding="utf-8"))

    assert result["success"] is True
    assert result["message"] == "Restore verification passed."
    assert "16 tables restored" in result["output"]
    assert payload["success"] is True
    assert payload["message"] == "Restore verification passed."


def test_run_restore_test_failure_writes_status_before_raising(
    monkeypatch, isolated_backup_config
):
    status_file = isolated_backup_config / "Status" / "restore-test-status.json"
    monkeypatch.setattr(
        service,
        "_run_fixed_script",
        lambda *_args, **_kwargs: subprocess.CompletedProcess(
            args=["powershell"],
            returncode=1,
            stdout="",
            stderr="synthetic restore failure",
        ),
    )

    with pytest.raises(RuntimeError, match="synthetic restore failure"):
        service.run_restore_test()

    payload = json.loads(status_file.read_text(encoding="utf-8"))
    assert payload["success"] is False
    assert payload["message"] == "synthetic restore failure"


def test_scheduled_task_info_is_safe_on_non_windows(monkeypatch):
    monkeypatch.setattr(service, "os", SimpleNamespace(name="posix"))

    assert service._scheduled_task_info() == {
        "installed": False,
        "next_run_time": None,
        "last_run_time": None,
        "last_task_result": None,
        "healthy": False,
    }

def test_test_mode_isolates_backup_and_status_paths(monkeypatch, isolated_backup_config):
    root = isolated_backup_config
    prod_daily = root / "Daily"
    prod_daily.mkdir(parents=True)
    (prod_daily / "production.7z").write_bytes(b"archive")
    prod_status = root / "Status"
    prod_status.mkdir()
    (prod_status / "backup-status.json").write_text(
        json.dumps({"success": True, "database": "barangay_health_db"}),
        encoding="utf-8",
    )
    assert service._backup_root() == root
    assert service._settings()["Cloud"]["Enabled"] is True
    assert service._count_backup_files("Daily") == 1

    monkeypatch.setenv("DATABASE_NAME", "healthpredict_test")
    monkeypatch.setenv("HEALTHPREDICT_BACKUP_TEST_MODE", "1")
    test_root = root / "Testing" / "healthpredict_test"
    assert service._backup_root() == test_root
    assert service._status_dir() == test_root / "Status"
    assert service._backup_status_file() == test_root / "Status" / "backup-status.json"
    assert service._restore_status_file() == test_root / "Status" / "restore-test-status.json"
    assert service._settings()["Cloud"]["Enabled"] is False
    assert service._settings()["Encryption"]["Enabled"] is True
    assert service._count_backup_files("Daily") == 0
    result = service.get_backup_recovery_status(viewer_can_run_actions=True)
    assert result["backup_success"] is None
    assert result["database"] is None
    assert result["cloud_enabled"] is False
    assert result["scheduled_task"]["installed"] is False

    monkeypatch.delenv("HEALTHPREDICT_BACKUP_TEST_MODE")
    monkeypatch.delenv("DATABASE_NAME")
    assert service._backup_root() == root
    assert service._settings()["Cloud"]["Enabled"] is True
    assert service._count_backup_files("Daily") == 1


@pytest.mark.parametrize("runtime,mode,message", [
    ("barangay_health_db", "1", "Test mode cannot target"),
    ("BARANGAY_HEALTH_DB", "1", "Test mode cannot target"),
    (None, "1", "Database configuration is incomplete"),
    ("../unsafe", "1", "Invalid test database name"),
    ("healthpredict_test", None, "Non-default database requires"),
])
def test_backup_settings_reject_unsafe_targets(
    monkeypatch, isolated_backup_config, runtime, mode, message
):
    if runtime is not None:
        monkeypatch.setenv("DATABASE_NAME", runtime)
    if mode is not None:
        monkeypatch.setenv("HEALTHPREDICT_BACKUP_TEST_MODE", mode)
    with pytest.raises(RuntimeError, match=message):
        service._backup_root()


def test_test_mode_never_queries_production_scheduler(
    monkeypatch, isolated_backup_config
):
    monkeypatch.setenv("DATABASE_NAME", "healthpredict_test")
    monkeypatch.setenv("HEALTHPREDICT_BACKUP_TEST_MODE", "1")
    monkeypatch.setattr(service, "os", SimpleNamespace(
        name="nt", environ=service.os.environ
    ))

    def unexpected_run(*args, **kwargs):
        pytest.fail("Test mode must not query the production scheduler")

    monkeypatch.setattr(service.subprocess, "run", unexpected_run)
    assert service._scheduled_task_info()["installed"] is False
