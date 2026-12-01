===============================================================================
  HEBREW VOICE TRANSCRIBER                                        version 0.6.0
  Local transcription of Hebrew voice recordings into Word
  Built with Claude Code (rules and decisions by the owner, code written with
  Claude Code).
===============================================================================

IMPORTANT
---------
The Word document this tool produces is a MACHINE-GENERATED WORKING TRANSCRIPT.
It is not a certified transcript. The original recording is always the
authoritative source. Every transcript must be checked against the audio by a
person before anyone relies on it, especially for legal purposes.

Check that the law where you live allows you to record, process and share the
conversation. A recording holds other people's personal data.

The tool never changes, "improves" or summarises what was said. Where it is
unsure, it says so (highlighting + numbered review flags) instead of guessing.

IS THIS YOUR FIRST TIME?
Take your time. Read ONE step. Do that step. Then read the next one.
The program only reads your recordings. It never changes them.
Start with section 3 (installing), then section 4 (your first transcription).

PHONE CALL, OR ANY RECORDING WITH TWO OR MORE PEOPLE?
Change "Speakers in recording" from 1 to the number of people BEFORE you press
"Start Transcription". With 1, all text is labelled as one speaker. See
section 5.


CONTENTS
--------
  1. What the tool does
  2. What you need
  3. Installing in three steps
  4. Your first transcription, step by step
  5. Two or more people: phone calls and the speaker model
  6. Every button and setting
  7. Assigning speaker names
  8. What you get (output folder)
  9. Reading the Word document
 10. The review flags
 11. Hostility analysis (separate Excel file)
 12. Names / terms list (glossary)
 13. Processing time
 14. Privacy and evidence integrity
 15. If something goes wrong
 16. Known limitations
 17. Quick reference
 18. Words explained
 19. Files and folders
 20. Appendix: running from the source files (developers only)

Words you do not know are explained in section 18.


1. WHAT THE TOOL DOES
---------------------
In short: you give it a voice recording. It gives you a Word document with the
words, and with coloured marks that say "listen here".

- Transcribes Hebrew voice recordings: phone calls (Samsung call recorder
  .m4a), WhatsApp voice messages (.ogg / .opus), and mp3, wav, aac, flac, amr,
  3gp. This version is for HEBREW. Russian and English passages must not be
  relied on without listening. Only the recording types "Voice message
  (faster)" and "Phone call (two Hebrew models, slow)" mark them "listen
  carefully" (a red tag in Hebrew at the start of the line). The types "Hebrew
  model only" and "General model only" do not mark them. English words inside
  Hebrew speech are written as heard, often in Hebrew letters (e.g.
  "לפאוור של" for PowerShell).
- In two recording types, two speech models are compared: in the "Voice
  message" type a Hebrew-trained model and a general multilingual model, in the
  "Phone call" type the large and the fast Hebrew model. Places where they
  disagree are flagged for review. In these two types, Hebrew text comes from a
  Hebrew model; sentences the general model heard as Russian or English are
  taken from the general model (the Hebrew model writes such speech as
  meaningless Hebrew letters) and are marked "listen carefully", because no
  second model checks them. The words the Hebrew model had written at such a
  place are not part of the text; the report shows them beside the mark, in the
  column  גרסה אחרת  ("other version"). The document states which model supplied
  which part.
- One speaker (e.g. a voice message): no speaker separation; if you type exactly
  one name, that name labels the text. Two or more (e.g. a call): you set the
  number of people, the tool separates the speakers (Speaker 1 / Speaker 2),
  and you assign real names after listening.
- Marks places to check, for example: לא/לו and other sound-alike words,
  negations, numbers and amounts, dates and times, money and legal terms, names
  and terms from YOUR OWN list, low confidence, disagreement between the two
  models, inaudible passages, possibly invented text and uncertain speaker
  (section 10). Words without a mark can be wrong too.
- Writes a Word document in Hebrew with timestamps, highlighted flags and a
  verification table with an empty "checked / correction" column.
- Optionally writes a SEPARATE Excel file with a hostility analysis (threats,
  insults, pressure) based on an editable word list, coloured like the
  WhatsApp Chat Report. It is interpretation and never changes the transcript.
- Works completely offline once the program and the models are downloaded.

The program window is in English. The Word document and the Excel file are in
Hebrew.


2. WHAT YOU NEED
----------------
- A computer with Windows 10 or 11, 64-bit.
- 16 GB of RAM (memory) recommended; less has not been tested. A 60-minute
  recording needs several GB of FREE memory (about 5 GB just to prepare it,
  plus the models). A PC with 8 GB may fail. Close other programs.
- Free disk space: about 1 GB for the program, plus about 5 GB for the
  models. The "Phone call" recording type needs about 3 GB more.
- An internet connection to download the Setup file and the models.
- Microsoft Word (or another program that opens .docx) to read the results.
- A program that opens .xlsx files (for example Microsoft Excel), if you want to
  read the hostility analysis.
- Nothing has to be installed in advance. The Setup program contains Python and
  everything else.
- No administrator rights.
- A graphics card is not used; everything runs on the processor.
- No account, if only one person speaks in your recordings. For two or more
  speakers you also need a free Hugging Face account, and for that an e-mail
  address whose messages you can read (section 5).


3. INSTALLING IN THREE STEPS
----------------------------
You do this once. In short:

  STEP 1 - Download ONE file: HebrewVoiceTranscriber-Setup.exe
  STEP 2 - Double-click it and click through the pages.
  STEP 3 - Start the program, press "Download Models" once, then transcribe.

The same steps follow in detail.

If the program is already installed on this computer, go to STEP 3.


STEP 1 - Download the Setup file
--------------------------------
WHAT: Open this address in your web browser (for example Chrome or Edge):

    https://github.com/t605/hebrew-voice-transcriber/releases

This is the "Releases" page of the program on GitHub, the website where the
program is published. Under the newest version, find the list called "Assets".
If you do not see any files, click the word "Assets" to open the list. Click
this file, and only this file:

    HebrewVoiceTranscriber-Setup.exe

YOU WILL SEE: your browser downloads the file. It is about 270 MB, so it
can take some minutes. Wait until the download is finished.

The other files in the list are NOT for you. Do not download them:
    ffmpeg-source-8dca1586f4.tar.gz   FFmpeg's own source code is attached.
                                      (FFmpeg is the audio reader inside.)
    ffmpeg-library-sources-autobuild-2026-10-31-12-59.tar
                                      Source code of libraries inside FFmpeg.
    Source code (zip)                 GitHub adds these two to every release by
    Source code (tar.gz)              itself.

WHERE THE FILE IS: normally in your Downloads folder. To open it, hold the
Windows key on the keyboard and press E. A window with your folders opens
(File Explorer). Click "Downloads" on the left.

IF you do not see the .exe ending: Windows often hides it. The file is then
shown as "HebrewVoiceTranscriber-Setup".
IF your browser warns about the file: check that you downloaded it from this
project's Releases page. If you did, choose to keep it. If you are not sure,
stop and ask a helper (a person who knows computers well).
IF the file is not in the Assets list: stop and ask a helper. Do not download a
program with this name from another website.


STEP 2 - Install it
-------------------
WHAT: Double-click the file. "Double-click" means: put the mouse pointer on the
file and press the left mouse button twice, quickly.
YOU WILL SEE: the Setup window, or first a blue box (see below).
IF NOTHING HAPPENS: wait a few seconds. Then double-click once more.

THE BLUE BOX
YOU MAY SEE: a box with the words "Windows protected your PC". Windows shows it
because the program is not digitally signed (the author has not bought a
certificate for it). Do the next three things ONLY for a file that you
downloaded from this project's Releases page.
  1. Click the words "More info".
  2. Check the file name: HebrewVoiceTranscriber-Setup.exe
  3. Click the button "Run anyway".
YOU WILL SEE: the Setup window.
IF THERE IS NO "Run anyway" BUTTON: some Windows 11 computers have a protection
called "Smart App Control" that blocks programs Windows does not know. Stop, and
ask a helper.

IF WINDOWS ASKS "Do you want to allow this app to make changes to your device?":
the Setup needs no administrator rights, so this question should not appear.
Answer "No" and ask a helper.

