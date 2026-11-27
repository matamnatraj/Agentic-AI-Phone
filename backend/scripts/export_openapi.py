"""Write the OpenAPI spec to docs/openapi.json (for the Flutter client generator and reviewers)."""
import json
import pathlib

from app.config import Settings
from app.context import build_context
from app.main import create_app

app = create_app(build_context(Settings(env="dev", database_url="sqlite://")))
out = pathlib.Path(__file__).resolve().parents[1] / "docs" / "openapi.json"
out.parent.mkdir(exist_ok=True)
out.write_text(json.dumps(app.openapi(), indent=2))
print(f"wrote {out} ({len(app.openapi()['paths'])} paths)")
