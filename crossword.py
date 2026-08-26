from flask import Flask, request, redirect, make_response
import os
import uuid
import time

app = Flask(__name__)

HOST_PIN = "teacher"
WRONG_PENALTY = 2
REVEAL_PENALTY = 5

players = {}
game = {"round": None, "started": 0}       # round = 0, 1, 2 or None for the lobby

# ---------------------------------------------------------------- the puzzles

PUZZLES = [
    {
        "name": "Round 1 - MODULE 1",
        "level": "EASY",
        "points": 10,
        "minutes": 8,
        "grid": [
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
        ],
            "clues": {
            (1, "across"): "What a student makes when one free period can be spent studying or sleeping, but not both",
            (2, "down"):   "The fairness question a government asks when deciding who gets a subsidy, not how big the pie is",
            (3, "down"):   "What advertising exists to create, and what no economy can ever fully satisfy",
            (4, "across"): "Where a rational shopper decides whether one more slice of pizza is worth the price",
            (4, "down"):   "What Amazon, a vegetable shop and a stock exchange all are, even though they look nothing alike",
            (5, "across"): "Why even a billionaire cannot have everything. There are only 24 hours in a day",
            (6, "across"): "What a cash prize for the top scorer and what a fine for littering is",
            (7, "down"):   "What a country faces when it spends more on defence and therefore less on schools",
            (8, "across"): "The branch that studies national unemployment, not why you bought a milkshake from Chetta's",
            (9, "across"): "Tangible items prodcued to satsify wants",
        },
    },
    {
        "name": "Round 2 - Demand Analysis",
        "level": "INTERMEDIATE",
        "points": 20,
        "minutes": 10,
        "grid": [
            ".S......DEMAND",
            ".U...M...Q....",
            "ORDINAL..U...I",
            ".P...R..GIFFEN",
            ".L...G...L...F",
            "SUBSTITUTION.E",
            ".S...N...B...R",
            ".....A...R...I",
            "....ELASTIC..O",
            ".........U...R",
            ".....INCOME...",
        ],
                 "clues": {
            (1,  "down"):   "You would have paid Rs 800 for a concert ticket and got it for Rs 500. The Rs 300 is your consumer ___",
            (2,  "across"): "Uber raises prices at 2am on weekends because ___ is high and drivers are few",
            (3,  "down"):   "The point when the queue has vanished and no unsold stock remains",
            (4,  "down"):   "Your fourth slice of pizza provides less and less of this kind of satisfaction.",
            (5,  "across"): "Saying 'I prefer tea to coffee' without saying by how much is this kind of ranking",
            (6,  "down"):   "As a graduate's salary rises, they buy fewer instant noodles. Noodles are this kind of good",
            (7,  "across"): "A good so central to a poor household's spending that a price rise leaves them buying even more of it",
            (8,  "across"): "Coffee gets pricier so you switch to tea, even though your overall spending power is unchanged. This effect.",
            (9,  "across"): "A 10% price rise in movie tickets drives away more than 10% of the audience. The movie ticket demand is___",
            (10, "across"): "Your salary doubles and you start flying instead of taking the train. This effect explains the switch.",
        },
    },
    {
        "name": "Round 3 - Consumer Behaviour",
        "level": "HARD",
        "points": 30,
        "minutes": 12,
        "grid": [
            "..S............",
            "..U.....B.G....",
            "..B.....UTILITY",
            "..S.....D.F....",
            "M.T..H..G.F....",
            "A.INDIFFERENCE.",
            "R.T..C..T.N.O..",
            "SLUTSKY.....N..",
            "H.T..S......V..",
            "A.I.........E..",
            "L.O.........X..",
            "L.N............",
        ],
                "clues": {
            (1, "down"):   "After a price cut, the part of the extra buying that survives once you are taxed back to your old satisfaction level",
            (2, "down"):   "With Rs 1000, tea at Rs 50 and coffee at Rs 100, the line joining 20 teas to 10 coffees",
            (3, "down"):   "The one good for which a shopkeeper raising the price would see the queue get longer",
            (4, "across"): "What a consumer is assumed to maximise, subject to what they can afford",
            (5, "down"):   "Economist who formalised the analysis of satisfaction as something measurable in units",
            (6, "down"):   "Economist whose compensation keeps the consumer exactly as well off as before",
            (7, "across"): "The curve on which a consumer would happily swap any bundle for any other",
            (8, "down"):   "Characteristic of IC arising from diminishing willingness to substitute.",
            (9, "across"): "Economist whose compensation makes the original combination of goods just affordable.",
        },
    },
]


