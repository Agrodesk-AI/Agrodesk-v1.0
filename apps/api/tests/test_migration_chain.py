from pathlib import Path
from warnings import catch_warnings, filterwarnings

from alembic.script import ScriptDirectory


def test_unique_migrations_and_support_to_appeals_chain() -> None:
    with catch_warnings():
        filterwarnings("error", message="Revision .* is present more than once")
        scripts = ScriptDirectory(str(Path(__file__).resolve().parents[1] / "alembic"))
        assert len(scripts.get_heads()) == 1
        revisions = {script.revision: script for script in scripts.walk_revisions()}

    assert revisions["0032"].down_revision == "0031"
    assert Path(revisions["0032"].path).stem == "0032_support_cases"
    assert revisions["0033"].down_revision == "0032"
    assert Path(revisions["0033"].path).stem == "0033_farmer_appeals"
