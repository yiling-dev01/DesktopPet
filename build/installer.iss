; ============================================================
;  桌面小宠物 · Inno Setup 6 安装脚本（Windows 10 及以上 / x64）
;  编译前先运行 build\build_exe.bat 生成 dist\DesktopPet
;  在 Inno Setup Compiler 中打开本文件，按 Ctrl+F9 编译
;  输出：build\output\DesktopPet-Setup-1.0.0.exe
; ============================================================

#define MyAppName "桌面小宠物"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "DesktopPet"
#define MyAppExeName "DesktopPet.exe"
#define MyAppURL "https://localhost/"

[Setup]
; 固定 AppId，保证升级安装时覆盖同一版本
AppId={{B7E4C2A1-9D53-4F18-8C60-3A1E7D5B9F02}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
; 安装到当前用户目录，普通权限即可安装，不弹 UAC
DefaultDirName={localappdata}\Programs\DesktopPet
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=output
OutputBaseFilename=DesktopPet-Setup-{#MyAppVersion}
SetupIconFile=..\resources\icons\app.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; 若你的 Inno Setup 未附带中文语言包，把下一行改成：
; Name: "english"; MessagesFile: "compiler:Default.isl"

[Languages]
Name: "chinesesimplified"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加选项:"
Name: "startupicon"; Description: "开机自动启动小宠物"; GroupDescription: "附加选项:"; Flags: unchecked

[Files]
; 打包产物（含 _internal 与可替换的 resources 目录）整体复制
Source: "..\dist\DesktopPet\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
; 说明文档
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\resources\README.txt"; DestDir: "{app}\resources"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\卸载 {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon
Name: "{userstartup}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: startupicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "立即启动小宠物"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; 卸载时保留用户养成存档（位于 %APPDATA%\DesktopPet），这里不做清理
