"""Process one profile control. Only the fixed battle screen can be changed."""
import base64
import json
import os
import re
import subprocess
import time
from pathlib import Path

MOVES = ("agility", "wave", "focus", "fly")
LABELS = ("Agility", "Thunder Wave", "Focus Energy", "Fly")
SCREEN = re.compile(r'<!-- swellow: (\d) (\d+) -->\s*<img src="\./assets/[^"]+" width="364" alt="[^"]+" />')
COMMAND = re.compile(r"\[Swellow\] (UP|DOWN|LEFT|RIGHT|A|B|START|SELECT)")


def update(readme, command, number):
    match = SCREEN.search(readme)
    if not match:
        raise ValueError("Missing battle screen")
    index, previous = map(int, match.groups())
    if number <= previous:
        return readme
    if command in ("UP", "DOWN"):
        index ^= 2
    elif command in ("LEFT", "RIGHT"):
        index ^= 1
    elif command == "SELECT":
        index = (index + 1) % 4
    elif command == "START":
        index = 1
    move = MOVES[index]
    if command == "A":
        file = ("battle" if move == "fly" else move) + ".gif"
        alt = "Swellow uses " + LABELS[index]
    else:
        file = "menu-" + move + ".png"
        alt = "Selected move: " + LABELS[index]
    if not Path("assets", file).is_file():
        raise ValueError("Missing move asset")
    screen = (f'<!-- swellow: {index} {number} -->\n'
              f'  <img src="./assets/{file}" width="364" alt="{alt}" />')
    return SCREEN.sub(screen, readme, count=1)


def api(path, method="GET", **data):
    args = ["gh", "api", "repos/" + os.environ["GITHUB_REPOSITORY"] + "/" + path,
            "--method", method]
    if data:
        args.extend(["--input", "-"])
    return json.loads(subprocess.check_output(args, input=json.dumps(data) if data else None, text=True))


def main():
    issue = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())["issue"]
    command = COMMAND.fullmatch(issue["title"])
    if not command or issue["user"]["type"] != "User":
        return
    number = int(issue["number"])
    for attempt in range(4):
        current = api("contents/README.md?ref=main")
        old = base64.b64decode(current["content"]).decode()
        new = update(old, command[1], number)
        if old == new:
            break
        try:
            api("contents/README.md", "PUT", branch="main", sha=current["sha"],
                message=f"play: {command[1]} (move {number})",
                content=base64.b64encode(new.encode()).decode())
            break
        except subprocess.CalledProcessError:
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)
    api(f"issues/{number}", "PATCH", state="closed")


if __name__ == "__main__":
    main()
