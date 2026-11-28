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

The tool never changes, "improves" or summarises what was said. Where it is
unsure, it says so (highlighting + numbered review flags) instead of guessing.


CONTENTS
--------
  1. What the tool does
  2. System requirements
  3. Installation (first run)
  4. Downloading the models (once)
  5. Transcribing recordings
  6. Assigning speaker names
  7. What you get (output folder)
  8. Reading the Word document
  9. The review flags
 10. Hostility analysis (separate Excel file)
 11. Names / terms list (glossary)
 12. Processing time
 13. Privacy and evidence integrity
 14. Troubleshooting
 15. Known limitations
 16. Files in this package


1. WHAT THE TOOL DOES
---------------------
- Transcribes Hebrew voice recordings: phone calls (Samsung call recorder
  .m4a), WhatsApp voice messages (.ogg / .opus), and mp3, wav, aac, flac, amr,
  3gp. This version is for HEBREW. Russian and English passages are shown but
  marked "listen carefully" (a red tag in Hebrew at the start of the line) and
  must not be relied on without listening. English words inside Hebrew speech
  are written as heard, often in Hebrew letters (e.g. "לפאוור של" for
  PowerShell).
- Two speech models are compared: in the "Voice message" type a Hebrew-trained
  model and a general multilingual model, in the "Phone call" type the large and
  the fast Hebrew model. Places where they disagree are flagged for review.
  Hebrew text comes from the Hebrew model; sentences the
  general model heard as Russian or English are taken from the general model
  (the Hebrew model writes such speech as meaningless Hebrew letters) and are
  marked "listen carefully", because no second model checks them. The document
  states which model supplied which part.
- One speaker (e.g. a voice message): no speaker separation; the name you type
  labels the text. Two or more (e.g. a call): separates the speakers
  (Speaker 1 / Speaker 2); you assign real names after listening.
- Marks words where a mistake would change the meaning: לא/לו, negations,
  numbers, amounts, dates, names, money/legal terms, unclear and inaudible
  passages, possibly invented text, uncertain speaker attribution.
- Writes a Word document in Hebrew with timestamps, highlighted flags and a
  verification table with an empty "checked / correction" column.
- Optionally writes a SEPARATE Excel file with a hostility analysis (threats,
  insults, pressure) based on an editable word list, coloured like the
  WhatsApp Chat Report. It is interpretation and never changes the transcript.
- Works completely offline after the one-time setup.


2. SYSTEM REQUIREMENTS
----------------------
- Windows 10 or 11, 64-bit.
- 16 GB of RAM recommended; less has not been tested.
- Free disk space: about 0.9 GB for the program (zip version: about 1.5 GB),
  plus about 5 GB for the
  models (more with the Phone call model).
- Internet connection only for the model download (and, with the zip version,
  for the first start).
- Microsoft Word (or another program that opens .docx) to read the results.
- Nothing has to be installed in advance. The Setup program contains Python and
  everything else; the zip version installs what is missing.
- A graphics card is not used; everything runs on the processor.


3. INSTALLATION (FIRST RUN)
---------------------------
There are two packages. Use ONE of them.

A. SETUP PROGRAM (recommended): HebrewVoiceTranscriber-Setup.exe, about
   240 MB.
1. Double-click it. The program is not digitally signed, so Windows may show
   "Windows protected your PC": click "More info", check the file name, then
   "Run anyway". Do this only for a file you got from the author's own page.
2. Click through the few pages (Next / Install). No administrator rights are
   needed and no other software is asked for: Python, the libraries and the
   Microsoft C++ runtime files are inside.
3. Start "Hebrew Voice Transcriber" from the desktop icon or the Start menu.
The program is installed for your Windows user in
    %LOCALAPPDATA%\Programs\Hebrew Voice Transcriber
Installing without any window (for an administrator or a script):
    HebrewVoiceTranscriber-Setup.exe /VERYSILENT
Update: run the newer Setup over the old one. Your settings, your results and
your edited hostility_keywords.txt are kept.
Remove: Windows Settings -> Apps -> Hebrew Voice Transcriber -> Uninstall. The
downloaded models, your results, your settings and the word list
hostility_keywords.txt stay on the disk (see section 16).

B. ZIP VERSION: HebrewVoiceTranscriber.zip
1. Unzip it to a folder of your choice, e.g.
       D:\Tools\HebrewVoiceTranscriber
   Do not run it from inside the zip file.
2. Double-click  Start.bat
3. If Python 3.10-3.14 is not found, you are asked:
       Install Python 3.12.10 for this user now? (y/n)
   Type  y  and press Enter. It installs for your user only (no admin rights),
   via winget, or via the official python.org installer (its digital
   signature is checked before it runs).
