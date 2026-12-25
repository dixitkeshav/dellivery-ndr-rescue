"""Assemble the single static response served by the unchanged backend."""

from pathlib import Path

root = Path(__file__).parent


def read(name):
    return (root / name).read_text()


js = "\n".join(
    read(name + ".js")
    for name in [
        "icons",
        "data",
        "shell",
        "overview",
        "queue",
        "conversation",
        "more",
        "app",
    ]
)
(root.parent / "index.html").write_text(
    read("base.html").replace("/*css*/", read("style.css")).replace("/*js*/", js)
)
