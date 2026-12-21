[Setup]
AppId=FoliVoz
AppName=FoliVoz
AppVersion={#Version}
DefaultDirName={localappdata}\Programs\FoliVoz
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
OutputDir=..\dist\installer
OutputBaseFilename=FoliVoz-{#Version}-Setup
Compression=lzma2
SolidCompression=yes
UninstallDisplayIcon={app}\FoliVoz.exe

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Files]
Source: "..\dist\FoliVoz\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\FoliVoz"; Filename: "{app}\FoliVoz.exe"
