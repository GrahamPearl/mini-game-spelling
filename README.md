# CAPS Reading Quest: classroom server (v1.0)

A reading and spelling program for South African Grades 1 to 7 (CAPS levels 1 to 12). It runs on one teacher computer.
Learners use tablets or computers in a web browser on the same Wi-Fi. Nothing is sent over the internet, and no internet connection is needed.

## What you need
- One teacher computer (Windows, Mac or Linux) with **Python 3.8 or newer** (free from python.org). Nothing else to install.
- Learner devices with a modern browser (Chrome, Edge, Safari, Firefox) on the **same Wi-Fi or hotspot** as the teacher computer.

## Start it
- **Windows:** double-click `start-windows.bat`. On the first run, click **Allow** if Windows Firewall asks.
- **Mac or Linux:** open a terminal in this folder and run `sh start-mac-linux.sh`.

The window prints two addresses, for example:

    Learners open :  http://192.168.1.20:8000/
    Teacher opens :  http://192.168.1.20:8000/teacher

Keep that window open while the class is working. Press Ctrl+C to stop.

## First-time setup (about 10 minutes)
1. Open the teacher address. Sign in with PIN **1234**, then go to **Settings** and change the PIN and enter your school name.
2. Go to **Learners**: choose **+ New class** (for example `4A`, grade `4`), then paste your class list into the bulk box. Each learner gets a random 4-digit PIN; read them off the Learners tab and hand them out.
3. Each learner is enrolled in English Home Language plus one First Additional Language (set when adding, changeable later). Activities currently exist for **English only**.
4. On a learner device, open the learner address: pick Grade, Class, your name, then your PIN.

The 3,000-item activity bank in the `banks` folder loads automatically on first start. You can add more bank files on the **Assessments** tab.

## Everyday use
- **Overview:** class summary, learners needing attention, assign the placement check or a set of work (optionally "formal", with no hints).
- **Diagnostics:** class heatmap (click any cell for that learner's accuracy, time, hint use, missed prompts and recent attempts), guided-reading groups (drag learners between groups) and the intervention finder.
- **Assessments:** draw items from the bank, save a draft, press **Open** for the class, **Close** when done. Marking happens on the server; learners never receive the answers (except dictation text, which the browser needs to read aloud). Results include an item analysis and can be sent to **SBA Marks**.
- **Fluency:** teacher-led oral reading checks that save to the learner's record.
- **SBA Marks:** tasks, weights, marks, percentages and CAPS 1 to 7 rating codes; export to CSV.
- **Reports:** printable A4 parent reports per learner or whole class (choose "Save as PDF" in the print window to make files).
- **Year-end:** promotes classes and learners, archives the year's marks and assessments, and keeps reading levels, PINs and fluency history. Learners who leave are archived and can be restored from the Learners tab.

## Your data and backups
- Everything is stored in the **`data`** folder (`data.json`, `bank.json`, `server.log`). Copy this folder to move or back up the program.
- Automatic backups go to `data/backups`: at every start, every 24 hours, and before each year-end promotion or restore (the newest 40 are kept).
- **Settings** has "Download full backup" and "Restore from backup".
- To upgrade to a newer version, replace `server.py` and the `web` folder and keep `data`.

## Security notes
- Traffic is plain HTTP on your classroom network; do not expose the server to the internet.
- Learner PINs are stored as readable text so you can hand them out. Treat the `data` folder as private. The teacher PIN is stored hashed.
- Wrong PINs lock a learner for 15 minutes after 5 tries (reset the PIN on the Learners tab). The teacher sign-in locks for 10 minutes after 10 tries.
- Learner tablets sign out automatically after 10 idle minutes. The teacher pages and all data calls need the teacher's sign-in; learners cannot open them.

## Troubleshooting
- **Learners cannot connect:** check they are on the same Wi-Fi, use the address printed in the server window, and that the firewall allows Python. A phone hotspot from the teacher's phone, with the computer joined to it, also works. If the address changes each day, ask IT for a fixed address for the teacher computer.
- **Port already in use:** run with another port, for example `python3 server.py --port 8080`, or set `"port"` in `config.json`.
- **Forgot the teacher PIN:** stop the server and run `python3 server.py --reset-teacher-pin`. The PIN becomes 1234.
- **Something looks wrong:** see `data/server.log`.

## Known limits (v1.0)
- Activities and passages are English only. Afrikaans and isiZulu tracks exist in the data but have no content yet.
- Built and tested for a single class set at a time (dozens of devices). It has not been load-tested with a whole school.
- Progress is reported by the learner's browser, so a determined learner could tamper with practice (not formal assessment) scores.