# ---------------------------------------------------------------- puzzle logic

def find_entries(puzzle):
    grid = puzzle["grid"]
    rows = len(grid)
    cols = len(grid[0])
    entries = []
    number = 0

    for r in range(rows):
        for c in range(cols):
            if grid[r][c] == ".":
                continue

            left_blank = (c == 0) or grid[r][c - 1] == "."
            right_open = (c + 1 < cols) and grid[r][c + 1] != "."
            above_blank = (r == 0) or grid[r - 1][c] == "."
            below_open = (r + 1 < rows) and grid[r + 1][c] != "."

            starts_across = left_blank and right_open
            starts_down = above_blank and below_open

            if starts_across or starts_down:
                number += 1

                if starts_across:
                    word = ""
                    cc = c
                    while cc < cols and grid[r][cc] != ".":
                        word += grid[r][cc]
                        cc += 1
                    entries.append({"number": number, "direction": "across",
                                    "row": r, "col": c, "answer": word})

                if starts_down:
                    word = ""
                    rr = r
                    while rr < rows and grid[rr][c] != ".":
                        word += grid[rr][c]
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


# ---------------------------------------------------------------- game state

def seconds_left():
    if game["round"] is None:
        return 0
    limit = PUZZLES[game["round"]]["minutes"] * 60
    left = int(game["started"] + limit - time.time())
    if left < 0:
        return 0
    return left


def round_is_live():
    return game["round"] is not None and seconds_left() > 0


def progress_for(player, round_number):
    if round_number not in player["rounds"]:
        player["rounds"][round_number] = {"letters": {}, "solved": [],
                                          "revealed": [], "wrong": {}}
    return player["rounds"][round_number]


def finished_count(round_number):
    total = len(find_entries(PUZZLES[round_number]))
    done = 0
    for player in players.values():
        progress = player["rounds"].get(round_number)
        if progress and len(progress["solved"]) == total:
            done += 1
    return done


