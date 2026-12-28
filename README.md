# Vocab Trainer · واژه‌یار

A local web app for Persian speakers learning English. The Persian interface runs in your browser and includes a word library, spaced reviews, practice quizzes, statistics, and achievements. Your SQLite database stays on your computer. All web assets, including [Vazirmatn](web/LICENSE), are bundled.

## Run with Docker Compose

With Docker and the Compose plugin running, open a terminal in this folder. On Windows with Docker Engine installed inside WSL, run the commands in that Linux distribution.

```sh
docker compose up --build -d --wait
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765). The app has no login, so keep the published port bound to loopback. Compose uses a non-root process, a read-only application filesystem, and a named volume (`vocab-data`) at `/data` for SQLite and backups.

**The first Docker launch starts with an empty library.** To move an existing library, download a backup from Settings in the original app, then restore it through Settings in Docker. The build excludes your local database. Windows and Linux desktop controls are unavailable inside the container.

If port 8765 is already in use or your review day follows another time zone, put the following overrides in a local `.env` file before launching. The defaults are 8765 and Asia/Tehran.

```dotenv
VOCAB_PORT=8080
TZ=Europe/Berlin
```

With these overrides, open [http://127.0.0.1:8080](http://127.0.0.1:8080). Use `docker compose ps` to check health and `docker compose logs -f` for logs. Run `docker compose down` to stop and remove the container while keeping the library. **Adding `-v` deletes the volume, including its backups.**

## Launch without Docker

On Windows, double-click [start.bat](start.bat) in the project folder. If Python is unavailable, the launcher can also use an existing local build in `dist\VocabTrainer`. If you downloaded a packaged release, extract the whole archive and run `VocabTrainer.exe` inside it.

To run from source, install Python 3.9 or later and use a modern browser such as Chrome, Edge, or Firefox. In the project folder run

```sh
python main.py
```

On Windows you can also use `py main.py`. The app opens the dashboard at [127.0.0.1:8765](http://127.0.0.1:8765/) by default. Launching again reopens the running instance for that library. If another service occupies the port, the launcher tries a free port. Opening `index.html` directly won't connect to your library.

- `python main.py --review` opens due cards immediately.
- `python main.py --no-browser --port 8080` keeps the server running at the specified port until you press Ctrl+C. Open the printed address yourself.
- The normal launcher exits after about five minutes without browser activity. A suspended tab may need a relaunch.
- The server binds to loopback for one local user. Keep it private. It has no account or remote access controls.

The core app needs only the Python standard library. For optional Windows notifications, run `python -m pip install -r requirements.txt`. Linux reminders use `notify-send`.

## Using the app

1. Choose **افزودن لغت** or load 12 sample words. Type an English word and press Enter for offline suggestions. Supply a Persian meaning, an optional example sentence, and a source such as a chapter name. Expand the dictionary section to edit definitions, pronunciation, CEFR level, and related words.
2. **لغت‌ها** lets you search and sort your library. Click an English word for history and editing. Select rows to reset scheduling or delete them. **افزودن گروهی** accepts one entry per line like `borrow = قرض گرفتن | Can I borrow your pen?` or a UTF-8 CSV with columns `en,fa,example,source`. Duplicates are skipped.
3. Start a daily session from **خانه** for the remaining goal, or open **مرور** for the configured session size. On a flashcard press Space or Enter to reveal the answer. Rate it with 1 (again), 2 (hard), 3 (good), or 4 (easy). A missed word returns once in the same review. A correct answer after a hint or retry counts as hard.
4. **تمرین** offers smart mode, flashcards, typing, multiple choice, dictation, and fill-in-the-blank. Filter by source and level, and optionally set a timer. Practice updates statistics without changing review dates. Multiple choice needs different meanings. Fill-in-the-blank requires an example containing the word. Dictation uses the browser's speech engine and needs an English voice.
5. Check **آمار** and **دستاوردها** for activity, streaks, and badges. Use **تنظیمات** to set your name, theme, daily goal, session limit, review mode, automatic speech, and sound effects.

Reviews and local suggestions work offline. **جستجوی آنلاین** sends the entered term to [Free Dictionary API](https://dictionaryapi.dev/) and [MyMemory](https://mymemory.translated.net/). Results are cached locally. Some system speech voices may require a connection.

### Reminders

In Settings, enable sign-in reminders, send a test notification, or create shortcuts. Reminders check for due words and an active browser tab. After three unanswered notifications ten seconds apart the launcher opens the review page. Disable reminders before moving or uninstalling the app. Check `notify.log` if notifications fail.

The command-line options `--install`, `--uninstall`, `--notify --delay`, `--notify-test`, and `--shortcut` are also available.

## Data and backups

Existing libraries work in place. The database is `vocab.sqlite3`. Use Settings to open the active folder, download a backup, or restore a trusted SQLite backup. **Restore replaces the active library.** A copy is saved first. On startup the app keeps the latest seven daily backups in `backups/`.

| Launch method | Default data location |
| --- | --- |
| Writable Windows source folder or project launcher | Project folder |
| Standalone Windows executable or read-only Windows source | `%APPDATA%\VocabTrainer` |
| Linux | `$XDG_DATA_HOME/VocabTrainer` or `~/.local/share/VocabTrainer` |

Set `VOCAB_DATA_DIR` to override the default. When switching installations, check the active folder before restoring. On initial database creation, legacy `words.json`, `settings.json`, `profile.json`, and `review_log.json` are imported if present. The originals remain untouched.

## Development

- [web/](web/) contains static HTML, CSS, SVG and JavaScript modules. Edit and refresh the browser. No frontend build or package installation is required.
- [server.py](vocab_trainer/server.py) serves the web assets and same-origin API. [service.py](vocab_trainer/service.py) coordinates library operations, scheduling, and scoring.
- [learning.py](vocab_trainer/learning.py), [storage.py](vocab_trainer/storage.py), and [dictionary.py](vocab_trainer/dictionary.py) implement scheduling, persistence, and lookups.

Run `python -m unittest discover -s tests -v` for the core and HTTP tests. They use temporary databases. For manual testing, use a separate data directory. For example, in PowerShell run

```powershell
$env:VOCAB_DATA_DIR = "$env:TEMP\VocabTrainer-dev"
python main.py --port 8766
```

To build a Windows distribution run [scripts/build_exe.bat](scripts/build_exe.bat). It installs PyInstaller and winotify, bundles the server and web assets, and creates `dist\VocabTrainer` and `VocabTrainer.zip`. Share the complete archive. Generated packages are excluded from Git.