THE SETUP PAGES
WHAT: On each page, press one button at the bottom of the window.
  1. A page with a tick box "Create a desktop shortcut". Leave it ticked.
     Press "Next".
  2. A page "Ready to Install". Press "Install".
  3. A bar fills up. Wait. Do not close the window.
  4. The last page has a tick box "Launch Hebrew Voice Transcriber". Leave it
     ticked. Press "Finish".
YOU WILL SEE: the program window opens.
IF the Setup says the program is running: close the program window, then
continue.

The Setup asks for no administrator rights and for no other software: Python,
the libraries and the Microsoft C++ runtime files are inside. The program is
installed for your Windows user only, in
    %LOCALAPPDATA%\Programs\Hebrew Voice Transcriber
You do not need to open that folder to use the program.


STEP 3 - Start the program and download the models
--------------------------------------------------
The "models" are large files that do the speech recognition. They are not inside
the Setup. You download them once, from the website huggingface.co.

3a. START THE PROGRAM
WHAT: If it is not open yet, double-click "Hebrew Voice Transcriber" on the
desktop. Or press the Windows key, type  Hebrew Voice  and click "Hebrew Voice
Transcriber" in the list.
YOU WILL SEE: a window with the title "Hebrew Voice Transcriber", next to it
(or under it, in a narrow window) the words "Hebrew · local · originals never
changed", and the word "Ready" at the top right.
IF you see "The program is already open": use the window that is on the taskbar
(the bar at the bottom of the screen).

3b. CHECK ONE SETTING
WHAT: In the block "2. Transcription Settings", look at "Speakers in recording".
YOU WILL SEE: 1. This is the setting for a new installation.
IF it shows another number or "Auto": you used an earlier version, and your
saved setting was kept. For a first test with one voice, click the box and
choose 1.

3c. PRESS "Download Models"
WHAT: Check that you have internet and at least 6 GB of free disk space (9 GB
for the type "Phone call"). Click the button "Download Models" in the block "3. Processing Control". Press it
once.
YOU WILL SEE:
  - at the top right: "Downloading models";
  - a line such as "Downloading model 1 of 2: ..." with the model's name;
  - a moving bar. It does NOT show how much is done;
  - in the "Activity Log", a line that says how many GB will be downloaded and
    how much disk space is free. Each finished model gets a line that starts
    with "OK:".
About 5 GB must arrive, so it can take a long time. Do not close the window. A
download cannot be paused or stopped.
AT THE END YOU WILL SEE: "Download finished" at the top right, and the line
"Models downloaded. Press Start Transcription."
IF you see "Low disk space" with the question "Download anyway?": press "No",
free some disk space, and press "Download Models" again. ("Yes" tries the
download anyway.)
IF you see "Download failed": check the internet. Then press "Download Models"
again.
IF you see "All required models are already installed.": press "OK" and go on.
IF a window "Hugging Face token" opens: "Speakers in recording" is not 1. For
one speaker, press "Skip speaker model". The other models are then downloaded
and the speaker model is skipped. The bottom line then says "The speaker model
was NOT downloaded." When no download is running, set "Speakers in recording"
to 1. (The button "Cancel" downloads nothing.) For two or more speakers, follow
section 5.

With "Speakers in recording" set to 1 you need no account, no terms and no
token. The program then leaves out the speaker model.

The installation is done. Now do your first transcription (section 4).


LATER: START, UPDATE, REMOVE
----------------------------
Start:  double-click "Hebrew Voice Transcriber" on the desktop, or find it in
        the Start menu. The Start menu also holds "Hebrew Voice Transcriber -
        Read me", which opens this file.
Update: close the program, then run the newer Setup over the old one. Your
        settings, your results and your edited hostility_keywords.txt are kept.
