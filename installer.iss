; Inno Setup script for J.A.R.V.I.S V2.0  (needs Inno Setup 6.3 or newer: https://jrsoftware.org/isdl.php)
; Build with build_exe.bat, or open this file in the Inno Setup Compiler and press Ctrl+F9.

#define AppName      "J.A.R.V.I.S"
#define AppVersion   "2.0.0"
#define AppPublisher "Cosmic Author"
#define AppExe       "JARVIS.exe"

[Setup]
AppId={{A4372873-1C2F-40A2-AC86-4E2A1507E47B}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
; Installs for the current user only: no administrator password needed on your friend's PC.
PrivilegesRequired=lowest
DefaultDirName={localappdata}\Programs\JARVIS
DefaultGroupName=JARVIS
DisableProgramGroupPage=yes
UninstallDisplayIcon={app}\{#AppExe}
OutputDir=installer_output
OutputBaseFilename=JARVIS_Setup_{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
#ifexist "assets\logo\jarvis_icon.ico"
SetupIconFile=assets\logo\jarvis_icon.ico
#endif

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "dist\JARVIS\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Launch {#AppName} now"; Flags: nowait postinstall skipifsilent

[Code]
// On uninstall, offer to remove the user's saved settings and API keys (stored in %APPDATA%\JARVIS).
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
  begin
    if MsgBox('Also delete your saved settings and API keys?' + #13#10 +
              '(Choose No if you plan to reinstall J.A.R.V.I.S later.)',
              mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      DelTree(ExpandConstant('{userappdata}\JARVIS'), True, True, True);
  end;
end;
