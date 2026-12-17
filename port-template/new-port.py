#!/usr/bin/env python3
"""Create a port project linked to the shared base. Python 3.8+."""

import argparse
import os
from pathlib import Path
import shutil


def create(destination):
    template = Path(__file__).resolve().parent
    workspace = template.parent
    destination = destination.resolve()
    # Absolute path: agents such as Codex do not climb above the project folder.
    workspace_path = workspace.as_posix()

    if destination == template or template in destination.parents:
        raise ValueError("Choose a destination outside port-template.")

    source = template / "skeleton"
    rendered = {"AGENTS.md", "CLAUDE.md"}
    status_template = workspace / "tools" / "handheld" / "STATUS.template.md"
    status = status_template.read_text(encoding="utf-8")
    destination.mkdir(parents=True, exist_ok=False)
    for item in source.iterdir():
        if item.name in rendered:
            continue
        if item.is_dir():
            shutil.copytree(item, destination / item.name)
        else:
            shutil.copy2(item, destination / item.name)
    for name in rendered:
        text = (source / name).read_text(encoding="utf-8")
        text = text.replace("{{WORKSPACE}}", workspace_path).replace("{{NAME}}", destination.name)
        (destination / name).write_text(text, encoding="utf-8", newline="\n")
    (destination / "STATUS.md").write_text(status, encoding="utf-8")
    for name in ("src", "scripts", "captures", "gamedata", "build", "dist"):
        (destination / name).mkdir()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="path to a new folder")
    args = parser.parse_args()
    try:
        create(args.destination)
    except FileExistsError:
        parser.exit(1, "The destination already exists. Use a new folder.\n")
    except (OSError, ValueError) as error:
        parser.exit(1, f"Failed to create project: {error}\n")
    print(f"Project created at {args.destination.resolve()}")


if __name__ == "__main__":
    main()
