# Hebrew Voice Transcriber

A Windows program that turns **Hebrew voice recordings** (WhatsApp voice messages, recorded phone calls) into a
**Word document made for checking**: timestamps, speakers, and highlighted "listen here" marks on many places
where a transcription mistake could change the meaning. Text without a mark can be wrong too.
It runs on your own computer: the audio is not sent anywhere.

> Built with Claude Code: the rules and decisions are the owner's, the program code was written with Claude Code.

![The program window](docs/screenshot.png)

## What it does

- Transcribes `.m4a`, `.ogg`, `.opus`, `.mp3`, `.wav`, `.aac`, `.flac`, `.amr` and `.3gp` files, one file or a folder.
- Never rewrites what the engine heard. Uncertainty is shown, not guessed away: sound-alike words (such as לא / לו),
  negations, numbers, dates, names, disagreements between two speech models, inaudible passages.
- Separates speakers. Names are assigned by you after listening, never guessed from the voice.
  Name the speakers before you type corrections: the Word file with names is a new file.
- Writes a Word report in Hebrew with a verification table, and optionally a separate Excel file that marks hostile
  wording from an editable word list (interpretation only; the transcript is never changed).
- Records the SHA-256 fingerprint of each recording before and after processing; originals are only read.
- Never overwrites an existing Word file: your typed corrections stay where they are.

**The result is a machine-generated working transcript, not a certified one. Check it against the audio.**

## Install (Windows 10 / 11, 64-bit)

1. From the **Releases** page of this repository download the Setup program
   (`HebrewVoiceTranscriber-Setup.exe`), if it is listed there. If only `HebrewVoiceTranscriber.zip` is listed,
   unzip it into a folder of your own and double-click `Start.bat` (internet needed; see `README.txt`), then
   continue at step 4.
2. Double-click it. Windows may show "Windows protected your PC" because the file is not signed with a paid
   certificate: click **More info**, then **Run anyway** (only if you downloaded it from this page).
3. Click Next, then Install. Python and all libraries are inside; no administrator rights are needed.
4. Speaker separation (2 or more speakers, the default) first needs a free Hugging Face account, your
   acceptance of the speaker model's terms and a read token: `README.txt`, section 4, steps a to c.
   Then, in the program, press **Download Models** (about 5 GB from huggingface.co). It downloads what the selected
   recording type needs: after choosing **Phone call**, press it again (about 3 GB more).
   Paste the token when asked; it is typed once.

Disk space: about 0.9 GB for the program plus the models. 16 GB of RAM is recommended. A graphics card is not used.

The zip's launcher installs Python and the packages on the first run (about 1.5 GB). The full step-by-step
manual is `README.txt`, in the Setup and in the zip.

## How fast

Everything runs on the processor. On a PC with a Ryzen 7 5825U processor a one-minute voice message takes about 4 minutes; a phone
call with speaker separation takes about 8 times its length. See `README.txt`, section 12.

## What it cannot do / what was not tested

- Release 1 is for **Hebrew**. Russian and English passages are shown but marked "listen carefully"; no accuracy is
  promised for them.
- No speech model can tell sound-alike words apart from sound alone; a person has to decide.
- Speaker separation on a mono phone recording makes mistakes, especially with short answers and overlapping speech.
- Accuracy on phone calls has not been measured.
- Not tested on a freshly installed Windows PC, with a screen reader, or on a 60-minute recording. The files are not
  code-signed.

## For developers

Python 3.10 to 3.14; the window is PySide6 (`transcriber/ui/`).

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m unittest discover -s tests
.venv\Scripts\python app.py
```

`setup\make_zip.ps1` builds the zip; `build_installer.ps1` builds the Setup program (needs Inno Setup 6).

## Licence

The program code is under the MIT licence (`LICENSE`). The libraries inside the Setup program and the speech models
have their own licences; the Setup installs `THIRD-PARTY-NOTICES.txt` with the program.
