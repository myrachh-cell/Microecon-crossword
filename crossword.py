
from flask import Flask, request, redirect, make_response
import uuid
import time

app = Flask(__name__)

LEVEL = "EASY"
POINTS_PER_WORD = 10
WRONG_PENALTY = 2
REVEAL_PENALTY = 5
players = {}

# ---------------------------------------------------------------- the puzzle

GRID = [
    "..CHOICE.",
    "W......Q.",
    "A......U.",
    "N..MARGIN",
    "T..A...T.",
    "SCARCITY.",
    "...K.....",
    "INCENTIVE",
    "...T.R...",
    "....MACRO",
    ".....D...",
    ".....E...",
    "....GOODS",
    ".....F...",
    ".....F...",
]

ROWS = len(GRID)
COLS = len(GRID[0])

CLUES = {
    (1, "across"): "What scarcity forces every person and society to make",
    (2, "down"):   "Fairness in how the pie is divided, often traded off against efficiency",
    (3, "down"):   "Human desires; in economics they are unlimited",
    (4, "across"): "Rational people think at the ___ (Mankiw's third principle)",
    (4, "down"):   "Usually a good way to organise economic activity, says Mankiw",
    (5, "across"): "The core economic problem created by limited resources",
    (6, "across"): "People respond to this: a reward or penalty that changes behaviour",
    (7, "down"):   "What you accept when you give up one thing to get another",
    (8, "across"): "Branch of economics studying the economy as a whole",
    (9, "across"): "Tangible items produced to satisfy wants, unlike services",
}


def find_entries():
    entries = []
    number = 0
    for r in range(ROWS):
        for c in range(COLS):
            if GRID[r][c] == ".":
                continue

            left_blank = (c == 0) or GRID[r][c - 1] == "."
            right_open = (c + 1 < COLS) and GRID[r][c + 1] != "."
            above_blank = (r == 0) or GRID[r - 1][c] == "."
            below_open = (r + 1 < ROWS) and GRID[r + 1][c] != "."

            starts_across = left_blank and right_open
            starts_down = above_blank and below_open

            if starts_across or starts_down:
                number += 1

                if starts_across:
                    word = ""
                    cc = c
                    while cc < COLS and GRID[r][cc] != ".":
                        word += GRID[r][cc]
                        cc += 1
                    entries.append({"number": number, "direction": "across",
                                    "row": r, "col": c, "answer": word})

                if starts_down:
                    word = ""
                    rr = r
                    while rr < ROWS and GRID[rr][c] != ".":
                        word += GRID[rr][c]
                        rr += 1
                    entries.append({"number": number, "direction": "down",
                                    "row": r, "col": c, "answer": word})
    return entries


def entry_key(entry):
    return str(entry["number"]) + "-" + entry["direction"]


def cells_of(entry):
    cells = []
    for i in range(len(entry["answer"])):
        if entry["direction"] == "across":
            cells.append(str(entry["row"]) + "-" + str(entry["col"] + i))
        else:
            cells.append(str(entry["row"] + i) + "-" + str(entry["col"]))
    return cells


def typed_word(letters, entry):
    word = ""
    for cell in cells_of(entry):
        word += letters.get(cell, "")
    return word


def solved_cells(player):
    cells = []
    for entry in find_entries():
        if entry_key(entry) in player["solved"]:
            cells += cells_of(entry)
    return cells


def revealed_cells(player):
    cells = []
    for entry in find_entries():
        if entry_key(entry) in player["revealed"]:
            cells += cells_of(entry)
    return cells


def elapsed_seconds(player):
    if player["last_correct"] is None:
        return None
    return int(player["last_correct"] - player["started"])