Remove: close the program. Then: Windows Settings -> Apps -> Hebrew Voice
        Transcriber -> Uninstall. (Windows 11 lists programs under "Installed
        apps", Windows 10 under "Apps & features".)

WHAT STAYS ON THE PC AFTER UNINSTALLING:
  %APPDATA%\HebrewVoiceTranscriber
        Settings (with the speaker names you typed) and logs (with file names).
  %APPDATA%\CallTranscriber
        Only if you used an older version of the program.
  %USERPROFILE%\.cache\huggingface
        The downloaded models. Other programs may use this folder too, and it
        may hold a saved Hugging Face login. Do NOT delete it blindly: ask a
        helper if you are not sure.
  Documents\Voice Transcripts (or the output folder you chose)
        Your results.
  hostility_keywords.txt in the program folder
        The word list, with your changes if you made any.
Delete only what you are sure you no longer need. Section 19 lists the folders.

For an administrator or a script, installing without any window:
    HebrewVoiceTranscriber-Setup.exe /VERYSILENT


4. YOUR FIRST TRANSCRIPTION, STEP BY STEP
-----------------------------------------
Start with a SHORT recording in which ONE person speaks, for example a voice
message of about one minute.

STEP 1 - Put the recording on the computer
FIRST: Check that the law where you live allows you to record, process and
share the conversation. A recording holds other people's personal data.
WHAT: Copy the recording from your phone to the computer. How to do this depends
on your phone and your app. For example: connect the phone with a cable and copy
the file, or send the file to yourself. If you send it over the internet, it
passes through that service. Copy the file; keep the original on the phone,
unchanged.
YOU WILL SEE: a sound file on the computer, with a name that ends in .ogg,
.opus, .m4a, .mp3 or another type listed in section 1.

STEP 2 - Give the recording its own folder
WHAT: Make a new folder in a place that is not copied to the internet. On many
PCs the Desktop, Documents and Pictures are copied to OneDrive, so do not use
them. Open File Explorer (the yellow folder icon on the taskbar), click the
address bar at the top, type  %USERPROFILE%  and press Enter. Right-click an
empty place (press the RIGHT mouse button once), choose "New", then "Folder",
type  Recordings  and press Enter. Put the recording into it.
WHY: results are saved in a different folder, so originals and results do not
mix.

STEP 3 - Choose the recording
WHAT: In the program, in the block "1. Recording Sources", click "File...".
YOU WILL SEE: a window "Choose a recording".
WHAT: Open your folder, click the recording once, then click "Open".
YOU WILL SEE: the location of the file in the box "Recording(s)".
(To process all recordings of one folder, click "Folder..." instead and choose
the folder. Sub-folders are not included.)

STEP 4 - Look at the output folder
YOU WILL SEE: the box "Output folder" is already filled in. At first it is
    <your user folder>\Documents\Voice Transcripts
You can leave it. (To choose another one, click "Browse..." next to it.)
IF Windows shows your Documents folder as moved to OneDrive: the program still
uses the Documents folder on this PC, not the OneDrive one. To see your results,
use the button "Open Output Folder".

STEP 5 - Check the settings
In the block "2. Transcription Settings":
  Recording type          "Voice message (faster)"
  Speakers in recording   1
  Speaker names           The box is empty at first. If you want a name in the
                          document, type exactly ONE name. With an empty box, or
                          with two names in it, no name is used, and the
                          document says "דובר 1" (Speaker 1). The program
                          remembers the box: CLEAR it when the next recording
                          is another person.
  Highlighting            "Legal review (all risks)"
  Hostility analysis      Ticked at first. It makes an extra Excel file
                          (section 11). Click the box to untick it if you do not
                          want that.
  Names / terms list      Leave empty for now (section 12).

STEP 6 - Start
WHAT: Click "Start Transcription".
YOU WILL SEE: "Transcribing" at the top right. Messages appear in the "Activity
Log". A line shows which file and which step, with a percentage and a bar.
IF a window "Check before starting" opens first: read it. It appears, for
example, when you typed a name: that name will be written as the speaker of
every line. If this is right, press "Yes". If not, press "No": nothing starts.
Correct the settings and click "Start Transcription" again. (All cases are
listed in section 6.)
IF you see "No recordings": do step 3 again.
IF you see "Models missing": press "OK", then press "Download Models".
IF you see "The output folder is inside the recordings folder.": press "No",
choose an output folder somewhere else, and start again.

STEP 7 - Wait
It takes longer than the recording itself. On the test PC (Ryzen 7 5825U) a
one-minute voice message takes about 4 minutes; your computer can be faster or
slower (section 13). The percentage counts steps, not time: it can move slowly.
Do not close the window and do not switch the computer off. The program keeps
the computer from sleeping while it works.
If the window is closed or the PC restarts (also for a Windows update), the
step that is running is lost. Finished steps are kept.
AT THE END YOU WILL SEE: "Finished" at the top right and "Done" by the bar.
IF you see "Finished with errors": read the Activity Log (section 15).

STEP 8 - Open the Word document
WHAT: Click the tab "Output Files". Word files (ending in .docx) are at the
top of the list. The newest one is first and already selected. Double-click it
(or click it and press Enter).
YOU WILL SEE: the transcript opens in Word. It is in Hebrew.
(The button "Open Output Folder" opens the folder with all the result files.)
IF it does not open: you need Microsoft Word or another program that opens .docx
files.

STEP 9 - Check it against the audio
WHAT: Play the recording and read along. Listen carefully at every coloured
place. Write corrections in the table of section 4 of the Word document, in the
last column (see section 9 of this guide). Text without a mark can be wrong too.


5. TWO OR MORE PEOPLE: PHONE CALLS AND THE SPEAKER MODEL
--------------------------------------------------------
ONLY FOR 2 OR MORE SPEAKERS. If one person speaks, skip this section.

Two separate settings matter. Changing one does NOT change the other.

  "Speakers in recording"  How many people speak. It is 1 on a new
                           installation. With 1, all text is labelled as one
                           speaker.
  "Recording type"         Which speech models are used. Choosing "Phone call
                           (two Hebrew models, slow)" does NOT change the
                           number of speakers.

STEP 1 - Set the number of people (every time you have a call)
WHAT: Click the box "Speakers in recording" and choose 2, 3 or 4: the number of
people who speak. If you do not know the number, choose "Auto".
YOU WILL SEE: your choice in the box.

STEP 2 - Choose the recording type
WHAT: For a phone call you can choose "Phone call (two Hebrew models, slow)" in
the box "Recording type". It is the slowest type (section 13). Accuracy on phone
calls has not been measured.
YOU WILL SEE: your choice in the box.
IMPORTANT: this type needs one more model, about 3 GB. You download it in
step 4, with this type selected.

STEP 3 - Permission for the speaker model (once only): do a, b and c
WHEN YOU NEED THIS: only for 2 or more speakers (or "Auto"). With 1 speaker you
need no account. If the speaker model is already on this computer, you do not
need to do a, b and c again.
WHY: the speech models download without any account. Only one model is
different. The SPEAKER-SEPARATION model (pyannote/speaker-diarization-
community-1) is "gated": its authors require each user to accept their terms
once.
WHAT IS HUGGING FACE: a website (huggingface.co) where people publish "models",
large files that programs use. Your recordings are NOT sent there. The account
and the token (explained in c) are used for this one model only. The other
models are downloaded without any token.

YOU NEED:
  - an e-mail address whose messages you can open and read;
  - a web browser (for example Chrome or Edge) and the internet.
YOU DO NOT NEED:
  - a paid plan (for example "Pro" or "Team") or any payment;
  - to install anything else, or to download anything from the website yourself;
  - to know anything about programming.

Do a, b and c BEFORE you press "Download Models". They happen in your web
browser, not in the program. To open a web address: click the address bar at the
top of the browser, type the address, and press Enter. A website can change how
it looks; look for the words below.

  a. CREATE A FREE ACCOUNT
     WHAT: Open this address:  https://huggingface.co/join
     YOU WILL SEE: the boxes "Email Address" and "Password", and a button
     "Next".
     WHAT: Type your e-mail address. Make up a new password for this website
     and keep a note of it. Click "Next".
     IF the website asks for more, for example a user name, your name, or
     agreement to its terms: fill it in and continue. Your user name will later
     be shared with the authors of the model (see b).
     IF the website sends you an e-mail to confirm your address: open that
     e-mail and click the link in it.
     IF you expect that e-mail and cannot find it: wait a few minutes, and look
     in the "Spam" (junk) folder too.
     IF you already have an account: do not make a second one. Sign in.

  b. ACCEPT THE TERMS OF THE MODEL
     READ THIS BEFORE YOU PRESS THE BUTTON: your user name and your e-mail
     address are shared with the authors of the model. They may occasionally
     e-mail you news about their models and services. IF you do not want this,
     do not press the button. You can still use the program for recordings with
     one speaker.

     WHAT: Stay signed in. Open this address:
         https://huggingface.co/pyannote/speaker-diarization-community-1
     YOU WILL SEE: a short form.
     IF you see "You need to agree to share your Hugging Face information to
     access this model" with the links "Log in" and "Sign Up": you are not
     signed in. Click "Log in", sign in, and open the address again.
     WHAT: Fill in the form:
         "Company/university"  Type your company or school. If you have none,
                               type  Private
         "Use case"            Click the list and choose "Other" (the last
                               item).
     WHAT: Press the button under the form that starts with "Agree".
     YOU WILL SEE: access is given automatically; no person has to approve it.
     IGNORE the instructions for programmers on the same page (words such as
     "pip install", and lines of code). Do not download anything there.

  c. CREATE A TOKEN
     A "token" is a long secret code that starts with hf_. It lets the program
     download the model with your account. Treat it like a password.
     WHAT: Stay signed in. Open this address:
         https://huggingface.co/settings/tokens
     WHAT: Click "Create new token" (it may be called "New token").
     WHAT: Choose the type "Read".
         NOT "Fine-grained": it needs extra settings.
         NOT "Write": it gives more rights than are needed.
     WHAT: Give the token any name, for example  transcriber  . Then press the
     button that creates it.
     YOU WILL SEE: the new token. It starts with hf_.
     WHAT: Copy it AT ONCE: select the whole code and press Ctrl and C
     together (or click a copy button, if you see one). Expect that it is shown
     only once. Copy nothing else until you have pasted it (step 4).
     IF you lost it: delete that token on the same page and create a new one.
     Send the token to NOBODY, not even to a helper. Paste it only into this
     program.

STEP 4 - Download the speaker model (this is d)
  d. PASTE THE TOKEN INTO THE PROGRAM
     WHAT: Go to the program. Check that "Speakers in recording" shows 2, 3, 4
     or "Auto" (and, if wanted, that "Recording type" shows "Phone call (two
     Hebrew models, slow)"). Click "Download Models".
     YOU WILL SEE: a window "Hugging Face token". At the top is a note: your
     user name and e-mail address are shared with the model's authors (see b).
     Below it are short instructions, a box, and three buttons:
         "Download"            downloads, with the token from the box
         "Skip speaker model"  downloads the other models only
         "Cancel"              downloads nothing
     WHAT: Click in the box "Paste the token here" and press Ctrl and V
     together.
     YOU WILL SEE: dots instead of letters. This is normal.
     WHAT: Click "Download".
     YOU WILL SEE: "Downloading models" at the top right, a moving bar (it does
     not show how much is done), and a line such as "Downloading model 1 of 1:
     speaker-diarization-community-1". The speaker model is downloaded first; it
     is small (about 0.1 GB). Other models that are still missing follow; the
     one for "Phone call" is about 3 GB.
     AT THE END YOU WILL SEE: "Download finished" at the top right.

IF no "Hugging Face token" window opens: check "Speakers in recording". If it
shows 1, choose the number of people and click "Download Models" again. If it
does not show 1, the speaker model is already on this computer: wait for the
download to finish, or press "OK" if the program says "All required models are
already installed."
IF the window says that a Hugging Face login is already saved on this PC: leave
the box empty and click "Download" to use it, or paste your new token.
IF you see "Paste the token first, or press 'Skip speaker model'.": the box is
empty and no login is saved. Nothing has started. Paste the token and click
"Download" again.
IF you click "Cancel": nothing is downloaded. The Activity Log says "Download
cancelled. Nothing was downloaded."
IF you click "Skip speaker model": the speaker model is skipped. Other missing
models are still downloaded. The bottom line says "The speaker model was NOT
downloaded." When no download is running, click "Download Models" again and
paste a token.
IF you see "Not enough disk space": see section 3, step 3c.

IF a window "Terms not accepted yet" opens, or the Activity Log says "Access to
... is not granted yet": read the note at the top of the window. Click "Yes" to
open the page (or open the address in b). Do b, signed in to the same account
that made the token. Wait until the running download has ended: the top right
shows "Download failed". ("Download Models" is grey until then.) Press "Download
Models" and paste the token again.
IF you had already done b with that account: the token may have the wrong type.
Create a new token of the type "Read" (c) and use that one.
IF the Activity Log says "Hugging Face did not accept the token": wait until the
download has ended. Copy the whole token again (it starts with hf_), or create a
new one (c). Press "Download Models" and paste it. If you had left the box empty
to use a saved login, paste a token this time.
IF the Activity Log says "Download failed for ..." (for example with the words
"is incomplete; please try again"): check the internet connection and the free
disk space. Press "Download Models" again. If the token window opens, paste the
token again.

AFTERWARDS
- The program does not save the token. After "Download finished" you may delete
  the token on the website: https://huggingface.co/settings/tokens
- You do not repeat a to d. The model stays on this computer, unless the
  downloaded model files are deleted. Another computer, or another Windows user,
  needs its own download.
- For your next recording with one voice, set "Speakers in recording" back to 1
  (step 6).

STEP 5 - Transcribe and name the speakers
WHAT: Press "Start Transcription".
YOU WILL SEE: "Transcribing", and at the end "Finished".
WHAT: Then name the speakers (section 7) BEFORE you type any correction into
Word.

STEP 6 - Change back afterwards
The program remembers your settings when a transcription starts, when you press
"Download Models", and when you close the window. For your next voice message,
set "Speakers in recording" back to 1, and "Recording type" back to "Voice
message (faster)". Clear "Speaker names" if the next recording is another
person.

FORGOT TO CHANGE THE NUMBER?
Set the right number, press "Download Models" if the speaker model is missing,
and press "Start Transcription" again on the same file, with the same recording
type and output folder. Finished passes are reused, so only the missing work is
done. A new Word file is written; the old one stays, with anything you typed
into it.

Without the speaker model you can still transcribe recordings with one
speaker: set "Speakers in recording" to 1 (it is only needed for 2 or more).


6. EVERY BUTTON AND SETTING
---------------------------
The window has four blocks: 1. Recording Sources, 2. Transcription Settings,
3. Processing Control and the results area. The status word at the top right
(Ready, Transcribing, Paused, Stopping, Stopped, Finished, Finished with
errors, Downloading models, Download finished, Download failed) tells you what
the program is doing. "Help" opens this file. A greyed button with a dashed
edge cannot be used at the moment. The main controls can be reached with the Tab
key; Space or Enter presses a button.

THE SIZE OF THE WINDOW AND THE TEXT
On a small screen the program opens maximised (it fills the screen). With large
Windows scaling you may need to scroll. To make everything bigger, use "Scale"
under Display in the Windows Settings. The Windows "Text size" setting is not
followed, and Windows contrast themes are not applied by the program.

Recording(s)       "File..." for one recording, or "Folder..." for all
                   recordings in a folder (sub-folders are not included).
Output folder      Where the results go. At first it is
                   <your user folder>\Documents\Voice Transcripts (the local
                   Documents folder, also when Windows shows Documents as moved
                   to OneDrive). Keep it SEPARATE from the folder with the
                   original recordings (the program warns you otherwise).
Names / terms list Optional text file, see section 12.
Recording type     Voice message (faster) - a WhatsApp message or dictation:
                       the Hebrew "turbo" model writes, the general model
                       checks it.
                   Phone call (two Hebrew models, slow) - the large Hebrew model
                       writes the main text; where it wrote nothing but the
                       turbo model heard speech, the turbo text is inserted and
                       marked "listen carefully"; the two Hebrew models are
                       compared, and the general model finds Russian/English.
                       Three models: the slowest option.
                   Hebrew model only - one model, fast; Russian or English
                       sentences become meaningless Hebrew letters and are
                       NOT marked, and no second model checks the text: only
                       for purely Hebrew recordings.
                   General model only - one model, weaker on Hebrew. Russian
                       and English passages are NOT marked "listen carefully",
                       and no second model checks the text.
                   "Download Models" downloads what the selected type needs.
                   After you change the type, press it again if the program says
                   "Models missing".
Speakers in        1 (the setting on a new installation) = one person speaks (a
recording              voice message, a dictation): no speaker separation, and
                       if you type exactly one name under "Speaker names", that
                       name labels the whole text.
                   2, 3, 4 = that many people (a phone call): the speakers are
                       separated; you choose who is who after listening
                       (section 7). Needs the speaker model (section 5).
                   Auto = the program estimates the number of speakers. Needs
                       the speaker model too.
                   If you used an earlier version, your saved number is kept.
Speaker names      Comma-separated names; empty at first. With 1 speaker and
                   one name, the name is used directly; otherwise the names
                   are offered in the naming dialog. The names are remembered:
                   clear the box when the next recording is another person.
Highlighting       Legal review (all risks), the default - these kinds are
                   marked: sound-alike words (such as לא/לו), negations,
                   numbers and amounts, dates and times, money and legal terms,
                   names and terms from YOUR OWN list, low confidence,
                   disagreement between the two passes, language switch,
                   uncertain speaker, repetition, possibly invented text,
                   inaudible, difficult passage, Russian/English passage (see
                   section 10). Words without a mark can be wrong too.
                   Clean reading (uncertain only) - only uncertain places are
                   marked in the text: disagreement between the two passes, low
                   confidence, uncertain speaker, repetition, possibly invented
                   text, inaudible, difficult passage, Russian/English passage.
                   All flags are still listed in the report at the end.
Hostility analysis Tick to also write the separate hostility Excel file
                   (section 11).

Start Transcription
                   Begins. While a job runs the settings are locked.
                   It FIRST asks "Check before starting" in these cases:
                   - "Speakers in recording" is 1 and one name is typed: the
                     name will label every line of every chosen recording;
                   - "Speakers in recording" is 1 and two or more names are
                     typed: the names are not used;
                   - the type is "Phone call" and "Speakers in recording" is 1:
                     the two sides are not separated;
                   - the type is "Voice message" and "Speakers in recording" is
                     not 1: one voice can be split into several speakers.
                   Answer "Yes" to start. Answer "No": nothing starts.
Pause / Resume     Pauses after the current sentence; press again to continue.
                   A pause does not survive closing the window.
Stop               Asks "Stop the transcription?". "Yes" stops after the current
                   sentence. The step that is running is lost (on a long
                   recording this can be hours of work). Finished steps
                   are saved: pressing Start Transcription again on the same
                   file, with the same output folder, uses them again.
                   The running step is also lost if the window is closed or the
                   PC restarts (also for a Windows update).
Download Models    See sections 3 and 5. A moving bar is shown; it does not show
                   how much is done. The Activity Log says the size in GB and
                   the free disk space. If the free space looks too small, the
                   program asks "Download anyway?". A download cannot be paused
                   or stopped.

Results area:
Activity Log       Every message of the program; you can select and copy it. It
                   is also saved to the file
                   %APPDATA%\HebrewVoiceTranscriber\activity.log
                   (older text: activity.old.log). It contains file names.
Output Files       The files of the newest result folder: Word files first (the
                   newest on top and already selected), then Excel files, then
                   the rest. Double-click a file (or select it and press Enter)
                   to open it.
Progress line      "File 2 of 3 - step - 14%": which recording, which step, and
                   how far through THIS recording's steps. The percentage is
                   not a measure of time: some steps are much slower.
Export Word with Names
                   See section 7.
Open Output Folder Opens the newest result folder, or the output folder.

"Finished with errors" means that at least one recording failed or needs a
check: for example it may be damaged or incomplete, it changed during the run,
or the hostility Excel file was not written. Read the Activity Log. The other
recordings were still processed.

After a run of two or more recordings (a folder), the Activity Log ends with a
"Summary": OK, CHECK or FAILED for each recording.

The computer is kept awake while a job runs. Do not close the window during a
job. If you try, you are asked to confirm; the step that is running is then
lost.


7. ASSIGNING SPEAKER NAMES
--------------------------
One speaker: set "Speakers in recording" to 1 and type the name under
"Speaker names" BEFORE you click "Start Transcription". The Word file then shows
that name, and its header says the name was set in the settings. Nothing else is
needed.

Two or more speakers: the first Word file uses neutral labels ("דובר 1",
"דובר 2", which means Speaker 1, Speaker 2). To put real names in:

NAME THE SPEAKERS FIRST, CORRECT AFTERWARDS. The _names file is a new file
made from the transcript: corrections you typed into an earlier Word file are
not in it.

STEP 1
WHAT: Press "Export Word with Names" (if you just processed a file it is used;
otherwise choose its transcript.json in the window "Choose transcript.json"; it
is in the result folder of that recording).
YOU WILL SEE: a window "Assign speaker names". For each speaker it shows up to
three sample sentences with timestamps. A timestamp such as [00:01:20] means:
1 minute and 20 seconds after the start.

STEP 2
WHAT: Check the recording name and result folder at the top of that window.
"Choose another transcript..." opens a different one.

STEP 3
WHAT: LISTEN to the recording at those times. Then, for each speaker, click the
box with the name and choose the right name, or type it. A typed name is used
exactly as you typed it.

STEP 4
WHAT: Click "Export" (or Tab to it and press Space or Enter; Enter pressed
anywhere else in that window does nothing).
YOU WILL SEE: a second Word file <name>_names.docx is created and opened. The
document states that names were assigned manually by the user.
IF you see "Two speakers have the same name" with "Export anyway?": press "No"
and correct the names, or "Yes" if you really want it.

If the folder already holds a hostility Excel file, it is written again with
the new names, even when its box is not ticked. Writing the files of a long
recording can take a minute or more; the Export button is greyed out meanwhile.
If a new run changed the transcript while the naming window was open, nothing is
exported: press "Export Word with Names" again.
Names are never guessed from the voice by the program.


8. WHAT YOU GET (OUTPUT FOLDER)
-------------------------------
For every recording a folder  <recording name>_<first 8 characters of SHA-256>
is created in the output folder, containing:

  <recording name>.docx        The transcript (neutral speaker labels, or the
                               one name you typed for a single speaker).
  <recording name>_names.docx  After "Export Word with Names".
  <recording name>_hostility.xlsx  Hostility analysis (section 11), if ticked.
                               Earlier versions are kept beside it.
  transcript.json              Transcript + flags (used for re-export).
  transcript_previous*.json    Earlier transcripts, kept when a new run starts.
  transcript_with_names*.json  The same, if the earlier one had speaker names.
  run_log.json                 Record of the newest run: SHA-256 of the
                               recording before processing and (finished run)
                               after, file size and date, call time from the
                               file name, models, which model version made each
                               part, whether a saved part was reused, versions,
                               settings, timings, and the SHA-256 of the files
                               the run wrote. A run that did not finish says
                               "stopped" or "failed".
  run_log_earlier*.json        Records of earlier runs.
  pass_<name>_<model>.json     Raw output of each pass (also used to resume),
                               for example pass_hebrew_ivrit-turbo.json
  diarization_<number>.json    Raw speaker-separation output (2 or more
                               speakers), for example diarization_2.json or
                               diarization_auto.json

A "*" above stands for nothing, or for a date and time added to the name.
You normally open only the .docx and .xlsx files. Leave the .json files where
they are. "Export Word with Names" changes transcript.json and writes an
existing hostility file again; run_log.json is not updated then, so its
fingerprints of these two files no longer match.

EVERY run writes a NEW Word file. Earlier Word files are kept, because you may
have typed corrections into them; your corrections stay in the older file and
are not copied into the new one. When a file with that name exists, the new
Word file gets the date and time added to its name, for example
<recording name>_20261128_213000.docx. The newest file is the one with the
latest date in its name. You can choose a kept transcript_with_names*.json with
"Choose another transcript..." to export from it; the kept copy itself is only
read.

A finished pass or speaker separation is saved and used again when the same one
is needed for the same recording and output folder, also after you switched the
recording type or the number of speakers and then switched back.

BEFORE YOU SHARE: the result folder holds the full text, the full path of the
source file, all names you typed and the hostility counts. Share only the .docx
(and the .xlsx only if you mean to). Do not send the whole folder.


9. READING THE WORD DOCUMENT
----------------------------
The document is in Hebrew. Its parts:

Header       Source file, SHA-256 fingerprint (taken BEFORE processing),
             size/date, recording time taken from the file name (Samsung call
             recorder and WhatsApp names; marked "not verified"), duration (row
             משך), models used, which model supplied the text, how speakers and
             names were set, which highlighting was used, number of flags.
Warning      A red line in Hebrew near the top, starting with אזהרה ("warning"),
             appears if the recording may be damaged or incomplete, holds more
             sound than the file says (for example joined recordings), has
             more than one sound track, or changed while it was processed
             (section 15).
Section 1    Headed תמלול אוטומטי (כפי שהפיק מנוע הזיהוי, ללא עריכה):
             "automatic transcript, as the engine produced it, not edited". One
             paragraph per speaker turn, [HH:MM:SS] Speaker: text. Hebrew
             paragraphs run right-to-left, Russian paragraphs left-to-right.
             Flagged words are highlighted and followed by their flag number(s)
             in red [n]. A star after a number, as in [3*], means high priority
             (readable without colour). A grey status at the end of a
             paragraph: דורש בדיקה (requires review), תמלול משוער (possible
             transcription), לא נשמע (inaudible). Inaudible speech appears as
             [לא נשמע 00:04:12–00:04:15].
Section 2    Unclear or ambiguous portions, with a priority column: low
             confidence, disagreement between passes (with the other pass's
             version), possibly invented text, repetition, inaudible, uncertain
             speaker, difficult passage, Russian/English passage.
Section 3    Language summary: words per language and per speaker, and the
             places where the language switches.
Section 4    Verification report: every flag, most important first, with an
             empty column "נבדק ✓ / תיקון" for the person checking.
             CORRECTIONS ARE WRITTEN HERE, NEVER INTO SECTION 1, so it always
             stays visible what the machine wrote and what a person changed.
Section 5    Translation: not produced.

Colours:  red = high priority, orange = medium, yellow = low.
A star after a flag number means high priority.
With "Clean reading (uncertain only)" only uncertain places are marked in
section 1. Section 4 always lists every flag; sections 2 and 3 list their own
kinds, whatever the highlighting.


10. THE REVIEW FLAGS
--------------------
A flag means "listen here": a transcription error at this spot could change
the meaning. It is never a statement about what the speaker meant. Words without
a mark can be wrong too. Negations, number words, dates and money/legal terms
are found with fixed word lists. Flags that compare two models appear only with
"Voice message (faster)" and "Phone call (two Hebrew models, slow)".

HIGH (red, and a star after the number)
  לא / לו            Sound identical ("no" / "to him"). ALWAYS flagged.
  Negations          אין, בלי, אף, שום, никогда, нет ...
  Numbers, amounts   Digits, number words, ₪, שקל, тысяч ...
  Dates and times    מחר, בשעה, ימי השבוע, months, завтра ...
  Passes disagree    ...when it touches one of the words above or a name.
  Possibly invented  Known phantom phrases, or text where the engine thinks
                     nobody spoke.
  Repetition         The same words repeated. Listen: it may really have been
                     said (people repeat themselves), or the engine looped.
  Difficult passage  The two models differ greatly (one wrote far fewer words),
                     or (phone call) the text was recovered from the faster
                     model because the large one wrote nothing. A red tag on
                     the line: listen carefully.
  Foreign passage    A Russian or English passage ("listen carefully"): written
                     by the general model alone, no second opinion. The line
                     gets a red tag. Only with "Voice message (faster)" and
                     "Phone call (two Hebrew models, slow)".
MEDIUM (orange)
  אם/עם, אל/על, не/ни   Sound-alikes that are very frequent.
  Low confidence     The engine itself was unsure (grouped per phrase).
  Passes disagree    The two models heard different words.
  Names / terms      Matches from YOUR OWN names list only (section 12).
  Money / legal      מזונות, העברה, הסכם, עורך דין, алименты, суд ...
  Speaker            Overlapping speech, very short turns, unknown speaker.
  Inaudible          Speech detected but nothing could be transcribed.
LOW (yellow)
  Language switch    A Russian or English word inside a Hebrew sentence, or vice versa.

Expect many flags: לא/לו alone occurs roughly 400-500 times per hour of
conversation. Suggested order of review: all red flags first, then orange.
The full transcript should still be checked against the audio.


11. HOSTILITY ANALYSIS (SEPARATE EXCEL FILE)
--------------------------------------------
When "Hostility analysis (separate Excel file)" is ticked, every recording also
gets  <recording name>_hostility.xlsx  in its output folder. It uses the same
logic and colours as the WhatsApp Chat Report tool.

This is INTERPRETATION, kept apart from the transcript on purpose: the Word
transcript stays a neutral record of what was said, and can be shared without
this analysis. A coloured row means that a word or phrase from the list was
found - not a finding about what the speaker meant. The same list is applied
to ALL speakers.

Sheets (right-to-left, headers in Hebrew):
  סקירה     The whole call, one row per speaker turn, in order, so the
            context of every line is visible. Rows are coloured:
              red    = איום (threat)
              orange = עלבון / השפלה (insult / humiliation), text in bold
              yellow = לחץ / עוינות (pressure / hostility)
            Columns: time, speaker, language, the transcript text (exactly as
            in the Word document), automatic level, what was found,
            transcription reliability, manual level (drop-down), notes.
  רשימה     Only the rows where something was found, with a link to each.
  הוראות    How to work with the file, source file and SHA-256 fingerprint.

Transcription reliability column - a hostile word is only as good as its
transcription:
  לא מאומת            The matched word itself is uncertain in the transcript
                      (low confidence, the two models disagree, or possibly
                      invented). It may not have been said: listen first.
                      Also used for any match inside a Russian or English
                      passage marked "listen carefully": no second model
                      checked it.
  שיוך הדובר אינו ודאי  Overlapping speech, very short turn or unknown
                      speaker: confirm WHO said it.
  יש לבדוק את התמלול    A sound-alike or negation inside the matched phrase
                      (e.g. לא/לו), or other uncertain words in the line.
  ברור                None of the above.

Your own entries ("חומרה ידנית" and "הערות") are copied when the file is
written again - for example after "Export Word with Names", which rewrites it
with the real names - for every line whose text did not change. Every earlier
file is kept: "... - previous version.xlsx", and later ones with the date and
time added to the name. If a line changed (for example after a new run with
another number of speakers), your entry for it is not copied: the program says
so, and you can copy it from the earlier file.
Close the file in Excel before the program writes it.

The word list is  hostility_keywords.txt  in the program folder:
    %LOCALAPPDATA%\Programs\Hebrew Voice Transcriber
To open that folder: press the Windows key and E together, click in the address
bar at the top of the window, paste or type the line above, and press Enter.
Open the file in Notepad to add or remove words (save as UTF-8). Format:
    [threat | 3 | איום]        section header: name | level | label
    משטרה                     one word or phrase per line
Hebrew prefixes (ו ה ב כ ל מ ש) and word endings are matched automatically;
lines starting with  re:  are regular expressions; # starts a comment.
Level 0 (legal words such as הסכם, בית משפט) is shown in "what was found" but
never colours a row. The Hebrew terms come from the WhatsApp Chat Report list;
the spoken-Hebrew and Russian additions are marked "NEW - please check".


12. NAMES / TERMS LIST (GLOSSARY)
---------------------------------
Optional. It tells the program which names and special words matter to you.
A plain text file (UTF-8), one term per line. Different spellings of the same
term go on one line separated by  |  . Lines starting with # are comments.
Example (see glossary_example.txt in the program folder):

    ג'יין דו | Джейн Доу | Jane Doe
    ג'ון דו | Джон Доу | John Doe
    בית משפט לענייני משפחה

To use your list: save it with Notepad (encoding UTF-8), then click "Browse..."
next to "Names / terms list" and choose the file.

Names are marked only if they are in your list. Hebrew prefix letters (ו ה ב כ
ל מ ש) attached to the FIRST word of a term are recognised (לג'ון דו, שבית),
up to three of them, but only if at least three letters remain. So a name of two
letters with a prefix attached (such as ו or ל) is NOT found. For such a name,
also add the forms with the prefix to your list, one by one, for example:
    דן | ודן | לדן
Every match found is flagged. Hebrew has no capital letters, so the program
cannot recognise unknown names by itself.


13. PROCESSING TIME
-------------------
Everything runs on the processor. Measured on a Ryzen 7 5825U PC (times
relative to the length of the recording; they vary from call to call). The times
for 60-minute recordings were never measured: they are ESTIMATES.
  Voice message, one speaker:        about 3.5x  (1-minute message: ~4 min)
  Voice message type + speakers:     about 4.5x  (60-min call: estimate
                                                  ~4.5 hours)
  Phone call type + speakers:        about 8x    (5-min call: ~40 minutes;
                                                  60-min call: estimate
                                                  ~8 hours)
  Hebrew model only + speakers:      about 2x    (60-min call: estimate
                                                  ~2 hours)
"3.5x" means: a recording takes 3.5 times its own length.

MEMORY: a 60-minute recording needs several GB of free memory (about 5 GB just
to prepare it, plus the models). A PC with 8 GB may fail. Close other programs.

Start long recordings in the evening. After "Stop", pressing "Start
Transcription" later uses the finished steps again (same recording and output
folder). The step that was running is lost. It is also lost if the window is
closed or the PC restarts (also for a Windows update). A pause does not survive
closing the window. A saved pass or speaker separation is also used again after
you switched the recording type or the number of speakers and then back.


14. PRIVACY AND EVIDENCE INTEGRITY
----------------------------------
- Audio never leaves the computer. After setup the program works offline;
  models are loaded from the local cache only. The program itself downloads
  only model files, and only when you press "Download Models". (Running from
  the source files also downloads Python packages: section 20.)
- What is stored on this PC: the results in your output folder (including the
  full path of each recording in run_log.json and transcript.json), your last
  settings including the typed speaker names in
  %APPDATA%\HebrewVoiceTranscriber\settings.json, and in the same folder the
  saved Activity Log (activity.log, activity.old.log) and a technical log
  (console.log). The logs can contain file names. Uninstalling does not delete
  these or the downloaded models. If your output folder is synchronised to a
  cloud service, choose one that is not.
- Recordings are not sent to Hugging Face. The account and token of section 5
  are used for the speaker model only; the other models are downloaded without
  any token. The program does not save the token you type. When you accept the
  speaker model's terms on the website, your user name and e-mail address are
  shared with the model's authors.
- Usage statistics of the speaker-separation library are switched off.
- Original recordings are opened read-only. The Word header shows the SHA-256
  fingerprint taken BEFORE processing. The one taken after processing is in
  run_log.json. If the recording changed meanwhile, the Word file says so in
  red. You can compute the fingerprint again and compare: the same code means
  the same file. In PowerShell:
      Get-FileHash -Algorithm SHA256 "path\to\recording.m4a"
- The files in the result folder CAN be edited, and the program does not sign
  them. Keep the original recordings (and, if possible, the originals on the
  phone) unedited, and keep an unchanged copy of the result folder, in a safe
  place. Ask your lawyer about preservation, authentication and any
  certified-transcription requirements.
- Before sharing: the result folder holds the full text, the source file path,
  all typed names and the hostility counts. Share only the .docx (and the .xlsx
  only if you mean to).
- Transcripts contain sensitive personal information: store and share them
  with care.


15. IF SOMETHING GOES WRONG
---------------------------
Find the words you see. Then do what is written under them. If you are stuck,
ask a helper and show them the Activity Log and the technical log (see the end
of this section). Both can contain the names of your files.

INSTALLING
"Windows protected your PC"
    Section 3, step 2. If there is no "Run anyway" button, stop and ask a
    helper.
Windows asks to allow changes to your device
    Answer "No" and ask a helper. The Setup needs no administrator rights.
The antivirus blocks or deletes the Setup
    The files are not digitally signed. Check that you downloaded them from this
    project's Releases page before allowing them. Do not switch the antivirus
    off. If you are not sure, ask a helper.

STARTING THE PROGRAM
"The program is already open."
    Use the window that is on the taskbar.
Nothing happens after starting the installed program
    Read the technical log below. Run the Setup again to repair the files.

DOWNLOADING THE MODELS
"Download failed" / "Download failed for ..."
    Check the internet connection and the free disk space. Read the Activity
    Log. Then press "Download Models" again. If the token window opens, paste
    the token again. The same applies to "... is incomplete; please try again".
"Low disk space ... Download anyway?"
    Press "No", free some disk space, then press "Download Models" again.
"Paste the token first, or press 'Skip speaker model'."
    Paste the token and press "Download", or press "Skip speaker model".
"Download cancelled. Nothing was downloaded."
    You pressed "Cancel". Press "Download Models" again.
"Terms not accepted yet" / "Access to ... is not granted yet" / 403 /
"not in the authorized list"
    Accept the model's terms on Hugging Face (section 5, step b) with the same
    account that made the token. Wait until the running download has ended
    ("Download failed" at the top right; "Download Models" is grey until then),
    then press "Download Models" again and paste the token. If you had already
    accepted the terms, create a new token of the type "Read" (step c).
"Hugging Face did not accept the token"
    Wait until the download has ended. Copy the whole token again (it starts
    with hf_), or create a new one (section 5, step c). Then press "Download
    Models" and paste it.
"The speaker model was NOT downloaded."
    For one speaker: set "Speakers in recording" to 1. For more: press
    "Download Models" again and paste a token (section 5).
"All required models are already installed."
    Nothing is wrong. Press "OK".

THE HUGGING FACE WEBSITE (only for two or more speakers, section 5)
No e-mail arrives to confirm your address
    Wait a few minutes and look in the "Spam" (junk) folder.
"You need to agree to share your Hugging Face information to access this model"
with "Log in" and "Sign Up"
    You are not signed in. Click "Log in", sign in, and open the page again.
You lost the token, or you are not sure that you copied all of it
    Delete it on https://huggingface.co/settings/tokens and create a new one.

STARTING A TRANSCRIPTION
"Check before starting"
    A question about speakers and names (section 6, "Start Transcription").
    "Yes" starts. "No" starts nothing: correct the settings.
"The Word and Excel files are still being written."
    Wait until "Export Word with Names" is no longer grey, then press "Start
    Transcription" again.
"Choose an audio file, or a folder that contains audio files."
    Choose the recording again (section 4, step 3).
"Models missing" when pressing Start Transcription
    Press "Download Models" first (sections 3 and 5). This can also happen after
    you change the recording type or the number of speakers. If the list names
    pyannote/speaker-diarization-community-1, do section 5, steps 3 and 4.
"The output folder is inside the recordings folder."
    Press "No" and choose another output folder. (Pressing "Yes" continues.)
A message about the "Names / terms list" or the "Hostility word list"
    Correct the file the message names (save it as UTF-8), or leave the names
    list empty, or untick "Hostility analysis".

WHILE IT WORKS, AND AFTERWARDS
"Finished with errors"
    Read the Activity Log. The lines that start with "ERROR" say what happened.
    After two or more recordings, the "Summary" at the end says OK, CHECK or
    FAILED for each one.
A "WARNING:" line with "Compare with a media player", or a red Hebrew line near
the top of the Word file
    The recording may be damaged or incomplete, or only a part of the file was
    used. You see this when: the audio reader reports errors; much less sound is
    read than the file says; a voice message (.ogg) is cut or has missing parts;
    or the file has more than one sound track (only the FIRST is transcribed).
    The run ends as "Finished with errors". Compare the length (Word header, row
    משך) with a media player. If you can, copy the recording from the phone
    again. Not every damage can be found: ALWAYS compare the length.
"Could not read any sound from ..."
    The file cannot be opened: it is damaged, empty or not a recording. Play it
    in a media player; if it plays there, copy it from the phone again. The
    lines below the message are the audio reader's own words.
"Not enough memory (RAM)."
    Close other programs and try again. A long recording needs several GB of
    free memory (section 13).
"The program's audio reader (FFmpeg) is missing"
    Run the Setup again. An antivirus may have removed _internal\ffmpeg.
"... is a playlist (a list of other files), not a recording."
    Playlist and manifest files (lists of other files) are refused. Choose the
    sound file itself.
"WARNING: the source file changed while it was being processed!"
    Something else changed the recording during the job. Make sure no program
    is writing to it, and run it again.
"Windows did not let the program read or write a file."
    Close the file if it is open in another program, or choose another folder,
    then try again.
"Hostility analysis not written" / "Hostility file not written"
    Close the Excel file if it is open, then export or run again. The message in
    the Activity Log says why.
"Some notes were not copied"
    Your earlier Excel file is kept in the result folder. Copy your notes from
    it.
"Nothing was exported"
    Press "Export Word with Names" again.
"Cannot read the transcript"
    Choose the file transcript.json from the result folder of the recording.
"The job ended unexpectedly."
    Read the technical log below. Then press the same button again.
Very slow
    Close other heavy programs and leave the PC running (the program stops it
    from sleeping during a job). You can also use "Hebrew model only". WARNING:
    Russian and English then become meaningless Hebrew letters without any mark,
    and there is no second-model check.
Russian or English sentences appear in Hebrew letters
    Expected with the Hebrew model alone ("Hebrew model only" does not mark
    them). Use "Voice message (faster)" or "Phone call (two Hebrew models,
    slow)": such passages are then taken from the general model and marked
    "listen carefully".
