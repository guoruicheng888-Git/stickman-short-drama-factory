@echo off
chcp 65001 >nul
echo ==================================================
echo   暗黑火柴人短剧工厂插件 (v3.2) - 一键同步最新规则
echo ==================================================
echo.
git pull --rebase
echo.
if %errorlevel% equ 0 (
    echo [成功] 已同步 GitHub 最新版 Skill 与校验规则！
) else (
    echo [失败] 同步未成功，请确认已登录 GitHub 且仍在作者白名单权限内。
)
echo.
pause
