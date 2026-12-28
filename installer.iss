; ModuBox Inno Setup Kurulum Betigi
#ifndef AppVersion
  #define AppVersion "1.0.5"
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
SetupIconFile=gui\modubox.ico
UninstallDisplayIcon={app}\ModuBox.exe
CloseApplications=yes
VersionInfoVersion={#AppVersion}.0
VersionInfoCompany=tekindev
VersionInfoDescription=ModuBox Kurulum Sihirbazi
VersionInfoProductName=ModuBox
VersionInfoProductVersion={#AppVersion}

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

turkish.TypeFull=Tam Kurulum (Tüm Modüller)
english.TypeFull=Full Installation (All Modules)
german.TypeFull=Vollständige Installation (Alle Module)
french.TypeFull=Installation complète (Tous les modules)
spanish.TypeFull=Instalación completa (Todos los módulos)

turkish.TypeCustom=Özel Kurulum (Modülleri Seç)
english.TypeCustom=Custom Installation (Select Modules)
german.TypeCustom=Benutzerdefiniert (Module wählen)
french.TypeCustom=Installation personnalisée (Choisir)
spanish.TypeCustom=Instalación personalizada (Elegir módulos)

turkish.TypeMinimal=Yalnızca Ana Uygulama (Modülsüz)
english.TypeMinimal=Core App Only (No Modules)
german.TypeMinimal=Nur Hauptprogramm (Ohne Module)
french.TypeMinimal=Application principale uniquement
spanish.TypeMinimal=Solo aplicación principal

turkish.CompCore=ModuBox Ana Uygulaması
english.CompCore=ModuBox Core Application
german.CompCore=ModuBox Hauptanwendung
french.CompCore=Application principale ModuBox
spanish.CompCore=Aplicación principal ModuBox

turkish.CompBelge=Belge Dönüştürücü (Pandoc otomatik kurulur)
english.CompBelge=Document Converter (auto-installs Pandoc)
german.CompBelge=Dokumentkonverter (Pandoc automatisch)
french.CompBelge=Convertisseur de documents (Pandoc auto)
spanish.CompBelge=Conversor de documentos (Pandoc auto)

turkish.CompExif=EXIF Görüntüleyici
english.CompExif=EXIF Viewer
german.CompExif=EXIF-Betrachter
french.CompExif=Visionneuse EXIF
spanish.CompExif=Visor EXIF

turkish.CompKripto=Kripto & Kodlayıcı
english.CompKripto=Crypto & Encoder
german.CompKripto=Krypto & Kodierer
french.CompKripto=Crypto & Encodeur
spanish.CompKripto=Cripto y codificador

turkish.CompMedya=Medya Dönüştürücü (FFmpeg otomatik kurulur)
english.CompMedya=Media Converter (auto-installs FFmpeg)
german.CompMedya=Medienkonverter (FFmpeg automatisch)
french.CompMedya=Convertisseur média (FFmpeg auto)
spanish.CompMedya=Conversor multimedia (FFmpeg auto)

turkish.CompMetin=Metin Araçları
english.CompMetin=Text Tools
german.CompMetin=Textwerkzeuge
french.CompMetin=Outils texte
spanish.CompMetin=Herramientas de texto

turkish.CompQrGen=QR Kod Oluşturucu
english.CompQrGen=QR Code Generator
german.CompQrGen=QR-Code-Generator
french.CompQrGen=Générateur QR
spanish.CompQrGen=Generador QR

turkish.CompQrScan=QR Kod Tarayıcı
english.CompQrScan=QR Code Scanner
german.CompQrScan=QR-Code-Scanner
french.CompQrScan=Scanner QR
spanish.CompQrScan=Escáner QR

turkish.CompQrTransfer=QR Dosya Aktarımı
english.CompQrTransfer=QR File Transfer
german.CompQrTransfer=QR-Dateiübertragung
french.CompQrTransfer=Transfert QR
spanish.CompQrTransfer=Transferencia QR

turkish.CompResim=Resim Dönüştürücü
english.CompResim=Image Converter
german.CompResim=Bildkonverter
french.CompResim=Convertisseur d'images
spanish.CompResim=Conversor de imágenes

turkish.CompSesEdit=Ses Düzenleyici (FFmpeg otomatik kurulur)
english.CompSesEdit=Audio Editor (auto-installs FFmpeg)
german.CompSesEdit=Audio-Editor (FFmpeg automatisch)
french.CompSesEdit=Éditeur audio (FFmpeg auto)
spanish.CompSesEdit=Editor de audio (FFmpeg auto)

turkish.CompSesRec=Ses Kaydedici (FFmpeg otomatik kurulur)
english.CompSesRec=Audio Recorder (auto-installs FFmpeg)
german.CompSesRec=Audiorekorder (FFmpeg automatisch)
french.CompSesRec=Enregistreur audio (FFmpeg auto)
spanish.CompSesRec=Grabadora de audio (FFmpeg auto)

turkish.CompYt=YouTube İndirici (yt-dlp & FFmpeg otomatik kurulur)
english.CompYt=YouTube Downloader (auto-installs yt-dlp & FFmpeg)
german.CompYt=YouTube-Downloader (yt-dlp & FFmpeg auto)
french.CompYt=Téléchargeur YouTube (yt-dlp & FFmpeg auto)
spanish.CompYt=Descargador de YouTube (yt-dlp y FFmpeg auto)

turkish.UninstallCleanData=ModuBox ayarları, indirilen modüller ve harici araçlar (C:\ModuBox klasörünün tamamı) da kalıcı olarak silinsin mi?
english.UninstallCleanData=Do you also want to permanently delete ModuBox settings, downloaded modules, and external tools (the entire installation folder)?
german.UninstallCleanData=Möchten Sie auch alle ModuBox-Einstellungen, heruntergeladenen Module und externen Tools (den gesamten Installationsordner) dauerhaft löschen?
french.UninstallCleanData=Voulez-vous également supprimer définitivement les paramètres ModuBox, les modules téléchargés et les outils externes (tout le dossier d'installation) ?
spanish.UninstallCleanData=¿Deseas eliminar también de forma permanente la configuración de ModuBox, los módulos descargados y las herramientas externas (toda la carpeta de instalación)?

[Types]
Name: "full"; Description: "{cm:TypeFull}"
Name: "minimal"; Description: "{cm:TypeMinimal}"
Name: "custom"; Description: "{cm:TypeCustom}"; Flags: iscustom

[Components]
Name: "core"; Description: "{cm:CompCore}"; Types: full minimal custom; Flags: fixed
Name: "mod_belge"; Description: "{cm:CompBelge}"; Types: full
Name: "mod_exif"; Description: "{cm:CompExif}"; Types: full
Name: "mod_kripto"; Description: "{cm:CompKripto}"; Types: full
Name: "mod_medya"; Description: "{cm:CompMedya}"; Types: full
Name: "mod_metin"; Description: "{cm:CompMetin}"; Types: full
Name: "mod_qrgen"; Description: "{cm:CompQrGen}"; Types: full
Name: "mod_qrscan"; Description: "{cm:CompQrScan}"; Types: full
Name: "mod_qrtransfer"; Description: "{cm:CompQrTransfer}"; Types: full
Name: "mod_resim"; Description: "{cm:CompResim}"; Types: full
Name: "mod_sesedit"; Description: "{cm:CompSesEdit}"; Types: full
Name: "mod_sesrec"; Description: "{cm:CompSesRec}"; Types: full
Name: "mod_yt"; Description: "{cm:CompYt}"; Types: full

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "startup"; Description: "{cm:TaskStartup}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Dirs]
Name: "{app}\modules"
Name: "{app}\modules\araclar"
Name: "{app}\modules\tools_tools"
Name: "{app}\modules\veriler"

[Files]
Source: "dist\ModuBox\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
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

procedure AddPendingMod(var JsonList: String; CompName, ModId: String);
begin
  if WizardIsComponentSelected(CompName) then
  begin
    if JsonList <> '' then JsonList := JsonList + ', ';
    JsonList := JsonList + '"' + ModId + '"';
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  ConfigDir, ConfigPath, PendingPath, JsonText, LangCode, PendingList: String;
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

    PendingList := '';
    AddPendingMod(PendingList, 'mod_belge', 'belge_donusturucu');
    AddPendingMod(PendingList, 'mod_exif', 'exif_goruntuleyici');
    AddPendingMod(PendingList, 'mod_kripto', 'kripto_kodlayici');
    AddPendingMod(PendingList, 'mod_medya', 'medya_donusturucu');
    AddPendingMod(PendingList, 'mod_metin', 'metin_araclari');
    AddPendingMod(PendingList, 'mod_qrgen', 'qr_olusturucu');
    AddPendingMod(PendingList, 'mod_qrscan', 'qr_tarayici');
    AddPendingMod(PendingList, 'mod_qrtransfer', 'qr_dosya_aktarimi');
    AddPendingMod(PendingList, 'mod_resim', 'resim_donusturucu');
    AddPendingMod(PendingList, 'mod_sesedit', 'ses_duzenleyici');
    AddPendingMod(PendingList, 'mod_sesrec', 'ses_kaydedici');
    AddPendingMod(PendingList, 'mod_yt', 'youtube_indirici');

    if PendingList <> '' then
    begin
      PendingPath := ConfigDir + '\pending_install.json';
      SaveStringToFile(PendingPath, '[' + PendingList + ']', False);
    end;
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  AppDir: String;
begin
  if (CurUninstallStep = usPostUninstall) and (not UninstallSilent) then
  begin
    AppDir := ExpandConstant('{app}');
    if DirExists(AppDir) then
    begin
      if MsgBox(ExpandConstant('{cm:UninstallCleanData}'), mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      begin
        DelTree(AppDir, True, True, True);
      end;
    end;
  end;
end;
