# Hebrew Voice Transcriber

A Windows program that turns Hebrew voice recordings into a Word document made for checking.

**The result is a machine-generated working transcript, not a certified one. Check it against the audio.
Text without a mark can be wrong too.**

Check that the law where you live allows you to record, process and share the conversation. A recording holds other
people's personal data.

## Install: three steps

You need a Windows 10 or 11 computer (64-bit), internet, and about 6 GB of free disk space (9 GB for the **Phone call** type). You do not need Python.
Take your time: read one step, do it, then read the next one.

### Step 1: Download one file

1. Open the [**Releases** page](../../releases) of this repository.
2. Under the newest version, find the list called **Assets**. If you see no files, click the word **Assets**.
3. Click **`HebrewVoiceTranscriber-Setup.exe`** (about 270 MB). This is the **only file you need**.
4. Wait until the download is finished. The file is normally in your **Downloads** folder: hold the Windows key,
   press **E**, then click **Downloads** on the left.

**Do not download** the other files:

| File in the list | What it is |
|---|---|
| `ffmpeg-source-8dca1586f4.tar.gz` | FFmpeg's own source code is attached (FFmpeg is the audio reader inside) |
| `ffmpeg-library-sources-autobuild-2026-10-31-12-59.tar` | Source code of libraries inside FFmpeg |
| `Source code (zip)` | Added by GitHub to every release |
| `Source code (tar.gz)` | Added by GitHub to every release |

### Step 2: Double-click it

1. **Double-click** the file (press the left mouse button twice, quickly). Windows may hide the `.exe` ending.
2. Windows may show a box **"Windows protected your PC"**, because the file is not code-signed. Do the next actions
   **only for a file you downloaded from this repository's Releases page**:
   1. Click **More info**.
   2. Check the file name: `HebrewVoiceTranscriber-Setup.exe`.
   3. Click **Run anyway**.
3. In the Setup window, click **Next**.
4. Click **Install**. Wait.
5. Click **Finish**. The program opens.

If something is different:

- **There is no "Run anyway" button.** Some Windows 11 computers block unknown programs (Smart App Control).
  Stop and ask a person who knows computers well.
- **Windows asks to allow changes to your device.** The Setup needs no administrator rights, so answer **No** and
  ask for help.

Python and everything else is inside the Setup. There is nothing else to install.

### Step 3: Download the models once, then transcribe

1. Start **Hebrew Voice Transcriber** (the icon on the desktop, or the Start menu). The top right says **Ready**.
2. Look at **Speakers in recording**. On a new installation it says **1**. (If you used an earlier version, your saved
   setting is kept.)
3. Click **Download Models**. Do this once. It downloads about 5 GB from huggingface.co, so you need internet.
4. Wait for **Download finished**. A moving bar is shown during the download. It does not show how much is done. The
   **Activity Log** says the size in GB and the free disk space.
5. Click **File...** (or **Folder...**) and choose your recording. (Check that the law where you live allows you to
   record, process and share this conversation.)
6. Click **Start Transcription**. If the speakers number is 1 and you typed a name under **Speaker names**, a window
   **Check before starting** opens first. Read it. **Yes** starts. **No** starts nothing.
7. Wait for **Finished**. A one-minute voice message takes about 4 minutes on the test PC.
8. Click the **Output Files** tab. The newest Word file is at the top and already selected. Double-click the file
   ending in **`.docx`**. You need Word or another program that opens `.docx` files.

With one speaker you need **no account and no token**.

**Speaker names are remembered** between runs. When the next recording is another person, clear the box
**Speaker names**.

> [!IMPORTANT]
> **Phone call, or any recording with two or more people?** Before you press **Start Transcription**, change
> **Speakers in recording** from **1** to the number of people. With 1, all text is labelled as one speaker.
>
> - Choosing the recording type **Phone call (two Hebrew models, slow)** does **not** change the speakers number.
> - The **Phone call** type needs one more download (about 3 GB): select it, then click **Download Models** again.