All the text of a phone call has one speaker
    "Speakers in recording" was 1. See "FORGOT TO CHANGE THE NUMBER?" in
    section 5.

TECHNICAL FILES (for a helper)
BEFORE YOU SEND a log to anyone: activity.log and console.log can contain the
names of your files and folders. settings.json holds the speaker names you
typed.
Activity Log, saved
    %APPDATA%\HebrewVoiceTranscriber\activity.log
    (older text: activity.old.log in the same folder)
Technical log
    %APPDATA%\HebrewVoiceTranscriber\console.log
Settings (last used folders and options)
    %APPDATA%\HebrewVoiceTranscriber\settings.json  (delete it to reset;
    settings of versions before 0.3.0 in %APPDATA%\CallTranscriber are copied
    over once)
To open that folder: press the Windows key and E together, click in the address
bar at the top, type  %APPDATA%\HebrewVoiceTranscriber  and press Enter.

Problems with Start.bat are in section 20.


16. KNOWN LIMITATIONS
---------------------
- לא / לו, אם / עם and similar pairs cannot be told apart from sound alone;
  the program flags them, a person must decide from context and listening.
- Words without a mark can be wrong too.
- Unknown names are not detected automatically (use the names list). A name of
  two letters with a Hebrew prefix attached is not matched (section 12).
