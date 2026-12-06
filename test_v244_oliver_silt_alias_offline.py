"""Offline regression: confirmed Oliver Beardmore -> silt. artist credit."""
import ast
import pathlib

source = pathlib.Path(__file__).with_name("vuurland_sync.py").read_text(encoding="utf-8")
module = ast.parse(source)
aliases = next(ast.literal_eval(node.value) for node in module.body
               if isinstance(node, ast.Assign)
               and any(isinstance(target, ast.Name) and target.id == "ARTIST_ALIASES"
                       for target in node.targets))
assert aliases["oliver beardmore"] == ["silt."]
assert "oliver beardmore" not in aliases.get("silt", [])
assert "search_artist_aliases = ARTIST_ALIASES.get(" in source
assert "spotify_search_artist = (" in source
assert "wanted_names.update(str(alias) for alias in search_artist_aliases)" in source
# Accept the explicit alias branch even when an additional verified alias
# route is OR-ed into its condition. Verify its actual assignment.
alias_branches = [
    node for node in ast.walk(module)
    if isinstance(node, ast.If)
    and (isinstance(node.test, ast.Name) and node.test.id == "alias_artist_match"
         or isinstance(node.test, ast.BoolOp) and isinstance(node.test.op, ast.Or)
         and any(isinstance(value, ast.Name) and value.id == "alias_artist_match"
                 for value in node.test.values))
]
assert any(
    any(isinstance(stmt, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "primary_artist_exact"
                for target in stmt.targets)
        and isinstance(stmt.value, ast.Constant) and stmt.value.value is True
        for stmt in branch.body)
    for branch in alias_branches
), "Explicit aliases must still mark the primary artist exact"
assert "has_unrequested_performance_modifiers" in source
assert "v211_version_guard(" in source
print("✅ v244 Oliver Beardmore -> silt. future source alias, strict candidate guards.")
