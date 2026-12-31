; Odojo installer. Build on Linux or Windows:  makensis odojo.nsi
Unicode true
!define APP "Odojo"
!define VERSION "1.0.0"
!define PUBLISHER "Ebrahiem Abdellatef"
!define UNKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP}"

Name "${APP}"
OutFile "Odojo-Setup.exe"
InstallDir "$LOCALAPPDATA\Programs\${APP}"
RequestExecutionLevel user
SetCompressor /SOLID lzma
BrandingText "${APP} ${VERSION} - ${PUBLISHER}"
VIProductVersion "1.0.0.0"
VIAddVersionKey "ProductName" "${APP}"
VIAddVersionKey "CompanyName" "${PUBLISHER}"
VIAddVersionKey "LegalCopyright" "${PUBLISHER}"
VIAddVersionKey "FileDescription" "${APP} - Where Odoo developers train"
VIAddVersionKey "FileVersion" "${VERSION}"

!include "MUI2.nsh"
!define MUI_ICON "odojo.ico"
!define MUI_UNICON "odojo.ico"
!define MUI_ABORTWARNING
!define MUI_FINISHPAGE_RUN
!define MUI_FINISHPAGE_RUN_FUNCTION "LaunchApp"
!define MUI_FINISHPAGE_RUN_TEXT "$(OpenApp)"
!define MUI_WELCOMEPAGE_TEXT "$(WelcomeText)"

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

!insertmacro MUI_LANGUAGE "English"
!insertmacro MUI_LANGUAGE "Arabic"

LangString OpenApp ${LANG_ENGLISH} "Open Odojo"
LangString OpenApp ${LANG_ARABIC} "افتح Odojo"
LangString WelcomeText ${LANG_ENGLISH} "Odojo installs Odoo Community on this computer, one click per version, and tests every step.$\r$\n$\r$\nThis setup copies Odojo into your user folder and adds shortcuts. It needs no administrator rights. Odoo itself is installed later, from inside Odojo.$\r$\n$\r$\nCrafted by ${PUBLISHER}. Not made or endorsed by Odoo S.A."
LangString WelcomeText ${LANG_ARABIC} "يثبّت Odojo نظام Odoo Community على هذا الجهاز بضغطة واحدة لكل إصدار، ويختبر كل خطوة.$\r$\n$\r$\nينسخ هذا المثبِّت Odojo إلى مجلدك الشخصي ويضيف الاختصارات، ولا يحتاج صلاحيات المدير. أما Odoo نفسه فيُثبَّت لاحقًا من داخل Odojo.$\r$\n$\r$\nمن تطوير ${PUBLISHER}. ليس من إنتاج Odoo S.A. ولا برعايتها."
LangString PreparePython ${LANG_ENGLISH} "Preparing Python 3.12 (one-time download)..."
LangString PreparePython ${LANG_ARABIC} "تجهيز Python 3.12 (تنزيل لمرة واحدة)..."
LangString AskWipe ${LANG_ENGLISH} "Also delete everything Odojo installed on this computer?$\r$\n$\r$\nYES deletes all Odoo versions, the modules in their custom-addons folders, Odojo's settings, and Odojo's own PostgreSQL 16 with its databases. This cannot be undone.$\r$\n$\r$\nNO removes only the Odojo program and keeps all of that."
LangString AskWipe ${LANG_ARABIC} "هل تريد أيضًا حذف كل ما ثبّته Odojo على هذا الجهاز؟$\r$\n$\r$\n«نعم» يحذف كل إصدارات Odoo والموديولات داخل مجلدات custom-addons وإعدادات Odojo ونسخة PostgreSQL 16 الخاصة به مع قواعد بياناتها. لا يمكن التراجع عن ذلك.$\r$\n$\r$\n«لا» يزيل برنامج Odojo فقط ويبقي كل ذلك."

Function LaunchApp
  Exec '"$SYSDIR\wscript.exe" "$INSTDIR\launch.vbs"'
FunctionEnd

Function .onInit
  !insertmacro MUI_LANGDLL_DISPLAY
FunctionEnd

Function un.onInit
  !insertmacro MUI_UNGETLANGUAGE
FunctionEnd

Section "Install"
  SetOutPath "$INSTDIR"
  File "..\start.ps1"
  File "..\start.bat"
  File "..\launch.vbs"
  File "..\test-windows.bat"
  File "..\README.md"
  File "..\LICENSE"
  File "odojo.ico"
  SetOutPath "$INSTDIR\devkit"
  File "..\devkit\app.py"
  File "..\devkit\engine.py"
  File "..\devkit\ui.html"
  File "..\devkit\guide.html"
  File "..\devkit\guide-ar.html"
  File "..\devkit\icon.svg"
  SetOutPath "$INSTDIR\bin"
  File "uv.exe"
  SetOutPath "$INSTDIR"

  DetailPrint "$(PreparePython)"
  nsExec::ExecToLog '"$INSTDIR\bin\uv.exe" python install 3.12'
  Pop $0

  CreateShortcut "$SMPROGRAMS\${APP}.lnk" "$SYSDIR\wscript.exe" '"$INSTDIR\launch.vbs"' "$INSTDIR\odojo.ico" 0
  CreateShortcut "$DESKTOP\${APP}.lnk" "$SYSDIR\wscript.exe" '"$INSTDIR\launch.vbs"' "$INSTDIR\odojo.ico" 0
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "${UNKEY}" "DisplayName" "${APP}"
  WriteRegStr HKCU "${UNKEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UNKEY}" "Publisher" "${PUBLISHER}"
  WriteRegStr HKCU "${UNKEY}" "DisplayIcon" "$INSTDIR\odojo.ico"
  WriteRegStr HKCU "${UNKEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNKEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "${UNKEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNKEY}" "NoRepair" 1
  WriteRegDWORD HKCU "${UNKEY}" "EstimatedSize" 36000
SectionEnd

Section "Uninstall"
  MessageBox MB_YESNO|MB_ICONQUESTION|MB_DEFBUTTON2 "$(AskWipe)" IDNO keep
    nsExec::ExecToLog '"$INSTDIR\bin\uv.exe" run --no-project --python 3.12 "$INSTDIR\devkit\app.py" --uninstall --yes'
    Pop $0
  keep:
  Delete "$SMPROGRAMS\${APP}.lnk"
  Delete "$DESKTOP\${APP}.lnk"
  RMDir /r "$INSTDIR"
  DeleteRegKey HKCU "${UNKEY}"
SectionEnd
