from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

BACKEND_ROOT = Path(__file__).resolve().parents[1]


def make_script_directory() -> ScriptDirectory:
    config = Config(BACKEND_ROOT / "alembic.ini")
    config.set_main_option("script_location", str(BACKEND_ROOT / "migrations"))
    return ScriptDirectory.from_config(config)


def test_migration_chain_has_single_head() -> None:
    script = make_script_directory()

    heads = script.get_heads()
    assert len(heads) == 1
    assert heads[0] == "0003_products_clause_no"


def test_baseline_revision_is_root() -> None:
    script = make_script_directory()

    revision = script.get_revision("0001_baseline")
    assert revision.revision == "0001_baseline"
    assert revision.down_revision is None