def format_time(seconds):
    if seconds is None:
        return "-"
    return str(seconds // 60) + "m " + str(seconds % 60) + "s"


def total_seconds(player):
    """How long this player took to earn their points, added up across rounds.

    For each round they scored in, we count the seconds from the round starting
    to their last correct answer in it. Lower is faster. Someone who has never
    answered correctly gets a huge number so they sort to the bottom.
    """
    if not player["round_seconds"]:
        return 9999999999
    return sum(player["round_seconds"].values())


def ranked_players():
    everyone = list(players.values())
    everyone.sort(key=lambda p: (-p["score"], total_seconds(p)))
    return everyone


def board_time(player):
    if not player["round_seconds"]:
        return "-"
    return format_time(int(total_seconds(player)))


def leaderboard_html(me):
    html = "<table class='board'><tr><th>#</th><th>Name</th><th>Score</th><th>Time taken</th></tr>"
    place = 0
    for player in ranked_players():
        place += 1
        row = "<tr class='me'>" if player is me else "<tr>"
        html += (row + "<td>" + str(place) + "</td><td>" + player["name"] + "</td><td>"
                 + str(player["score"]) + "</td><td>" + board_time(player) + "</td></tr>")
    return html + "</table>"


# ---------------------------------------------------------------- page pieces

def grid_html(puzzle, progress):
    entries = find_entries(puzzle)
    grid = puzzle["grid"]

    numbers = {}
    for entry in entries:
        numbers[(entry["row"], entry["col"])] = entry["number"]

    locked = []
    revealed = []
    for entry in entries:
        if entry_key(entry) in progress["solved"]:
            locked += cells_of(entry)
        if entry_key(entry) in progress["revealed"]:
            revealed += cells_of(entry)

    html = "<table class='grid'>"
    for r in range(len(grid)):
        html += "<tr>"
        for c in range(len(grid[0])):
            if grid[r][c] == ".":
                html += "<td class='block'></td>"
            else:
                label = numbers.get((r, c), "")
                key = str(r) + "-" + str(c)
                typed = progress["letters"].get(key, "")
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


def clue_html(puzzle, progress, direction):
    html = "<h3>" + direction.capitalize() + "</h3><ul>"
    for entry in find_entries(puzzle):
        if entry["direction"] != direction:
            continue
        key = entry_key(entry)
        clue = puzzle["clues"][(entry["number"], entry["direction"])]
        html += ("<li><b>" + str(entry["number"]) + "</b> " + clue
                 + " (" + str(len(entry["answer"])) + ") ")
        if key in progress["solved"]:
            html += "<span class='tick'>done</span>"
        else:
            html += ("<button type='submit' form='playform' name='reveal' value='" + key
                     + "' class='reveal'>Reveal (-" + str(REVEAL_PENALTY) + ")</button>")
        html += "</li>"
    return html + "</ul>"


STYLE = """
    body { font-family: sans-serif; padding: 10px; }
    .subtitle { color: #444; font-size: 15px; margin: 0 0 4px; }
    .byline { color: #888; font-size: 13px; font-style: italic; margin: 0 0 20px; }
    h1.level { letter-spacing: 3px; color: #2b6cb0; margin: 4px 0 8px; }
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
    .clock { font-size: 26px; font-weight: bold; color: #c05621; }
    .reveal { font-size: 12px; padding: 2px 6px; }
    .tick { color: #2f855a; font-weight: bold; font-size: 12px; }
    table.board { border-collapse: collapse; margin-top: 6px; }
    table.board td, table.board th { border: 1px solid #ccc; padding: 4px 10px;
                                     text-align: left; font-size: 14px; }
    table.board tr.me { background: #e6fffa; font-weight: bold; }
    button { font-size: 16px; padding: 8px 16px; }
    .roundbox { border: 1px solid #ccc; border-radius: 6px; padding: 10px 12px;
                margin-bottom: 8px; }
    .roundbox.live { border: 2px solid #2f855a; background: #f0fff4; }
    .roundbox .tag { font-size: 12px; font-weight: bold; color: #2f855a; }
    .roundbox .info { font-size: 13px; color: #555; }
    .hint { font-size: 13px; color: #666; }
    .donebox { background: #f0fff4; border: 2px solid #2f855a; border-radius: 6px;
               padding: 10px 12px; color: #22543d; font-weight: bold; }
    ul { padding-left: 18px; }
    li { margin-bottom: 6px; }
"""

JOIN_PAGE = """
<!doctype html>
<html>
<head>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <style>{style}</style>
</head>
<body>
  <h1>Microeconomics Crossword Puzzle!</h1>
  <p class="byline">- Myra Chhabra</p>
  <p class="subtitle">Three rounds. Fastest correct answers win.</p>
  <p class="subtitle">Once you join, keep this page open, the next round starts automatically.</p>
  <form method="POST" action="/join">
    <p><input name="name" placeholder="Your name"></p>
    <p><button type="submit">Join</button></p>
  </form>
  <p style="color:red">{message}</p>
</body>
</html>
"""

WAIT_PAGE = """
<!doctype html>
<html>
<head>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="refresh" content="5">
  <style>{style}</style>
</head>
<body>
  <h2>Hello {name}</h2>
  <p class="score">Score: {score}</p>
  <h3>{headline}</h3>
  <p>This page checks for the next round every few seconds. Leave it open.</p>
  <h3>Leaderboard</h3>
  {board}
</body>
</html>
"""

PLAY_PAGE = """
<!doctype html>
<html>
<head>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <style>{style}</style>
</head>
<body>
  <h2>Hello {name}</h2>
  <h1 class="level">{level}</h1>
  <p class="clock">Time left: <span id="clock">{left}</span></p>
  <p class="score">Score: {score}</p>
  <p class="flash">{flash}</p>
  {done}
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

    let left = {left};
    const clock = document.getElementById("clock");
    setInterval(function () {
      left = left - 1;
      if (left <= 0) {
        location.reload();
        return;
      }
      const m = Math.floor(left / 60);
      const s = left % 60;
      clock.textContent = m + ":" + (s < 10 ? "0" + s : s);
    }, 1000);
  </script>
</body>
</html>
"""

HOST_PAGE = """
<!doctype html>
<html>
<head>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="refresh" content="3">
  <style>{style}</style>
</head>
<body>
  <h1>Teacher screen</h1>
  <p class="clock">{status}</p>
  <p>{count} players joined. {progress}</p>
  <form method="POST" action="/host/start?pin={pin}">
    {buttons}
  </form>
  <p class="hint">Starting a round ends whichever round is running, so you can
     move on early whenever most people have finished.</p>
  <h3>Leaderboard</h3>
  {board}
  <h3>Answer key</h3>
  <p style="font-size:13px">{answers}</p>
</body>
</html>
"""


def page(template, **values):
    html = template.replace("{style}", STYLE)
    for name in values:
        html = html.replace("{" + name + "}", str(values[name]))
    return html


# ---------------------------------------------------------------- routes

@app.route("/")
def home():
    return page(JOIN_PAGE, message="")


@app.route("/join", methods=["POST"])
def join():
    name = request.form["name"].strip()
    if name == "":
        return page(JOIN_PAGE, message="Please enter your name.")

    player_id = uuid.uuid4().hex
    players[player_id] = {"name": name, "score": 0, "rounds": {},
                          "message": "", "last_correct": None, "round_seconds": {}}

    response = make_response(redirect("/play"))
    response.set_cookie("player_id", player_id)
    return response


@app.route("/play")
def play():
    player_id = request.cookies.get("player_id")
    if player_id not in players:
        return redirect("/")

    player = players[player_id]

    if not round_is_live():
        if game["round"] is None:
            headline = "Waiting for the round to start"
        else:
            headline = "Time is up for this round"
        return page(WAIT_PAGE, name=player["name"], score=player["score"],
                    headline=headline, board=leaderboard_html(player))

    puzzle = PUZZLES[game["round"]]
    progress = progress_for(player, game["round"])
    flash = player["message"]
    player["message"] = ""

    entries = find_entries(puzzle)
    if len(progress["solved"]) == len(entries):
        done = ("<p class='donebox'>You have finished this round. "
                "The next round will start shortly.</p>")
    else:
        done = ""

    return page(PLAY_PAGE,
                name=player["name"],
                done=done,
                level=puzzle["level"] + " - " + str(puzzle["points"]) + " points a word",
                left=seconds_left(),
                score=player["score"],
                flash=flash,
                grid=grid_html(puzzle, progress),
                clues=(clue_html(puzzle, progress, "across")
                       + clue_html(puzzle, progress, "down")),
                board=leaderboard_html(player))


@app.route("/check", methods=["POST"])
def check():
    player_id = request.cookies.get("player_id")
    if player_id not in players:
        return redirect("/")

    player = players[player_id]

    if not round_is_live():
        player["message"] = "That round is closed."
        return redirect("/play")

    puzzle = PUZZLES[game["round"]]
    entries = find_entries(puzzle)
    progress = progress_for(player, game["round"])
    grid = puzzle["grid"]

    asked = request.form.get("reveal", "")

    for r in range(len(grid)):
        for c in range(len(grid[0])):
            if grid[r][c] == ".":
                continue
            key = str(r) + "-" + str(c)
            letter = request.form.get(key, "").strip().upper()
            if not letter.isalpha():
                letter = ""
            progress["letters"][key] = letter

    gained = 0
    lost = 0
    revealed_now = 0

    if asked != "":
        for entry in entries:
            if entry_key(entry) == asked and asked not in progress["solved"]:
                for i, cell in enumerate(cells_of(entry)):
                    progress["letters"][cell] = entry["answer"][i]
                progress["solved"].append(asked)
                progress["revealed"].append(asked)
                player["score"] -= REVEAL_PENALTY
                revealed_now += REVEAL_PENALTY

    for entry in entries:
        key = entry_key(entry)
        if key in progress["solved"]:
            continue

        guess = typed_word(progress["letters"], entry)
        if len(guess) < len(entry["answer"]):
            continue

        if guess == entry["answer"]:
            progress["solved"].append(key)
            player["score"] += puzzle["points"]
            player["last_correct"] = time.time()
            player["round_seconds"][game["round"]] = time.time() - game["started"]
            gained += puzzle["points"]
        else:
            tried = progress["wrong"].setdefault(key, [])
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
        message += "-" + str(revealed_now) + " for revealing. "
    if len(progress["solved"]) == len(entries):
        message += ("Round complete with " + str(len(progress["revealed"]))
                    + " revealed.")

    player["message"] = message.strip()
    return redirect("/play")


# ---------------------------------------------------------------- teacher

@app.route("/host")
def host():
    if request.args.get("pin") != HOST_PIN:
        return "<h2>Add ?pin=YOURPIN to the address</h2>", 403

    if game["round"] is None:
        status = "No round running"
    elif seconds_left() > 0:
        status = "Round " + str(game["round"] + 1) + " - " + format_time(seconds_left()) + " left"
    else:
        status = "Round " + str(game["round"] + 1) + " has finished"

    buttons = ""
    for i, puzzle in enumerate(PUZZLES):
        live = (game["round"] == i and seconds_left() > 0)
        buttons += "<div class='roundbox live'>" if live else "<div class='roundbox'>"
        if live:
            buttons += "<div class='tag'>RUNNING NOW</div>"
        buttons += "<b>" + puzzle["name"] + "</b>"
        buttons += ("<div class='info'>" + str(puzzle["minutes"]) + " minutes, "
                    + str(puzzle["points"]) + " points a word, "
                    + str(finished_count(i)) + " of " + str(len(players))
                    + " players finished it</div>")
        label = "Restart this round" if live else "Start this round"
        buttons += ("<p><button name='round' value='" + str(i) + "'>"
                    + label + "</button></p></div>")

    buttons += ("<p><button name='round' value='stop'>End the round now"
                " (send everyone to the leaderboard)</button></p>")
    buttons += "<p><button name='round' value='reset'>Reset all scores</button></p>"

    answers = ""
    for puzzle in PUZZLES:
        answers += "<b>" + puzzle["name"] + ":</b> "
        words = []
        for entry in find_entries(puzzle):
            words.append(str(entry["number"]) + entry["direction"][0].upper()
                         + " " + entry["answer"])
        answers += ", ".join(words) + "<br>"

    if game["round"] is None:
        progress_line = ""
    else:
        progress_line = (str(finished_count(game["round"])) + " have finished this round.")

    return page(HOST_PAGE, status=status, count=len(players), pin=HOST_PIN,
                progress=progress_line, buttons=buttons,
                board=leaderboard_html(None), answers=answers)


@app.route("/host/start", methods=["POST"])
def host_start():
    if request.args.get("pin") != HOST_PIN:
        return "no", 403

    choice = request.form.get("round", "")

    if choice == "stop":
        game["round"] = None
        game["started"] = 0
    elif choice == "reset":
        players.clear()
        game["round"] = None
        game["started"] = 0
    elif choice.isdigit() and int(choice) < len(PUZZLES):
        game["round"] = int(choice)
        game["started"] = time.time()

    return redirect("/host?pin=" + HOST_PIN)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, use_reloader=True)

