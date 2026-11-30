; NOVX2 Windows installer (Inno Setup 6).
; Build:  set NOVX2_VERSION=0.2.0  then  iscc packaging\novx2.iss
; Needs dist\NOVX2\ (from build_windows.ps1) and build\NOVX2.ico.
; Clicks for the user: Setup.exe -> Install -> Finish. No admin password needed.

#define AppVersion GetEnv("NOVX2_VERSION")
#if AppVersion == ""
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{8C3B6A2E-5F0E-4E5B-9B7A-2F6D1C0A9E42}
AppName=NOVX2
AppVersion={#AppVersion}
AppVerName=NOVX2 {#AppVersion}
AppPublisher=NOVX2 contributors
AppPublisherURL=https://github.com/saarukesh2005/novx2
AppSupportURL=https://github.com/saarukesh2005/novx2/issues
DefaultDirName={autopf}\NOVX2
DefaultGroupName=NOVX2
DisableProgramGroupPage=yes
DisableDirPage=yes
DisableReadyPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=NOVX2-{#AppVersion}-windows-setup
SetupIconFile=..\build\NOVX2.ico
UninstallDisplayIcon={app}\NOVX2.exe
UninstallDisplayName=NOVX2
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes

[Tasks]
Name: "desktopicon"; Description: "Put a NOVX2 shortcut on the desktop"; GroupDescription: "Shortcuts:"

[Files]
Source: "..\dist\NOVX2\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\NOVX2"; Filename: "{app}\NOVX2.exe"
Name: "{autodesktop}\NOVX2"; Filename: "{app}\NOVX2.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\NOVX2.exe"; Description: "Start NOVX2 now"; Flags: nowait postinstall skipifsilent
