; ModuBox Inno Setup Kurulum Betigi
#ifndef AppVersion
  #define AppVersion "1.0.1"
#endif

[Setup]
AppId={{8E4C7A91-3B52-4F8C-9E21-5A7B1C9D0F32}
AppName=ModuBox
AppVersion={#AppVersion}
AppVerName=ModuBox v{#AppVersion}
AppPublisher=tekindev
AppPublisherURL=https://github.com/tekindev/modubox
AppSupportURL=https://github.com/tekindev/modubox/issues
AppUpdatesURL=https://github.com/tekindev/modubox/releases
DefaultDirName=C:\ModuBox
DefaultGroupName=ModuBox
DisableProgramGroupPage=yes
LicenseFile=LICENSE
OutputDir=dist
OutputBaseFilename=ModuBox_Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
ShowLanguageDialog=yes
UsePreviousLanguage=no
UninstallDisplayIcon={app}\ModuBox.exe

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "german"; MessagesFile: "compiler:Languages\German.isl"
Name: "french"; MessagesFile: "compiler:Languages\French.isl"
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[CustomMessages]
turkish.TaskStartup=ModuBox'ı Windows açılışında otomatik başlat
english.TaskStartup=Launch ModuBox automatically at Windows startup
german.TaskStartup=ModuBox beim Windows-Start automatisch ausführen
french.TaskStartup=Lancer ModuBox automatiquement au démarrage de Windows
spanish.TaskStartup=Iniciar ModuBox automáticamente al iniciar Windows

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "startup"; Description: "{cm:TaskStartup}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Dirs]
Name: "{app}\modules"
Name: "{app}\modules\araclar"
Name: "{app}\modules\tools_tools"
Name: "{app}\modules\veriler"

[Files]
Source: "dist\ModuBox.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\ModuBox"; Filename: "{app}\ModuBox.exe"
Name: "{group}\{cm:UninstallProgram,ModuBox}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\ModuBox"; Filename: "{app}\ModuBox.exe"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "ModuBox"; ValueData: """{app}\ModuBox.exe"""; Flags: uninsdeletevalue; Tasks: startup

[Run]
Filename: "{app}\ModuBox.exe"; Description: "{cm:LaunchProgram,ModuBox}"; Flags: nowait postinstall skipifsilent

[Code]
function GetModuBoxLangCode(): String;
var
  LangName: String;
begin
  LangName := ActiveLanguage;
  if LangName = 'turkish' then Result := 'tr'
  else if LangName = 'german' then Result := 'de'
  else if LangName = 'french' then Result := 'fr'
  else if LangName = 'spanish' then Result := 'es'
  else Result := 'en';
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  ConfigDir, ConfigPath, JsonText, LangCode: String;
begin
  if CurStep = ssPostInstall then
  begin
    ConfigDir := ExpandConstant('{app}\modules\veriler');
    ForceDirectories(ConfigDir);
    ConfigPath := ConfigDir + '\ayarlar.json';
    if not FileExists(ConfigPath) then
    begin
      LangCode := GetModuBoxLangCode();
      JsonText :=
        '{' + #13#10 +
        '  "theme": "dark",' + #13#10 +
        '  "language": "' + LangCode + '",' + #13#10 +
        '  "sort_by": "usage",' + #13#10 +
        '  "modules_dir": "modules",' + #13#10 +
        '  "usage_stats": {}' + #13#10 +
        '}' + #13#10;
      SaveStringToFile(ConfigPath, JsonText, False);
    end;
  end;
end;
