"""Install the whole skill pack into a Codex or Antigravity workspace."""

import argparse
import shutil
from contextlib import ExitStack
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "skills"


def install(workspace: Path) -> int:
    workspace = workspace.resolve(strict=True)
    if not workspace.is_dir():
        raise NotADirectoryError(f"Workspace is not a directory: {workspace}")

    skills = sorted(manifest.parent for manifest in SOURCE.glob("*/SKILL.md"))
    if not skills:
        raise FileNotFoundError(f"No skills found in {SOURCE}")

    destination = (workspace / ".agents" / "skills").resolve()
    if not destination.is_relative_to(workspace):
        raise ValueError(f"Skills directory resolves outside the workspace: {destination}")

    paths = [destination / skill.name for skill in skills]
    conflicts = [path.name for path in paths if path.exists() or path.is_symlink()]
    if conflicts:
        raise FileExistsError(f"Skill folders already exist in {destination}: {', '.join(conflicts)}")

    destination.mkdir(parents=True, exist_ok=True)
    with ExitStack() as rollback:
        for skill, path in zip(skills, paths):
            path.mkdir()
            rollback.callback(shutil.rmtree, path)
            shutil.copytree(
                skill, path, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
            )
        rollback.pop_all()

    return len(skills)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path, help="Existing project directory")
    args = parser.parse_args()
    try:
        count = install(args.workspace)
    except (OSError, ValueError) as error:
        parser.exit(1, f"error: {error}\n")
    print(f"Installed {count} skills in .agents/skills.")


if __name__ == "__main__":
    main()
