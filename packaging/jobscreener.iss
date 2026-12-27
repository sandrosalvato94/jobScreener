; Installer of the desktop app, for a single user and without administrator rights.
; Built with Inno Setup from the folder made by scripts/build_app.py:
;   iscc /DVersion=<version> packaging\jobscreener.iss

#ifndef Version
  #error The version must be given with /DVersion
#endif

[Setup]
; The identifier must never change: it tells Windows that a new version replaces the old one.
AppId={{6C0B5F0E-2A6B-4C56-9B5B-0E5A5C1D7A31}
AppName=jobScreener
AppVersion={#Version}
AppPublisherURL=https://github.com/sandrosalvato94/jobScreener
; With these privileges {autopf} is the folder of the programs of the user.
PrivilegesRequired=lowest
DefaultDirName={autopf}\jobScreener
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
LicenseFile=..\LICENSE
OutputDir=..\dist
OutputBaseFilename=jobScreener-{#Version}-setup
UninstallDisplayName=jobScreener

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "italian"; MessagesFile: "compiler:Languages\Italian.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked

[Files]
Source: "..\dist\jobScreener\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\jobScreener"; Filename: "{app}\jobScreener.exe"
Name: "{autodesktop}\jobScreener"; Filename: "{app}\jobScreener.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\jobScreener.exe"; Description: "{cm:LaunchProgram,jobScreener}"; Flags: nowait postinstall skipifsilent

; The data and the settings of the user are in other folders, and are never removed.