4. The launcher creates a private environment in the ".venv" folder and
   installs the required packages. The first time this takes several minutes
   and downloads about 1-2 GB. Later starts take a few seconds.
5. The program window opens.
To see technical messages while it runs, start it from a command prompt with:
       Start.bat -Console
To only check what the launcher would do, without changing anything:
       Start.bat -CheckOnly


4. DOWNLOADING THE MODELS (ONCE)
--------------------------------
Press "Download Models". The speech models download without any account.
The "Phone call" recording type also needs the large Hebrew model (about 3 GB);
press "Download Models" again with that type selected.

The SPEAKER-SEPARATION model (pyannote/speaker-diarization-community-1) is
"gated": its authors require each user to accept their terms once.
  a. Create a free account at https://huggingface.co
     (do steps a-c BEFORE you press "Download Models")
  b. Open https://huggingface.co/pyannote/speaker-diarization-community-1
     Fill in the short form (Company: "Private", Use case: "Other") and
     click  "Agree and access repository".
  c. Create a token: huggingface.co -> Settings -> Access Tokens ->
     "Create new token", type  "Read".
  d. Press "Download Models" and paste the token when asked. It is used for
     that download only and is NOT saved. If this PC already has a saved
     Hugging Face login, you may leave the box empty to use it. You may delete
     the token on the
     website afterwards. "Cancel" in that window downloads the other models
     and skips the speaker model.
If the Activity Log says "Access to ... is not granted yet", step b is missing;
the program offers to open the page for you.

Without the speaker model you can still transcribe recordings with one
speaker: set "Speakers in recording" to 1 (it is only needed for 2 or more).


5. TRANSCRIBING RECORDINGS
--------------------------
The window has four blocks: 1. Recording Sources, 2. Transcription Settings,
3. Processing Control and the results area. The status word at the top right
(Ready, Transcribing, Paused, Stopping, Stopped, Finished, Finished with
errors, Downloading models, Download finished, Download failed) tells you what
the program is doing. "Help" opens this file. A greyed button with a dashed
edge cannot be used at the moment. Everything can be reached with the Tab key;
Space or Enter presses a button.

Recording(s)       "File..." for one recording, or "Folder..." for all
                   recordings in a folder (sub-folders are not included).
Output folder      Where the results go. Keep it SEPARATE from the folder with
                   the original recordings (the program warns you otherwise).
Names / terms list Optional text file, see section 11.
Recording type     Voice message (fast) - a WhatsApp message or dictation:
                       the Hebrew "turbo" model writes, the general model
                       checks it.
                   Phone call (accurate, slow) - the large Hebrew model writes
                       the main text; where it wrote nothing but the turbo
                       model heard speech, the turbo text is inserted and
                       marked "listen carefully"; the two Hebrew models are
                       compared, and the general model finds Russian/English.
                       Three models: the slowest option.
                   Hebrew model only - one model, fast; Russian or English
                       sentences become meaningless Hebrew letters and are
                       NOT marked: only for purely Hebrew recordings.
                   General model only - one pass, weaker on Hebrew.
Speakers in        1 = one person speaks (a voice message, a dictation): no
recording              speaker separation, and if you type exactly one name
                       under "Speaker names", that name labels the whole text.
                   2, 3, 4 = that many people (a phone call): the speakers are
                       separated; you choose who is who after listening
                       (section 6).
                   Auto = the program estimates the number of speakers.
Speaker names      Comma-separated names. With 1 speaker and one name, the
                   name is used directly; otherwise the names are offered in
                   the naming dialog (default: Jane Doe, John Doe).
Highlighting       Legal review (default) - every word whose error could
                       change the meaning is coloured: לא/לו, negations,
                       numbers, dates, names, money/legal terms, plus all
                       uncertain places.
                   Clean reading - only uncertain places are coloured (the
                       two models disagree, low engine confidence, inaudible,
                       possibly invented text, uncertain speaker). All flags
                       are still listed in the report at the end.
Hostility analysis Tick to also write the separate hostility Excel file
                   (section 10).

Start Transcription
                   Begins. While a job runs the settings are locked.
Pause / Resume     Pauses after the current sentence; press again to continue.
Stop               Stops after the current sentence. Finished passes are
                   saved: pressing Start Transcription again on the same file
                   continues from the next unfinished step.
Download Models    See section 4. A download cannot be paused or stopped.

Results area:
Activity Log       Every message of the program; you can select and copy it.
Output Files       The files of the newest result folder. Double-click a file
                   (or select it and press Enter) to open it.
