"""Werkzeug mein_status: eigene Kennung/Premium/Version (damit Nova nicht im Code danach sucht)."""
from assistant.config import PermissionSettings, load_config
from assistant.permissions import PermissionManager
from assistant.tools import ToolContext, build_registry


def test_mein_status_gibt_kennung_premium_version(tmp_path):
    cfg = load_config(tmp_path)
    tool = build_registry().get("mein_status")
    assert tool is not None
    pm = PermissionManager(PermissionSettings(), tmp_path)
    out = tool.run(ToolContext(permissions=pm, extra={"config": cfg}))
    assert "Kennung" in out and "Version" in out and ("Premium" in out or "Kein Premium" in out)