- Speaker separation on a single-channel (mono) phone recording makes mistakes,
  especially with short answers ("כן", "да") and overlapping speech.
- Speech-recognition models can omit repetitions and filler words or, rarely,
  write words nobody said. Flags reduce but do not remove this risk.
- This version is for Hebrew. No accuracy is promised for Russian and English
  passages. With "Voice message (faster)" and "Phone call (two Hebrew models,
  slow)" they come from the general model alone, there is no second model to
  cross-check them, and they are marked "listen carefully". "Hebrew model only"
  and "General model only" do not mark them. Hebrew words spoken inside a
  Russian or English sentence may appear in Latin or Cyrillic letters, and a
  single Russian word inside a Hebrew sentence may appear in Hebrew letters
  (flagged when the two models disagree). A single English word (e.g.
  "default", "PowerShell") inside Hebrew speech is not treated as a foreign
  passage; it is written as heard and may be flagged as uncertain.
- Support for Russian and English as full languages is planned for a later
  version.
- Very short utterances (one word) are sometimes split into their own line or
  left without a speaker ("דובר לא מזוהה").
- Timestamps are accurate to about a second.
- Not every damage of a recording can be found: compare the length with a media
  player. A file with more than one sound track: only the first is transcribed.
  In the installed program, gaps in a file's time stamps are filled with silence
  so that the times match a media player (not for .amr files). Playlist and
  manifest files are refused.
