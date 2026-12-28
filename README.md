# Vocab Trainer

Vocab Trainer is a Windows desktop app for Persian speakers learning English. Save words with Persian meanings and example sentences, then review them at intervals that adapt to how well you remember each word. You can also take practice quizzes without changing your review schedule.

[User guide](#user-guide) · [Developer guide](#developer-guide)

## User guide

The app’s interface is in Persian. This guide includes the Persian labels for key controls so you can find them on screen. Reviews and practice work offline. Installing dependencies and looking up words online require an internet connection.

### Get started

On 64-bit Windows 10 or 11, choose the instructions that match your download. **The source code ZIP from GitHub does not include an executable.** If your folder contains `main.py` and `start.bat`, follow the source instructions.

#### Run the packaged app

1. Right-click `VocabTrainer.zip` and select **Extract All**.
2. Open the extracted folder and double-click `VocabTrainer.exe`.

Keep the executable with the other files in its folder. The package includes Python and the libraries the app needs.

#### Run from source

1. Install [Python 3.9 or later for Windows](https://www.python.org/downloads/windows/) with Tkinter. If the installer offers **Add python.exe to PATH**, select it.
2. Extract the source ZIP if needed. Keep the project in a writable folder such as `Documents\vocab`. Choose a location you can keep so that shortcuts and sign-in reminders continue to work.
3. Double-click [start.bat](start.bat) next to `main.py`. The launcher installs `winotify` if needed, then opens the app.

To create a package for someone else, see [Build the Windows app](#build-the-windows-app).

### Add your first word

On first launch, you can enter your name, enable reminders when you sign in to Windows, and create desktop and Start menu shortcuts.

To explore the app, add the sample words from **Home (خانه)**. To add your own word, try this example.

1. Open **Add word (افزودن لغت)** and type `borrow` in the English word field.
2. Press `Enter` to check for local suggestions. Edit the suggestions or fill in the fields yourself.

   | Field | Example |
   | --- | --- |
   | Persian meaning | قرض گرفتن |
   | Example sentence | Can I borrow your pen? |
   | Reference (رفرنس) | English textbook, chapter 2 |

3. Select **Add (افزودن)**. Use the same reference for other words from the chapter so you can practice them together.

### Review or practice?

| Mode | When to use it | Effect on your schedule |
| --- | --- | --- |
| Review (مرور) | Work through words that are due. | Each rating sets the word’s next review date. |
| Practice (تمرین) | Choose a question type, reference, level, and time limit. | Results count toward your statistics. Review dates stay the same. |

#### Daily reviews

From **Home (خانه)**, start a session sized to the remaining portion of your daily goal. The seven-day forecast includes overdue words in today’s count.

Try to recall the meaning before pressing `Space` to reveal it. Each button shows how many days you’ll wait before seeing the word again.

| Key | Rating | Choose it when… |
| --- | --- | --- |
| `1` | Again (دوباره) | You forgot the answer or got it wrong. |
| `2` | Hard (سخت) | You remembered with difficulty. |
| `3` | Good (خوب) | You answered correctly. |
| `4` | Easy (آسان) | You remembered immediately. |

A missed word comes back once during the same session and is due again tomorrow. A correct answer after a hint or a retry counts as **Hard**.

Select a word in **Words (لغت‌ها)** to view its history or dictionary entry. In **Statistics (آمار)**, hover over a calendar day to see its review count.

#### Practice question requirements

- **Dictation** uses your system’s speech output. Check your volume before starting.
- **Fill in the blank** needs an example sentence containing the exact word. The sentence above works for `borrow`.
- **Multiple choice** needs at least two distinct Persian meanings among the selected words.

### Dictionary and privacy

Press `Enter` in the English word field to check local suggestions, including 12 built-in sample words. You can edit suggestions before saving. The sample words have approximate CEFR levels. You can enter levels manually for other words.

Selecting **Online lookup (جستجوی آنلاین)** sends the contents of the English word field to [Free Dictionary API](https://dictionaryapi.dev/) and [MyMemory](https://mymemory.translated.net/). Keep private information out of that field. The app caches results on your device. Available translations, pronunciations, definitions, and examples vary by word and service.

### Sign-in reminders

In **Settings (تنظیمات)**, toggle **Notify at sign-in (نوتیف با ورود به سیستم)**. If the app is closed and you have words due, Windows displays up to three notifications ten seconds apart after you sign in. If you leave them unanswered, the review window opens automatically.

### Find and back up your data

In **Settings (تنظیمات)**, select **Folder (پوشه)** to open the active data directory. The file `vocab.sqlite3` contains your vocabulary, settings, and review history.

| How you run the app on Windows | Default data location |
| --- | --- |
| From source in a writable folder | Next to `main.py` |
| Packaged executable or read-only source folder | `%APPDATA%\VocabTrainer` |

On the first launch each day, the app creates a backup in the `backups` subfolder. It keeps the seven most recent daily backups.

#### Switch to the executable or move to another computer

The source and packaged versions can use different data folders. If your library looks empty after switching, check the folder in each version.

1. In the original app, open **Settings** and select **Save (ذخیره)**. Save the backup outside the app folder. Copy it to the new computer if needed.
2. Close the original app and any other running copies.
3. Open the destination app. In **Settings**, select **Restore (بازیابی)** and choose the `.sqlite3` backup.
4. Restart the app and check your word list.

**Restoring replaces the destination data.** The app saves a copy of the current data before replacing it.

#### Upgrade from an older JSON version

Close the old version and start the new one using the same data directory. On first setup, the app imports `words.json`, `settings.json`, `profile.json`, and `review_log.json` into SQLite. It leaves the original files untouched and saves future changes in SQLite. Earlier daily statistics carry over. Per-word history starts at the time of migration.

#### Uninstall

Disable sign-in reminders first. If you want to keep your progress, save a backup outside the app folder before deleting it. Deleting the packaged app folder leaves data in `%APPDATA%\VocabTrainer` in place.

### Troubleshooting

#### The launcher won’t open the app

Run [scripts/start_debug.bat](scripts/start_debug.bat) to see errors. To launch manually, open the folder containing `main.py` in File Explorer, type `cmd` in the address bar, and press `Enter`. Run these commands one at a time.

```bat
python --version
python -m tkinter
python -m pip install -r requirements.txt
python main.py
```

The second command should open a Tk test window. Close it before continuing. If Windows doesn’t recognize `python`, try `py` in each command.

#### Notifications don’t appear

- In **Settings**, select **Test notification (تست نوتیف)**.
- Check **Windows Settings → System → Notifications**. Temporarily turn off **Do Not Disturb** or **Focus Assist**.
- If you moved the app, turn sign-in reminders off and back on to update the launch path.
- Check `notify.log` in the data directory for diagnostic details.

## Developer guide

Vocab Trainer uses Python and Tkinter for the desktop interface and SQLite for local storage. It needs no separate database service or application server.

### Set up a development environment

Open Command Prompt in the repository root and run the following commands. If your Python launcher is `py`, use `py -m venv .venv` for the first command.

```bat
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
set "VOCAB_DATA_DIR=%TEMP%\VocabTrainer-dev"
python main.py
```

`VOCAB_DATA_DIR` overrides the default data directory for this terminal and the processes it launches. This lets you test reviews and backup restoration without changing your personal library. Reusing the same directory reloads the previous development data.

### How a review works

1. **Startup.** The `run()` function in [main.py](main.py) dispatches command-line options. With no options, it creates `App` from [gui.py](vocab_trainer/gui.py) and starts Tk’s event loop with `mainloop()`. During initialization, the app opens a `Store` and checks whether a daily backup is due.
2. **Card selection.** In [learning.py](vocab_trainer/learning.py), `due_words()` selects words whose `next_review` date is today or earlier. The `session()` function builds a quiz using the selected mode and filters.
3. **Scheduling.** [review_ui.py](vocab_trainer/review_ui.py) evaluates the answer. During a review, `schedule()` calculates the next interval from the rating, difficulty, and previous interval. For example, a **Good** rating at difficulty 5 doubles a four-day interval to eight days. **Again** schedules the next review for tomorrow.
4. **Persistence.** The `Store.record()` method in [storage.py](vocab_trainer/storage.py) saves the answer history and statistics in one transaction. Practice sessions skip the update to the word’s schedule.

### Where to make changes

| Area | Source files and responsibilities |
| --- | --- |
| Desktop interface | [gui.py](vocab_trainer/gui.py) combines `tk.Tk`, `ReviewPages`, and `LibraryPages` in the `App` class. |
| Word library and dictionary | [library_ui.py](vocab_trainer/library_ui.py) handles forms and background lookups. [dictionary.py](vocab_trainer/dictionary.py) provides suggestions and processes online results. |
| Quizzes and scheduling | [review_ui.py](vocab_trainer/review_ui.py) presents questions and handles answers. [learning.py](vocab_trainer/learning.py) builds questions and calculates intervals independently of Tkinter. |
| Data and resources | [paths.py](vocab_trainer/paths.py) resolves data and asset locations. [storage.py](vocab_trainer/storage.py) manages SQLite, JSON migration, history, dictionary caching, and backups. |
| Windows integration | [autostart.py](vocab_trainer/autostart.py) manages sign-in startup, [notifier.py](vocab_trainer/notifier.py) sends reminders, and [shortcut.py](vocab_trainer/shortcut.py) manages shortcuts. |

### Run reminders from the command line

| Command | Behavior |
| --- | --- |
| `python main.py --notify-test` | Sends a test notification and prints the result. |
| `python main.py --notify --delay` | Waits briefly, checks for due words, and may open the review window. |
| `python main.py --install` | Enables sign-in reminders. |
| `python main.py --uninstall` | Disables sign-in reminders. The app stays installed. |

### Run the tests

From the repository root, run the following command.

```bat
python -m unittest discover -s tests -v
```

[test_core.py](tests/test_core.py) covers application logic. [test_gui.py](tests/test_gui.py) exercises Tk widgets using temporary data. GUI tests may be reported as `skipped` if Tk cannot create a window.

### Build the Windows app

The executable is a build output. To create it, run the following command from the repository root with the virtual environment active.

```bat
scripts\build_exe.bat
```

The [build script](scripts/build_exe.bat) installs or upgrades PyInstaller and `winotify`. PyInstaller uses `--onedir` to bundle the Python interpreter, libraries, and `assets` alongside the executable.

- **Test locally** by running `dist\VocabTrainer\VocabTrainer.exe`. Keep the supporting files in the same folder.
- **Distribute** the complete `VocabTrainer.zip` from the repository root. It contains the app folder and this README.
- **Version control** excludes `dist/` and `VocabTrainer.zip` through [.gitignore](.gitignore). Pushing the source code does not publish a Windows package.
