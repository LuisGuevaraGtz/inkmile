Unicode true
RequestExecutionLevel user
Name "InkMile (online setup)"
OutFile "${Output}"
InstallDir "$LOCALAPPDATA\Programs\InkMileOnline"
Page license
LicenseData "${Source}\LICENSE"
Page instfiles
UninstPage uninstConfirm
UninstPage instfiles
Section
  SetOutPath "$INSTDIR"
  File /r "${Source}\*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateShortcut "$SMPROGRAMS\InkMile.lnk" "$INSTDIR\InkMile.cmd"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\InkMileOnline" "DisplayName" "InkMile"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\InkMileOnline" "UninstallString" '$\"$INSTDIR\Uninstall.exe$\"'
  IfSilent done
  MessageBox MB_YESNO "Launch InkMile and download required components from GitHub and PyPI (~400 MB)?" IDNO done
  ExecShell "open" "$INSTDIR\InkMile.cmd"
  done:
SectionEnd
Section "Uninstall"
  Delete "$SMPROGRAMS\InkMile.lnk"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\InkMileOnline"
  !include "${Cleanup}"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
SectionEnd