- A 60-minute recording needs several GB of free memory (section 13).
- The files in the result folder can be edited; the program does not sign them.
- Windows contrast themes are not applied, and the Windows "Text size" setting
  is not followed. At large scaling you may need to scroll.
- The recording time printed in the document comes from the file name and is not
  verified metadata.
- The files are not code-signed.

NOT TESTED:
- a freshly installed Windows PC;
- Windows 10;
- downloading the models with a real token on a new PC;
- the "Phone call" type run from the program window;
- accuracy on phone calls (it has not been measured);
- a 60-minute recording;
- how the Word and Excel files look in Microsoft Office;
- display scaling of 125-200 % on a real screen;
- a screen reader.


17. QUICK REFERENCE
-------------------
Install ........... download HebrewVoiceTranscriber-Setup.exe, double-click it,
                    "Next", "Install", "Finish" (section 3)
Start ............. desktop icon "Hebrew Voice Transcriber", or the Start menu
First time ........ "Download Models" (about 5 GB, internet needed)
One voice ......... "File..." -> Speakers 1 -> "Start Transcription"
Two or more ....... set "Speakers in recording" to the number of people ->
                    free Hugging Face account, terms, "Read" token (once) ->
                    "Download Models" -> "Start Transcription" (section 5)
Phone call type ... also select "Phone call (two Hebrew models, slow)" and
                    press "Download Models" again (about 3 GB more)
