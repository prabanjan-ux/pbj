import subprocess
import time

applications = {
    # Browsers
    "chrome": [r"C:\Program Files\Google\Chrome\Application\chrome.exe"],
    "edge": ["C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"],

    # Development
    "vscode": [r"C:\Users\praba\AppData\Local\Programs\Microsoft VS Code\Code.exe"],
    "pycharm": [r"pycharm64.exe"],

    # AI
    "chatgpt": ["explorer.exe", r"shell:AppsFolder\OpenAI.ChatGPT-Desktop_2p2nqsd0c76g0!ChatGPT"],

    # Windows Utilities
    "notepad": ["notepad.exe"],
    "calculator": ["calc.exe"],
    "explorer": ["explorer.exe"],
    "task manager": ["taskmgr.exe"],
    "cmd": ["cmd.exe"],
    "powershell": ["powershell.exe"],

    # Productivity
    "word": [
        r"C:\Program Files\Microsoft Office\root\Office16\WINWORD.EXE"
    ],
    "excel": [
        r"C:\Program Files\Microsoft Office\root\Office16\EXCEL.EXE"
    ],

    "powerpoint": [
        r"C:\Program Files\Microsoft Office\root\Office16\POWERPNT.EXE"
    ],

    # Communication
    "telegram": ["explorer.exe",
                 r"shell:AppsFolder\TelegramMessengerLLP.TelegramDesktop_t4vj0pshhgkwm!Telegram.TelegramDesktop.Store"]}


def test_applications():

    working = []
    not_working = []

    print("\n========== PBJ APPLICATION TEST ==========\n")

    for name, command in applications.items():

        print(f"Testing {name}...", end=" ")

        try:
            process = subprocess.Popen(
                command,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )

            working.append(name)
            print("SUCCESS")

            # Small delay between launches
            time.sleep(1)

        except FileNotFoundError:
            not_working.append((name, "Executable not found"))
            print("FAILED - Executable not found")

        except Exception as e:
            not_working.append((name, str(e)))
            print(f"FAILED - {e}")

    # Final Report
    print("\n========== TEST SUMMARY ==========\n")

    print(f"Total Applications : {len(applications)}")
    print(f"Working            : {len(working)}")
    print(f"Not Working        : {len(not_working)}")

    print("\n---------- WORKING APPLICATIONS ----------")

    for app in working:
        print(f"[OK] {app}")

    print("\n---------- FAILED APPLICATIONS ----------")

    for app, reason in not_working:
        print(f"[FAILED] {app} - {reason}")

    print("\n==========================================")


if __name__ == "__main__":
    test_applications()