; LumenMesh – Windows installer (Inno Setup 6 or newer)
; Build:  iscc /DAppVersion=1.2.0 packaging\LumenMesh.iss
; Input:  dist\LumenMesh\  (pyinstaller with LUMEN_ONEDIR=1)
; Output: dist\LumenMesh-Setup-windows-x64.exe
;
; Installs per user (no administrator rights needed), so the app can update
; itself. Running a newer installer over an existing installation replaces the
; program files and keeps the user's settings (stored in %APPDATA%\LumenMesh).

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#define AppName "LumenMesh"
#define AppExe "LumenMesh.exe"

[Setup]
AppId={{FC920925-DD22-5E04-962C-60CAF230171D}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=CrossRoad LAB
AppCopyright=© 2026 CrossRoad LAB · MIT License
VersionInfoVersion={#AppVersion}
VersionInfoCompany=CrossRoad LAB
VersionInfoDescription={#AppName} Setup
DefaultDirName={localappdata}\Programs\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
LicenseFile=..\LICENSE
SetupIconFile=..\lumenmesh\assets\icon.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
OutputDir=..\dist
OutputBaseFilename=LumenMesh-Setup-windows-x64
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=force
RestartApplications=no
ShowLanguageDialog=auto

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "italian"; MessagesFile: "compiler:Languages\Italian.isl"
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "french"; MessagesFile: "compiler:Languages\French.isl"
Name: "german"; MessagesFile: "compiler:Languages\German.isl"
Name: "portuguese"; MessagesFile: "compiler:Languages\Portuguese.isl"
Name: "japanese"; MessagesFile: "compiler:Languages\Japanese.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; the previous engine is removed first, so no stale files stay behind
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\LumenMesh\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
; also runs after a silent update started from inside the app
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall

[UninstallDelete]
Type: filesandordirs; Name: "{app}\_internal"