Names ............. "Export Word with Names", before typing corrections
Results ........... "Output Files" tab, or "Open Output Folder"
Pause, stop ....... "Pause / Resume", "Stop" (transcription only)
Check ............. listen at every mark; write corrections in section 4 of the
                    Word document
Help .............. the "Help" button opens this file
Remove ............ Windows Settings -> Apps -> Uninstall (section 3 says what
                    stays on the PC)


18. WORDS EXPLAINED
-------------------
Account ........... your own sign-in on a website: an e-mail address and a
                    password.
Activity Log ...... the list of messages at the bottom of the program window.
Address bar ....... the box at the top of the web browser for a web address.
Browser ........... the program for websites, for example Chrome or Edge.
Double-click ...... press the left mouse button twice, quickly.
Download .......... to copy a file from the internet to your computer.
Downloads folder .. the folder where your browser normally puts downloads.
Flag, mark ........ a coloured place with a number: "listen here".
Folder ............ a place on the computer that holds files.
Gated model ....... a model that you may download only after you accept its
                    authors' terms.
GitHub ............ the website where this program is published.
Helper ............ a person who helps you with the computer.
Hugging Face ...... the website (huggingface.co) the models come from. Your
                    recordings are not sent there.
Install ........... to put a program on your computer so that it can run.
Model ............. a large file that does the speech recognition or separates
                    the speakers.
