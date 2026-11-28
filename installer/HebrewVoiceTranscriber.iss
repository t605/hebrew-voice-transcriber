; Inno Setup script for the Hebrew Voice Transcriber Setup program. ASCII only.
; Do not compile this by hand: build_installer.ps1 builds the PyInstaller folder first and passes:
;   /DAppVer=<version>        version (transcriber\__init__.py)
;   /DSourceDir=<folder>      the PyInstaller one-folder output (contains HebrewVoiceTranscriber.exe)
;   /DProjectDir=<folder>     the project folder (assets\logo.ico)
;
; What the Setup does:
;   - installs for the CURRENT USER only (no administrator rights, no UAC window) into
;     %LOCALAPPDATA%\Programs\Hebrew Voice Transcriber, with a Start menu entry and a desktop icon;
;   - nothing else has to be installed or asked: Python, the libraries and the Microsoft C++
;     runtime files are inside;  HebrewVoiceTranscriber-Setup.exe /VERYSILENT  installs without any window;
;   - the speech models are NOT inside: the program downloads them with "Download Models";
;   - an update keeps the user's edited hostility_keywords.txt, settings and results.
#ifndef AppVer
  #error AppVer is not defined. Build with build_installer.ps1.
#endif
#ifndef SourceDir
  #error SourceDir is not defined. Build with build_installer.ps1.
#endif
#ifndef ProjectDir
  #error ProjectDir is not defined. Build with build_installer.ps1.
#endif

#define AppName "Hebrew Voice Transcriber"
#define ExeName "HebrewVoiceTranscriber.exe"

[Setup]
AppId={{6E1B0A52-9C74-4F0D-B7A3-2D8E5C41F9A6}
AppName={#AppName}
AppVersion={#AppVer}
AppVerName={#AppName} {#AppVer}
AppPublisher=Michael Yeruhimovich
DefaultDirName={localappdata}\Programs\{#AppName}
DisableDirPage=yes
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
MinVersion=10.0
SetupLogging=yes
VersionInfoVersion={#AppVer}.0
VersionInfoCompany=Michael Yeruhimovich
VersionInfoDescription={#AppName} Setup
VersionInfoProductName={#AppName}
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputBaseFilename=HebrewVoiceTranscriber-Setup
SetupIconFile={#ProjectDir}\assets\logo.ico
UninstallDisplayIcon={app}\{#ExeName}
Compression=lzma2
SolidCompression=yes
LZMAUseSeparateProcess=yes
WizardStyle=modern
CloseApplications=yes
AppMutex=HebrewVoiceTranscriber.Running

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Excludes: "\hostility_keywords.txt"; Flags: recursesubdirs createallsubdirs ignoreversion
; the word list is meant to be edited by the user: never overwrite or remove an existing one
Source: "{#SourceDir}\hostility_keywords.txt"; DestDir: "{app}"; Flags: onlyifdoesntexist uninsneveruninstall

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#ExeName}"; AppUserModelID: "MY.HebrewVoiceTranscriber"
Name: "{autoprograms}\{#AppName} - Read me"; Filename: "{app}\README.txt"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#ExeName}"; AppUserModelID: "MY.HebrewVoiceTranscriber"; Tasks: desktopicon

[Run]
Filename: "{app}\{#ExeName}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"