### If you see something else

This table is for everybody, also with one speaker.

| What you see | What to do |
|---|---|
| A window **Hugging Face token** opens, and only one person speaks | **Speakers in recording** is not 1. Click **Skip speaker model**: the other models are downloaded. When no download is running, set the number to **1**. (**Cancel** downloads nothing.) |
| "All required models are already installed." | Nothing is wrong. Click **OK**. |
| **Low disk space** ... "Download anyway?" | Click **No**, free some disk space, and click **Download Models** again. |
| **Download failed**, "Download failed for ...", or "... is incomplete; please try again" | Check the internet connection and the free disk space. Click **Download Models** again. |
| **Models missing** when you click **Start Transcription** | Click **OK**, then click **Download Models**. |
| **Check before starting** | It appears when **Speakers in recording** is 1 and a name is typed (the name will label every line of every chosen recording) or two or more names are typed (they are not used), for the **Phone call** type with 1 speaker, and for the **Voice message** type with a speakers number other than 1. If this is right, click **Yes**. **No** starts nothing. |
| "The output folder is inside the recordings folder." | Click **No** and choose another output folder. |
| **Finished with errors** | Read the **Activity Log**. The lines that start with "ERROR" say what happened. After a folder run, the **Summary** at the end says OK, CHECK or FAILED for each recording. |
| A "WARNING:" line with "Compare with a media player", or a red Hebrew line near the top of the Word file | The recording may be damaged or incomplete, or only its first sound track was used. Compare the length with a media player (in the Word header: row משך). |
| "Could not read any sound from ..." | The file cannot be opened: it is damaged, empty or not a recording. Play it in a media player; if it plays there, copy it from the phone again. |

The warnings about the recording appear when the audio reader reports errors, much less sound is read than the file
says, a voice message (`.ogg`) is cut or has missing parts, or the file has more than one sound track (only the first
is transcribed). **Not every damage can be found: always compare the length with a media player.**

### Stop, pause and closing

- **Stop** asks "Stop the transcription?". The step that is running is lost (on a long recording this can be hours of work). Finished steps are kept, and **Start
  Transcription** uses them again (same recording and output folder).
- The running step is also lost if you close the window or the PC restarts (also for a Windows update).
- **Pause / Resume** pauses after the current sentence. A pause does not survive closing the window.

### Optional: only for two or more speakers

Skip this if one person speaks in your recordings: with 1 speaker you need no account. For 2 or more speakers (or
**Auto**) you do steps a to d below **once**.

