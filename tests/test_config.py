from pathlib import Path

from mi_platform.config import Settings


def test_settings_creates_data_directories(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path / "data", database_path=tmp_path / "data" / "app.db")

    settings.ensure_directories()

    assert settings.data_dir.exists()
    assert settings.database_path.parent.exists()
