# Heist City

An 8-bit open-world game for practicing coding-interview problems. Every building in the city is a LeetCode-style problem. Walk in, solve it in the built-in editor, and get paid. The city holds the Easy and Medium problems of the [NeetCode 75](https://neetcode.io/practice) (68 problems), laid out by topic in NeetCode's study order.

## Purpose

Grinding problems gets boring, so this turns practice into a game. Cash, levels, daily streaks and unlockable cars give you a reason to come back every day. Rematch bonuses bring you back to old problems so you retain them. Every accepted solution is saved, so you can review your work later. Everything runs locally. Linking your LeetCode account is optional; it mirrors your solves to leetcode.com.

## Getting started

Requires [Docker](https://docs.docker.com/get-docker/) with Compose.

```bash
git clone https://github.com/linbeau0822/leetcode-heist.git && cd leetcode-heist
cp .env.example .env          # optional: add ANTHROPIC_API_KEY to enable the AI coach
docker compose up -d --build
```

Open **http://localhost:8080** and create a player. The first build takes a few minutes because it installs seven compilers.

| Task | Command |
| --- | --- |
| Update to the latest version | `git pull` (the game refreshes itself and the server restarts on its own) |
| Stop (progress is kept) | `docker compose down` |
| Use another port | `HEIST_PORT=9000 docker compose up -d` |
| Check all languages work | `docker compose run --rm heist-city python3 tests/selftest.py` |
| Back up progress | `docker compose cp heist-city:/data/heist.db ./heist-backup.db` |

**Playing with friends:** they can clone the repo and run the same commands, or open `http://<your-ip>:8080` and create their own player on your server.

**LeetCode sync:** when you pick or create a player, the game asks you to connect LeetCode. Paste the `LEETCODE_SESSION` and `csrftoken` cookies from a logged-in leetcode.com tab (DevTools → Application → Cookies). From then on, every vault you crack is submitted to LeetCode with the same code. Solves from before you connected are sent right away. Next time you log in, the game reconnects by itself.
- Nothing gets lost. Solves made while you're not connected, or after the session expires, wait and go up as soon as you reconnect. Network errors are retried automatically.
- LeetCode sessions do expire, and the game can't renew one without you. When that happens, the next login asks you to paste fresh cookies.
- The cookies stay in the game's database on your machine. Premium-only problems are skipped unless your account has Premium.

**AI coach:** set `ANTHROPIC_API_KEY` in `.env` (Claude, default `claude-sonnet-5-5`), or point `HEIST_AI_BASE_URL` / `HEIST_AI_MODEL` at a local model such as Ollama. See `.env.example`.

## How to play

1. Walk or drive to a glowing door and press **E** to open the problem.
2. Read the briefing, pick a language, and write your solution.
3. **Test run** (`Ctrl+'`) checks the examples. **Crack the vault** (`Ctrl+Enter`) runs every hidden test.
4. Pass them all to get paid. Your solution is saved to your Safehouse.
5. Stuck? **Debug** (Python and JavaScript) records a run on one test case. Click line numbers to set breakpoints, then step forward or back (F7 into, F8 over, F9 next breakpoint; add Shift to go back or step out) while watching the variables, the call stack and the output.

| Key | Action |
| --- | --- |
| WASD / arrows | Move or drive; Shift to sprint, Space to handbrake |
| E | Enter the building in front of you |
| F | Call your car / get in / get out |
| M | Map: set a GPS route or take a cab ($50) |
| J | Safehouse: stats and saved solutions |
| B | Garage: buy cars, outfits, light trails |
| Esc | Close the current screen |

**Rules**
- **Districts are NeetCode topics; buildings are problems.** Unsolved buildings are taped-off crime scenes, with more police for harder problems. Solve one and the case closes: the cops leave and it opens as a business. When a rematch is due, a detective comes back. Today's double-pay bounty has a $X2 poster.
- **Pay:** Easy $500 / 100 XP, Medium $1,200 / 250 XP, Hard $3,000 / 600 XP.
  - +25% if you didn't fail a submission first.
  - ×2 for the daily contract.
  - 50% for re-solving 3+ days later.
  - 25% for solving in a new language.
- **Heat:** each failed submission adds a wanted star. At 2+ stars, cops tail you. Heat cools over time, and a solve drops it by two.
- **Streak:** solve at least one problem per day.
- **AI Coach tab:** reviews your code and latest test results automatically (bugs, complexity, next step) and answers follow-up questions. It gives hints, and only writes a full solution if you ask.

**Languages:** Python, JavaScript, Java, Kotlin, C++, Go and Rust, with LeetCode's exact starter code and signatures (`class Solution`, design classes like `Trie`, `ListNode`, `TreeNode`, `Node`), so solutions paste straight into LeetCode and back.

## Adding problems

Drop JSON files into `problems/`, or add them to `tools/build_problems.py`. See [docs/ADDING_PROBLEMS.md](docs/ADDING_PROBLEMS.md).