Progress line      "File 2 of 3 - step - 14%": which recording, which step, and
                   how far through THIS recording's steps. The percentage is
                   not a measure of time: some steps are much slower.
Export Word with Names
                   See section 6.
Open Output Folder Opens the newest result folder, or the output folder.

"Finished with errors" means at least one recording failed: read the Activity
Log. The other recordings were still processed.

The computer is kept awake while a job runs. Do not close the window during a
job (you are asked to confirm if you try).


6. ASSIGNING SPEAKER NAMES
--------------------------
One speaker: set "Speakers in recording" to 1 and type the name under
"Speaker names" BEFORE you click Start. The Word file then shows that name, and
its header says the name was set in the settings. Nothing else is needed.

Two or more speakers: the first Word file uses neutral labels ("דובר 1",
"דובר 2"). To put real names in:
1. Press "Export Word with Names" (if you just processed a file it is used;
   otherwise choose its transcript.json).
2. For each speaker the dialog shows three sample sentences with timestamps.
   LISTEN to the recording at those times, then choose the right name.
3. Before exporting, check the recording name and result folder at the top of
   that window. "Choose another transcript..." opens a different one. A typed
   name is used exactly as you typed it.
4. Click "Export" (or Tab to it and press Space or Enter; Enter pressed
   anywhere else in that window does nothing). A second Word file
   <name>_names.docx  is created and opened. The document states that names
   were assigned manually by the user.
NAME THE SPEAKERS FIRST, CORRECT AFTERWARDS. The _names file is a new file
made from the transcript: corrections you typed into an earlier Word file are
not in it.
If the folder already holds a hostility Excel file, it is written again with
the new names, even when its box is not ticked. Writing the files of a long
recording can take a minute or more; the Export button is greyed out meanwhile. If a new run changed the
transcript while the naming window was open, nothing is exported: press
"Export Word with Names" again.
Names are never guessed from the voice by the program.


7. WHAT YOU GET (OUTPUT FOLDER)
-------------------------------
For every recording a folder  <recording name>_<first 8 characters of SHA-256>
is created in the output folder, containing:

  <recording name>.docx        The transcript (neutral speaker labels).
  <recording name>_names.docx  After "Export Word with Names".
  <recording name>_hostility.xlsx  Hostility analysis (section 10), if ticked.
  transcript.json              Transcript + flags (used for re-export).
  run_log.json                 Evidence log: SHA-256 before and after
                               processing, file size and date, call time from
                               the file name, models, versions, settings,
                               timings.
  pass_hebrew.json             Raw output of each pass (also used to resume).
  pass_general.json
  pass_backup.json             ("Phone call" type: the fast Hebrew model.)
  diarization.json             Raw speaker-separation output.

An existing Word file is NEVER replaced, because you may have typed
corrections into it. When a recording is processed again, or names are exported
again, the new Word file gets the date and time added to its name, for example
<recording name>_20261128_213000.docx. The newest file is the one with the
latest date in its name. If a transcript with speaker names is about to be
replaced by a new run, a copy is kept as transcript_with_names.json. You can
choose that copy with "Choose another transcript..." to export from it; the
copy itself is only read.


8. READING THE WORD DOCUMENT
----------------------------
Header       Source file, SHA-256 fingerprint, size/date, recording time taken
             from the file name (Samsung call recorder and WhatsApp names;
             marked "not verified"), duration, models used, which model
             supplied the text, how speakers and names were set, which
             highlighting was used, number of flags.
Section 1    Faithful transcript: one paragraph per speaker turn,
             [HH:MM:SS] Speaker: text. Hebrew paragraphs run right-to-left,
             Russian paragraphs left-to-right. Flagged words are highlighted
             and followed by their flag number(s) in small red [n]. A grey
             status at the end of a paragraph: דורש בדיקה (requires review),
             תמלול משוער (possible transcription), לא נשמע (inaudible).
             Inaudible speech appears as [לא נשמע 00:04:12–00:04:15].
