# DataMan Answer Checker

**David Kilpatrick** · CTS-285 Systems Analysis & Design · Module 7

<img align="right" width="160" src="static/art/memory-bank.webp" alt="A learner holding DataMan in the original Texas Instruments booklet.">

DataMan is a local Flask app for practicing arithmetic. Its two-try answer checker, ten-slot Memory Bank, and illustrations come from the original DataMan learning toy and booklet.

## Run the Windows app

1. Open the DataMan release and download **DataMan.exe** under **Assets**. [Browse releases](https://github.com/DavidKilpatrick4048/CTS-285/releases)
2. Save the executable in a folder where you can keep your practice results. Double-click it. The main menu opens in your default browser.
3. Keep the command window open while you practice. To stop the server when you finish, press **Ctrl+C** in that window.

If you need to open the menu manually while the program is running, use [the local DataMan menu](http://127.0.0.1:5000/).

## Try a round

On a fresh copy, open **Practice** and enter `55` for `7 × 8`. DataMan shows **EEE** and gives you another try. Enter `56`, then select **View report**. The report lists both answers, marks the problem **Second-try success**, and gives you one correct problem for the round.

| Menu | What you can do |
| --- | --- |
| **Practice** | Work through your Bank in order. Choose **GO to next problem** after each completed problem. A second miss reveals the answer. |
| **Report** | See each answer, its outcome, and the round score. Use the round selector to return to an earlier set of results. |
| **Bank** | Fill up to ten slots with equations such as `9 + 4`, `12 - 5`, `7 x 8`, or `17 / 5`. Select **Save bank**. To remove a problem, clear its slot and save. |
| **Quit** | Power off the browser session. Choose **Power on** to return to the menu and resume. |

Bank entries use whole-number operands. For division, enter the whole-number quotient. DataMan shows any remainder after the problem. Blank Bank slots are skipped, and the same equation in two slots gets two turns. **Practice again** starts a fresh round with the same set.

The Bank and round history are saved in `dataman_store.json`, beside the executable or beside `app.py` when running from source. Multiple browsers connected to the same running app share these results.

## Run from source

Install Python 3.10 or newer and open a terminal in the folder containing `app.py`.

**Windows PowerShell**

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

**macOS or Linux**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

## Build and test

To build on Windows, close any running copy and double-click `Rebuild-DataMan.cmd` in this folder. It sets up the build tools, packages the Flask app and artwork into `dist/DataMan.exe`, and starts the new executable.

To run the tests after installing the requirements, use this command in PowerShell. On macOS or Linux, use `.venv/bin/python -m pytest -q`.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

The routes are in [app.py](app.py). The arithmetic, scoring, and save logic are in [dataman](dataman/). The [templates](templates/) and [static assets](static/) make up the browser interface.

## Artwork and credits

The illustrations are excerpts from the Texas Instruments booklet *The Story of DataMan*. The menu uses the front cover (PDF page 1). The score light comes from printed page 3 (PDF page 5), and the learner holding DataMan comes from printed page 21 (PDF page 23). The Memory Bank instructions appear on printed pages 4 and 21. The bundled DM Sans and DM Serif Text font licenses are in [static/fonts](static/fonts/).