def format_time(seconds):
    if seconds is None:
        return "-"
    return str(seconds // 60) + "m " + str(seconds % 60) + "s"


def ranked_players():
    everyone = list(players.values())
    everyone.sort(key=lambda p: (-p["score"], p["last_correct"] or 9999999999))
    return everyone


def leaderboard_html(me):
    html = "<table class='board'><tr><th>#</th><th>Name</th><th>Score</th><th>Time</th></tr>"
    place = 0
    for player in ranked_players():
        place += 1
        row = "<tr>"
        if player is me:
            row = "<tr class='me'>"
        html += (row + "<td>" + str(place) + "</td><td>" + player["name"] + "</td><td>"
                 + str(player["score"]) + "</td><td>"
                 + format_time(elapsed_seconds(player)) + "</td></tr>")
    return html + "</table>"


def grid_html(letters, locked, revealed):
    numbers = {}
    for entry in find_entries():
        numbers[(entry["row"], entry["col"])] = entry["number"]

    html = "<table class='grid'>"
    for r in range(ROWS):
        html += "<tr>"
        for c in range(COLS):
            if GRID[r][c] == ".":
                html += "<td class='block'></td>"
            else:
                label = numbers.get((r, c), "")
                key = str(r) + "-" + str(c)
                typed = letters.get(key, "")
                css = "cell"
                extra = ""
                if key in locked:
                    css = "cell solved"
                    extra = " readonly"
                if key in revealed:
                    css = "cell revealed"
                html += ("<td class='" + css + "'><span class='num'>" + str(label) + "</span>"
                         + "<input name='" + key + "' value='" + typed + "' maxlength='1'"
                         + " autocomplete='off'" + extra + "></td>")
        html += "</tr>"
    return html + "</table>"


def clue_html(direction, player):
    html = "<h3>" + direction.capitalize() + "</h3><ul>"
    for entry in find_entries():
        if entry["direction"] != direction:
            continue
        key = entry_key(entry)
        clue = CLUES[(entry["number"], entry["direction"])]
        html += ("<li><b>" + str(entry["number"]) + "</b> " + clue
                 + " (" + str(len(entry["answer"])) + ") ")
        if key in player["solved"]:
            html += "<span class='tick'>done</span>"
        else:
            html += ("<button type='submit' form='playform' name='reveal' value='" + key
                     + "' class='reveal'>Reveal (-" + str(REVEAL_PENALTY) + ")</button>")
        html += "</li>"
    return html + "</ul>"


# ---------------------------------------------------------------- the pages

JOIN_PAGE = """
<!doctype html>
<html>
<head>
  <meta name="viewport" content="width=device-width, initial-scale=1">
</head>
<body>
  <h1>Crossword Battle</h1>
  <form method="POST" action="/join">
    <p><input name="name" placeholder="Your name"></p>
    <p><button type="submit">Join</button></p>
  </form>
  <p style="color:red">{message}</p>
</body>
</html>
"""

PLAY_PAGE = """
<!doctype html>
<html>
<head>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <style>
    body { font-family: sans-serif; padding: 10px; }
    h1.level { letter-spacing: 3px; color: #2b6cb0; margin: 4px 0 12px; }
    table.grid { border-collapse: collapse; margin-bottom: 16px; }
    td { width: 30px; height: 30px; padding: 0; }
    td.block { border: none; }
    td.cell { border: 1px solid #333; background: #fff; position: relative; }
    td.cell .num { position: absolute; top: 0px; left: 2px; font-size: 9px; color: #666; z-index: 1; }
    td.cell input { width: 100%; height: 100%; box-sizing: border-box; border: none;
                    background: transparent; text-align: center; font-size: 16px;
                    text-transform: uppercase; padding: 0; }
    td.solved { background: #c6f6d5; }
    td.solved input { color: #22543d; font-weight: bold; }
    td.revealed { background: #fefcbf; }
    td.revealed input { color: #744210; font-weight: bold; }
    .score { font-size: 18px; font-weight: bold; }
    .flash { color: #2f855a; font-weight: bold; }
    .reveal { font-size: 12px; padding: 2px 6px; }
    .tick { color: #2f855a; font-weight: bold; font-size: 12px; }
    table.board { border-collapse: collapse; margin-top: 6px; }
    table.board td, table.board th { border: 1px solid #ccc; padding: 4px 10px;
                                     text-align: left; font-size: 14px; }
    table.board tr.me { background: #e6fffa; font-weight: bold; }
    button { font-size: 16px; padding: 8px 16px; }
    ul { padding-left: 18px; }
    li { margin-bottom: 6px; }
  </style>
</head>
<body>
  <h2>Hello {name}</h2>
  <h1 class="level">{level}</h1>
  <p class="score">Score: {score}</p>
  <p class="flash">{flash}</p>
  <form method="POST" action="/check" id="playform">
    {grid}
    <p><button type="submit">Check my answers</button></p>
  </form>
  {clues}
  <h3>Leaderboard</h3>
  {board}
  <script>
    const boxes = document.querySelectorAll("td.cell input");
    boxes.forEach(function (box, i) {
      box.addEventListener("input", function () {
        if (box.value !== "" && i + 1 < boxes.length) {
          boxes[i + 1].focus();
        }
      });
    });
  </script>
</body>
</html>
"""


def join_page(message=""):
    return JOIN_PAGE.replace("{message}", message)


@app.route("/")
def home():
    return join_page()


@app.route("/join", methods=["POST"])
def join():
    name = request.form["name"].strip()
    if name == "":
        return join_page("Please enter your name.")

    player_id = uuid.uuid4().hex
    players[player_id] = {"name": name, "score": 0, "letters": {},
                          "solved": [], "revealed": [], "wrong": {}, "message": "",
                          "started": time.time(), "last_correct": None}

    response = make_response(redirect("/play"))
    response.set_cookie("player_id", player_id)
    return response


@app.route("/play")
def play():
    player_id = request.cookies.get("player_id")
    if player_id not in players:
        return redirect("/")

    player = players[player_id]
    page = PLAY_PAGE.replace("{name}", player["name"])
    page = page.replace("{level}", LEVEL)
    page = page.replace("{score}", str(player["score"]))
    page = page.replace("{flash}", player["message"])
    player["message"] = ""
    page = page.replace("{grid}", grid_html(player["letters"], solved_cells(player),
                                            revealed_cells(player)))
    page = page.replace("{clues}", clue_html("across", player) + clue_html("down", player))
    page = page.replace("{board}", leaderboard_html(player))
    return page


@app.route("/check", methods=["POST"])
def check():
    player_id = request.cookies.get("player_id")
    if player_id not in players:
        return redirect("/")

    player = players[player_id]
    asked = request.form.get("reveal", "")

    for r in range(ROWS):
        for c in range(COLS):
            if GRID[r][c] == ".":
                continue
            key = str(r) + "-" + str(c)
            letter = request.form.get(key, "").strip().upper()
            if not letter.isalpha():
                letter = ""
            player["letters"][key] = letter

    gained = 0
    lost = 0
    revealed_now = 0

    if asked != "":
        for entry in find_entries():
            if entry_key(entry) == asked and asked not in player["solved"]:
                for i, cell in enumerate(cells_of(entry)):
                    player["letters"][cell] = entry["answer"][i]
                player["solved"].append(asked)
                player["revealed"].append(asked)
                player["score"] -= REVEAL_PENALTY
                revealed_now += REVEAL_PENALTY

    for entry in find_entries():
        key = entry_key(entry)
        if key in player["solved"]:
            continue

        guess = typed_word(player["letters"], entry)
        if len(guess) < len(entry["answer"]):
            continue

        if guess == entry["answer"]:
            player["solved"].append(key)
            player["score"] += POINTS_PER_WORD
            player["last_correct"] = time.time()
            gained += POINTS_PER_WORD
        else:
            tried = player["wrong"].setdefault(key, [])
            if guess not in tried:
                tried.append(guess)
                player["score"] -= WRONG_PENALTY
                lost += WRONG_PENALTY

    if player["score"] < 0:
        player["score"] = 0

    message = ""
    if gained > 0:
        message += "+" + str(gained) + " points! "
    if lost > 0:
        message += "-" + str(lost) + " for wrong words. "
    if revealed_now > 0:
        message += "-" + str(revealed_now) + " for revealing an answer. "
    if len(player["solved"]) == len(find_entries()):
        message += ("Puzzle complete in " + format_time(elapsed_seconds(player))
                    + " with " + str(len(player["revealed"])) + " revealed.")

    player["message"] = message.strip()

    return redirect("/play")


app.run(host="0.0.0.0", port=5000, use_reloader=True)