Output folder ..... the folder where the results are saved.
Pass .............. one model going through the whole recording once.
Releases page ..... the page on GitHub with the files to download.
Right-click ....... press the right mouse button once.
Setup file ........ the one file you double-click to install the program.
SHA-256 ........... a "fingerprint" of a file: if the file changes, the
                    fingerprint changes.
Sign in, sign up .. "sign up" (join): create an account. "Sign in" (log in):
                    enter an account that you already have.
Speaker ........... one person who talks in the recording.
Speaker separation  working out which words belong to which speaker.
Token ............. a long secret code from Hugging Face, starting with hf_.
                    Treat it like a password.
Transcript ........ the written text of what is said in a recording.
Windows key ....... the key with the Windows logo, near the space bar.
דובר 1 ............ Hebrew for "Speaker 1".


19. FILES AND FOLDERS
---------------------
The program folder
(%LOCALAPPDATA%\Programs\Hebrew Voice Transcriber):
  HebrewVoiceTranscriber.exe   The program.
  README.txt                   This file.
  glossary_example.txt         Example names / terms list.
  hostility_keywords.txt       Word list for the hostility analysis (editable).
  LICENSE.txt                  The licence of the program's own code (MIT).
  THIRD-PARTY-NOTICES.txt      The components inside and their licences.
  licenses\                    The licence texts.
  _internal\                   Python and the libraries. Do not edit.
    _internal\ffmpeg\          FFmpeg, a separate program that reads the sound
                               of your recordings (GNU LGPL, no GPL parts; see
                               THIRD-PARTY-NOTICES.txt).

Kept outside the program folder (uninstalling does not delete them):
  Models:    %USERPROFILE%\.cache\huggingface (about 5 GB or more). Other
             programs may use this folder too, and it may hold a saved Hugging
             Face login: do not delete it blindly.
  Settings   %APPDATA%\HebrewVoiceTranscriber  (settings.json, activity.log,
  and logs:  activity.old.log, console.log)
             %APPDATA%\CallTranscriber  (only if an older version was used)
  Results:   the output folder you chose. The default is
             <your user folder>\Documents\Voice Transcripts, also when Windows
             shows Documents as moved to OneDrive (then it is the Documents
             folder on this PC, not the OneDrive one).


20. APPENDIX: RUNNING FROM THE SOURCE FILES (DEVELOPERS ONLY)
-------------------------------------------------------------
If you installed the program with the Setup file, you do not need this section.

This way runs the program from its source files. It is for developers only. The
Releases page has no program zip. It needs the internet on the first start,
because it installs Python packages. It needs about 1.5 GB of disk space for the
program, plus the models.

1. Get the source files from the project's repository
       https://github.com/t605/hebrew-voice-transcriber
   (for example with "git clone", or with the file "Source code (zip)" on the
   Releases page). Put them into a folder of your choice, e.g.
       D:\Tools\HebrewVoiceTranscriber
   If you took a zip file, unzip it first: do not run it from inside the zip.
2. Double-click  Start.bat
3. If Python 3.10-3.14 is not found, you are asked:
       Install Python 3.12.10 for this user now? (y/n)
   Type  y  and press Enter. It installs for your user only (no admin rights),
   via winget, or via the official python.org installer (its digital
   signature is checked before it runs).
4. The launcher creates a private environment in the ".venv" folder and
   installs the required packages. The first time this takes several minutes
   and downloads about 1-2 GB. Later starts take a few seconds.
5. The program window opens. Continue with section 3, step 3b.

To see technical messages while it runs, start it from a command prompt with:
       Start.bat -Console
To only check what the launcher would do, without changing anything:
       Start.bat -CheckOnly

Differences from the installed program:
- The word list hostility_keywords.txt and glossary_example.txt are next to
  Start.bat.
- There is no desktop icon: start it with Start.bat each time.
- The sound of a recording is read by the PyAV package, which the launcher
  installs from the Python package index. The source files contain no FFmpeg
  files.
- Of the warnings about damaged recordings (section 15), only the check of
  .ogg and .opus files is made.

Troubleshooting:
Nothing happens after double-clicking Start.bat
    Run  Start.bat -Console  from a command prompt to see the error.
"Package installation failed."
    Check the internet connection and run Start.bat again. To reinstall from
    scratch, delete the ".venv" folder next to Start.bat.
"Python was installed but cannot be found."
    Restart Windows and run Start.bat again.

Main files used when running from source:
  Start.bat              Double-click to start (installs what is needed).
  README.txt             This file.
  LICENSE                The licence of the program's own code (MIT).
  glossary_example.txt   Example names / terms list.
  hostility_keywords.txt Word list for the hostility analysis (editable).
  requirements.txt       Python packages the launcher installs.
  app.py                 Program entry point.
  transcriber\           Program code (transcriber\ui\ is the window).
  setup\bootstrap.ps1    Launcher logic (Python check / install, environment).
  assets\                Logo and icon.
Created on first run:
  .venv\                 Private Python environment (can be deleted to reset).
Models, settings and results are kept in the same places as listed in
section 19.