Section 2    Unclear or ambiguous portions: low confidence, disagreement
             between passes (with the other pass's version), possibly
             invented text, inaudible, uncertain speaker.
Section 3    Language summary: words per language and per speaker, and the
             places where the language switches.
Section 4    Verification report: every flag, most important first, with an
             empty column "נבדק ✓ / תיקון" for the person checking.
             CORRECTIONS ARE WRITTEN HERE, NEVER INTO SECTION 1, so it always
             stays visible what the machine wrote and what a person changed.
Section 5    Translation: not produced.

Colours:  red = high priority, orange = medium, yellow = low.
With "Clean reading" only uncertain places are coloured in section 1;
sections 2-4 always list every flag.


9. THE REVIEW FLAGS
-------------------
A flag means "listen here": a transcription error at this spot could change
the meaning. It is never a statement about what the speaker meant.

HIGH (red)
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
                     by the general model alone, no second opinion. The whole
                     line gets a red tag instead of coloured words.
MEDIUM (orange)
  אם/עם, אל/על, не/ни   Sound-alikes that are very frequent.
  Low confidence     The engine itself was unsure (grouped per phrase).
  Passes disagree    The two models heard different words.
  Names / terms      Every match from your names list.
  Money / legal      מזונות, העברה, הסכם, עורך דין, алименты, суд ...
  Speaker            Overlapping speech, very short turns, unknown speaker.
  Inaudible          Speech detected but nothing could be transcribed.
LOW (yellow)
  Language switch    A Russian word inside a Hebrew sentence, or vice versa.

Expect many flags: לא/לו alone occurs roughly 400-500 times per hour of
conversation. Suggested order of review: all red flags first, then orange.
The full transcript should still be checked against the audio.


10. HOSTILITY ANALYSIS (SEPARATE EXCEL FILE)
--------------------------------------------
When "Hostility analysis (separate Excel file)" is ticked, every recording also
gets  <recording name>_hostility.xlsx  in its output folder. It uses the same
logic and colours as the WhatsApp Chat Report tool.

This is INTERPRETATION, kept apart from the transcript on purpose: the Word
transcript stays a neutral record of what was said, and can be shared without
this analysis. A coloured row means that a word or phrase from the list was
found - not a finding about what the speaker meant. The same list is applied
to BOTH speakers.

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
                      passage ("listen carefully"): no second model checked it.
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

The word list is  hostility_keywords.txt  in the program folder (zip version:
next to Start.bat; Setup version: %LOCALAPPDATA%\Programs\Hebrew Voice
Transcriber). Open it in
Notepad to add or remove words (save as UTF-8). Format:
    [threat | 3 | איום]        section header: name | level | label
    משטרה                     one word or phrase per line
Hebrew prefixes (ו ה ב כ ל מ ש) and word endings are matched automatically;
lines starting with  re:  are regular expressions; # starts a comment.
Level 0 (legal words such as הסכם, בית משפט) is shown in "what was found" but
never colours a row. The Hebrew terms come from the WhatsApp Chat Report list;
the spoken-Hebrew and Russian additions are marked "NEW - please check".


11. NAMES / TERMS LIST (GLOSSARY)
---------------------------------
A plain text file (UTF-8), one term per line. Different spellings of the same
term go on one line separated by  |  . Lines starting with # are comments.
Example (see glossary_example.txt):

    ג'יין דו | Джейн Доу | Jane Doe
    ג'ון דו | Джон Доу | John Doe
    בית משפט לענייני משפחה

Hebrew prefixes are recognised (לג'ון דו, שבית ...). Every match is flagged, which
is the only reliable way to flag names: Hebrew has no capital letters, so the
program cannot recognise unknown names by itself.


12. PROCESSING TIME
-------------------
Everything runs on the processor. Measured on a Ryzen 7 5825U PC (times
relative to the length of the recording; they vary from call to call):
  Voice message, one speaker:        about 3.5x  (1-minute message: ~4 min)
  Voice message type + speakers:     about 4.5x  (60-min call: ~4.5 hours)
  Phone call type + speakers:        about 8x    (5-min call: ~40 minutes,
                                                  60-min call: ~8 hours)
  Hebrew model only + speakers:      about 2x    (60-min call: ~2 hours)
Start long recordings in the evening. Stop now and Start later continues from the
next unfinished step (a finished pass or speaker separation is never redone).


13. PRIVACY AND EVIDENCE INTEGRITY
----------------------------------
- Audio never leaves the computer. After setup the program works offline;
  models are loaded from the local cache only. The program itself downloads
  only model files, and only when you press "Download Models". (The zip
  version also downloads Python and its packages on the first start.)
- What is stored on this PC: the results in your output folder (including the
  full path of each recording in run_log.json and transcript.json), your last
  settings including the typed speaker names in
  %APPDATA%\HebrewVoiceTranscriber\settings.json, and a technical log
  (console.log) in the same folder. Uninstalling does not delete these or the
  downloaded models. If your Documents folder is synchronised to a cloud
  service, choose an output folder that is not.
- Usage statistics of the speaker-separation library are switched off.
- Original recordings are opened read-only. Their SHA-256 fingerprint is
  recorded before and after processing (run_log.json and the Word header);
  anyone can recompute it to show the file is unchanged, e.g. in PowerShell:
      Get-FileHash -Algorithm SHA256 "path\to\recording.m4a"
- Keep the original recordings (and, if possible, the originals on the phone)
  unedited. Ask your lawyer about preservation, authentication and any
  certified-transcription requirements.
- Transcripts contain sensitive personal information: store and share them
  with care.


14. TROUBLESHOOTING
-------------------
"Models missing" when pressing Start Transcription
    Press "Download Models" first (section 4).
"Access to ... is not granted yet" / 403 / "not in the authorized list"
    Accept the model's terms on Hugging Face (section 4, step b) with the same
    account that made the token, then press "Download Models" again.
"Hugging Face did not accept the token"
    Copy the whole token again (it starts with hf_), or create a new one, then
    press "Download Models".
Nothing happens after double-clicking Start.bat (zip version)
    Run  Start.bat -Console  from a command prompt to see the error.
Nothing happens after starting the installed program
    Read the technical log below. Run the Setup again to repair the files.
The antivirus blocks or deletes the Setup
    The files are not digitally signed. Check that you downloaded them from the
    author's own page before allowing them.
Technical log
    %APPDATA%\HebrewVoiceTranscriber\console.log
Settings (last used folders and options)
    %APPDATA%\HebrewVoiceTranscriber\settings.json  (delete it to reset; settings
    of versions before 0.3.0 in %APPDATA%\CallTranscriber are copied over once)
Package installation failed (zip version)
    Check the internet connection and run Start.bat again. To reinstall from
    scratch, delete the ".venv" folder next to Start.bat.
Very slow
    Use "Hebrew model only", close other heavy programs and leave the
    PC running (the program stops it from sleeping during a job).
Russian or English sentences appear in Hebrew letters
    Expected with the Hebrew model alone ("Hebrew model only" mode does not
    mark them). Use "Voice message" or "Phone call": such passages are then
    taken from the general model and marked "listen carefully".


15. KNOWN LIMITATIONS
---------------------
- לא / לו, אם / עם and similar pairs cannot be told apart from sound alone;
  the program flags them, a person must decide from context and listening.
- Unknown names are not detected automatically (use the names list).
- Speaker separation on a single-channel (mono) phone recording makes mistakes,
  especially with short answers ("כן", "да") and overlapping speech.
- Speech-recognition models can omit repetitions and filler words or, rarely,
  write words nobody said. Flags reduce but do not remove this risk.
- This version is for Hebrew. Russian and English passages come from the
  general model alone: there is no second model to cross-check them, they are
  marked "listen carefully", and no accuracy is promised for them. Hebrew words
  spoken inside a Russian or English sentence may appear in Latin or Cyrillic
  letters, and a single Russian word inside a Hebrew sentence may appear in
  Hebrew letters (flagged when the two models disagree). A single English
  word (e.g. "default", "PowerShell") inside Hebrew speech is not treated as a
  foreign passage; it is written as heard and may be flagged as uncertain.
- Support for Russian and English as full languages is planned for a later
  version.
- Very short utterances (one word) are sometimes split into their own line or
  left without a speaker ("דובר לא מזוהה").
- Timestamps are accurate to about a second.
- Accuracy on phone calls has not been measured.
- Not tested on a freshly installed Windows PC, with a screen reader, or on a
  60-minute recording. The files are not code-signed.
- The recording time printed in the document comes from the file name and is not
  verified metadata.


16. FILES IN THIS PACKAGE
-------------------------
Zip version:
  Start.bat              Double-click to start (installs what is needed).
    README.txt             This file.
  LICENSE.txt            The licence of the program's own code (MIT).
  glossary_example.txt   Example names / terms list.
  hostility_keywords.txt Word list for the hostility analysis (editable).
  requirements.txt       Python packages the launcher installs.
  app.py                 Program entry point.
  transcriber\           Program code (transcriber\ui\ is the window).
  setup\bootstrap.ps1    Launcher logic (Python check / install, environment).
  assets\                Logo and icon.
Created on first run (not in the zip):
  .venv\                 Private Python environment (can be deleted to reset).
Setup version (the program folder):
  HebrewVoiceTranscriber.exe   The program.
  README.txt, glossary_example.txt, hostility_keywords.txt   As above.
    LICENSE.txt                  The licence of the program's own code (MIT).
  THIRD-PARTY-NOTICES.txt      The components inside and their licences.
  licenses\                    The licence texts.
  _internal\                   Python and the libraries. Do not edit.
Both versions keep these outside the program folder:
  Models:    %USERPROFILE%\.cache\huggingface (about 5 GB or more)
  Settings:  %APPDATA%\HebrewVoiceTranscriber
  Results:   the output folder you chose (default Documents\Voice Transcripts)
