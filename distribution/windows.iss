[Setup]
AppId=InkMile
AppName=InkMile
AppVersion={#Version}
DefaultDirName={localappdata}\Programs\InkMile
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
OutputDir=..\dist\installer
OutputBaseFilename=InkMile-{#Version}-Setup
Compression=lzma2
SolidCompression=yes
UninstallDisplayIcon={app}\InkMile.exe

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Files]
Source: "..\dist\InkMile\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\InkMile"; Filename: "{app}\InkMile.exe"