**What is Hugging Face?** A website (<https://huggingface.co>) where people publish "models", large files that programs
use. One model that this program needs, the speaker-separation model, may be downloaded only after you accept its
authors' terms. **Your recordings are not sent to Hugging Face.** The account and the token are used for that one
model only. The other models are downloaded without any token.

| You need | You do not need |
|---|---|
| An e-mail address whose messages you can open and read | A paid plan (for example Pro or Team) or any payment |
| A web browser (for example Chrome or Edge) and the internet | To install anything else, or to download anything from the website yourself |
| | To know anything about programming |

First, in the program, set **Speakers in recording** to 2, 3, 4 or **Auto**. Do steps a, b and c in your web browser
**before** you click **Download Models**. A website can change how it looks; look for the words below.

#### a. Create a free account

1. Open <https://huggingface.co/join>. You see the boxes **Email Address** and **Password**, and a button **Next**.
2. Type your e-mail address. Make up a new password for this website and keep a note of it. Click **Next**.

- If the website asks for more (for example a user name, your name, or agreement to its terms), fill it in and
  continue. Your user name will later be shared with the authors of the model (see b).
- If the website sends you an e-mail to confirm your address, open it and click the link in it.
- If you expect that e-mail and cannot find it, wait a few minutes and look in the **Spam** (junk) folder too.
- If you already have an account, do not make a second one. Sign in.

#### b. Accept the terms of the model

> [!IMPORTANT]
> **Read this before you press the button:** your user name and your e-mail address are shared with the authors of the
> model. They may occasionally e-mail you news about their models and services. If you do not want this, do not press
> the button. You can still use the program for recordings with one speaker.

1. Stay signed in. Open <https://huggingface.co/pyannote/speaker-diarization-community-1>. You see a short form.
2. **Company/university:** type your company or school. If you have none, type `Private`.
3. **Use case:** click the list and choose **Other** (the last item).
4. Press the button under the form that starts with **Agree**.
5. Access is given automatically. No person has to approve it.

- If you see "You need to agree to share your Hugging Face information to access this model" with the links
  **Log in** and **Sign Up**, you are not signed in. Click **Log in**, sign in, and open the address again.
- **Ignore the instructions for programmers** on the same page (words such as `pip install`, and lines of code). Do
  not download anything there.

#### c. Create a token

A **token** is a long secret code that starts with `hf_`. It lets the program download the model with your account.
Treat it like a password.

1. Stay signed in. Open <https://huggingface.co/settings/tokens>.
2. Click **Create new token** (it may be called **New token**).
3. Choose the type **Read**. Not **Fine-grained** (it needs extra settings) and not **Write** (it gives more rights than
   are needed).
4. Give the token any name, for example `transcriber`. Then press the button that creates it.
5. **Copy it at once:** select the whole code and press **Ctrl** and **C** together (or click a copy button, if you
   see one). Expect that it is shown only once. Copy nothing else until you have pasted it in step d.

**Send the token to nobody**, not even to a helper. Paste it only into this program. If you lose it, delete it on the
same page and create a new one.

#### d. Paste the token into the program

1. Check that **Speakers in recording** shows 2, 3, 4 or **Auto** (and, if wanted, that **Recording type** shows
   **Phone call (two Hebrew models, slow)**).
2. Click **Download Models**. A window **Hugging Face token** opens. At the top is the note that your user name and
   e-mail address are shared with the model's authors. Below are short instructions, a box and three buttons:
   **Download**, **Skip speaker model** (downloads the other models only) and **Cancel** (downloads nothing).
3. Click in the box **Paste the token here** and press **Ctrl** and **V** together. You see dots instead of letters.
   This is normal.
4. Click **Download**. The top right says **Downloading models**. The speaker model is downloaded first; it is small
   (about 0.1 GB). Other models that are still missing follow; the one for **Phone call** is about 3 GB.
5. Wait for **Download finished**.

#### If you see something else with the token

| What you see | What to do |
|---|---|
| No **Hugging Face token** window opens | Check **Speakers in recording**. If it shows 1, choose the number of people and click **Download Models** again. If it does not show 1, the speaker model is already on this computer: wait for the download to finish. |
| The window says that a Hugging Face login is already saved on this PC | Leave the box empty and click **Download** to use it, or paste your new token. |
| "Paste the token first, or press 'Skip speaker model'." | The box is empty and no login is saved. Nothing has started. Paste the token and click **Download**. |
| "Download cancelled. Nothing was downloaded." | You clicked **Cancel**. Click **Download Models** again. |
| "The speaker model was NOT downloaded." | You clicked **Skip speaker model**. When no download is running, click **Download Models** again and paste a token. |
| A window **Terms not accepted yet**, or "Access to ... is not granted yet" in the Activity Log | Click **Yes** to open the page (or open the address in b). Do b, signed in to the same account that made the token. Wait until the running download has ended: **Download failed** appears at the top right (**Download Models** is grey until then). Click **Download Models** and paste the token again. If you had already done b, create a new token of the type **Read**. |
| "Hugging Face did not accept the token" | Wait until the download has ended. Copy the whole token again (it starts with `hf_`), or create a new one. Click **Download Models** and paste it. If you had left the box empty to use a saved login, paste a token this time. |
| **Download failed** after you pasted a token | Check the internet connection and the free disk space. Click **Download Models** again and paste the token again. |

#### Afterwards

- The program does not save the token. After **Download finished** you may delete the token on
  <https://huggingface.co/settings/tokens>.
- You do not repeat steps a to d. The model stays on this computer, unless the downloaded model files are deleted.
  Another computer, or another Windows user, needs its own download.
- For your next recording with one voice, set **Speakers in recording** back to **1**.

## The full guide

**The full guide, with every click explained, is [`README.txt`](README.txt).** It is also installed with the program:
click **Help** in the program, or find **Hebrew Voice Transcriber - Read me** in the Start menu. Speaker separation is
in section 5; problems are in section 15.

![The program window](docs/screenshot.png)

> Built with Claude Code: the rules and decisions are the owner's, the program code was written with Claude Code.

## What it does

The program turns **Hebrew voice recordings** (WhatsApp voice messages, recorded phone calls) into a **Word document
made for checking**: timestamps, speakers, and highlighted "listen here" marks. It runs on your own computer: the
audio is not sent anywhere.

- Transcribes `.m4a`, `.ogg`, `.opus`, `.mp3`, `.wav`, `.aac`, `.flac`, `.amr` and `.3gp` files, one file or a folder.
- Never rewrites what the engine heard. Uncertainty is shown, not guessed away. **Legal review** highlighting marks
  these kinds: sound-alike words (such as לא / לו), negations, numbers and amounts, dates and times, money and legal
  terms, names and terms from your own list, low confidence, disagreement between the two passes, language switch,
  uncertain speaker, repetition, possibly invented text, inaudible, difficult and Russian or English passages.
  Words without a mark can be wrong too.
- A star after a flag number, like `[3*]`, means high priority.
- Separates speakers when you set two or more. Names are assigned by you after listening, never guessed from the voice.
  Name the speakers before you type corrections: the Word file with names is a new file.
- Writes a Word report in Hebrew with a verification table, and optionally a separate Excel file that marks hostile
  wording from an editable word list, with the same list for all speakers (interpretation only; the transcript is
  never changed).
- Records the SHA-256 fingerprint of each recording before and after processing; originals are only read.
- Every run writes a new Word file. Earlier ones are kept; your typed corrections stay in the older file.

## Results, evidence and privacy

- Results go to your output folder. The default is `<your user folder>\Documents\Voice Transcripts`, also when Windows
  shows Documents as moved to OneDrive (then it is the Documents folder on this PC, not the OneDrive one).
- The files in the result folder **can be edited**, and the program does not sign them. The Word header shows the
  fingerprint taken **before** processing; the one taken after is in `run_log.json`. The Word file says in red if the
  recording changed meanwhile. Keep the original recordings and an unchanged copy of the result folder in a safe place.
- **Before you share:** the result folder holds the full text, the source file path, all typed names and the hostility
  counts. Share only the `.docx` (and the `.xlsx` only if you mean to).
- The program keeps settings and logs in `%APPDATA%\HebrewVoiceTranscriber`. The **Activity Log** is saved there as
  `activity.log` (older text in `activity.old.log`). It and `console.log` can contain file names: check them before
  you send them to anyone.

## What your computer needs

- Windows 10 or 11, 64-bit. No administrator rights.
- Disk space: about 1 GB for the program, plus the models (about 5 GB; about 3 GB more for the Phone call type).
- 16 GB of RAM is recommended; less has not been tested. A 60-minute recording needs several GB of free memory (about
  5 GB just to prepare it, plus the models). A PC with 8 GB may fail. Close other programs.
- A graphics card is not used.
- On a small screen the program opens maximised; at large Windows scaling you may need to scroll. To make everything
  bigger, use **Scale** under Display in the Windows Settings. The Windows **Text size** setting is not followed, and
  Windows contrast themes are not applied by the program.

## How fast

Everything runs on the processor. On a PC with a Ryzen 7 5825U processor a one-minute voice message takes about
4 minutes; a phone call of the **Phone call** type with speaker separation takes about 8 times its length. Times for
long recordings were never measured: they are estimates. See `README.txt`, section 13.

## Update or remove

- **Update:** close the program, then run the newer Setup over the old one. Your settings, your results and your edited
  `hostility_keywords.txt` are kept.
- **Remove:** close the program, then Windows **Settings > Apps > Hebrew Voice Transcriber > Uninstall**.

What stays on the PC after uninstalling:

| Where | What it is |
|---|---|
| `%APPDATA%\HebrewVoiceTranscriber` | Settings (with the speaker names you typed) and logs (with file names) |
| `%APPDATA%\CallTranscriber` | Only if you used an older version |
| `%USERPROFILE%\.cache\huggingface` | The models. Other programs may use this folder too, and it may hold a saved Hugging Face login: **do not delete it blindly** |
| `Documents\Voice Transcripts` (or the folder you chose) | Your results |
| `hostility_keywords.txt` in the program folder (`%LOCALAPPDATA%\Programs\Hebrew Voice Transcriber`) | The word list, with your changes if you made any |

## What it cannot do / what was not tested

- Release 1 is for **Hebrew**; no accuracy is promised for Russian and English. Their passages are marked "listen
  carefully" **only** with the types **Voice message (faster)** and **Phone call (two Hebrew models, slow)**.
  **Hebrew model only** and **General model only** do not mark them. With **Hebrew model only** they become meaningless
  Hebrew letters and no second model checks the text.
- No speech model can tell sound-alike words apart from sound alone; a person has to decide.
- Names are marked only if they are in your names/terms list. A name of two letters with a Hebrew prefix attached (such
  as ו or ל) is not matched.
- Speaker separation on a mono phone recording makes mistakes, especially with short answers and overlapping speech.
- Not every damage of a recording can be found. Playlist and manifest files are refused.
- The files are not code-signed.

**Not tested:**

- a freshly installed Windows PC;
- Windows 10;
- downloading the models with a real token on a new PC;
- the **Phone call** type run from the program window;
- accuracy on phone calls (it has not been measured);
- a 60-minute recording;
- how the Word and Excel files look in Microsoft Office;
- display scaling of 125-200 % on a real screen;
- a screen reader.

## For developers

Running from the source files is for developers only. The installed program does not need any of this. The Releases
page has no program zip.

Python 3.10 to 3.14; the window is PySide6 (`transcriber/ui/`).

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m unittest discover -s tests
.venv\Scripts\python app.py
```

`Start.bat` does the setup for you: it finds Python (or offers to install it), installs the packages from the internet
on the first run (about 1-2 GB) and starts the program.

`setup\make_zip.ps1` builds a source zip; `build_installer.ps1` builds the Setup program (needs Inno Setup 6). See
`README.txt`, section 20.

## Licence

The program code is under the MIT licence (`LICENSE`). The libraries inside the Setup program and the speech models
have their own licences; the Setup installs `THIRD-PARTY-NOTICES.txt` with the program.

To read the sound of a recording, the installed program uses [FFmpeg](https://ffmpeg.org) as a separate program
(`ffmpeg.exe` in `_internal\ffmpeg`), in the [BtbN](https://github.com/BtbN/FFmpeg-Builds) build under the GNU LGPL,
without x264, x265 or other GPL parts. The exact build and its source are named in `THIRD-PARTY-NOTICES.txt` and in
`installer/ffmpeg_bundle.py`. The licence texts of the libraries inside it are installed in the folder `licenses\ffmpeg`. FFmpeg's own source
code, and the sources of those libraries whose licences ask for it, are attached to the release. The source version contains no
FFmpeg files: `Start.bat` installs the PyAV package from the Python package index on your PC.
