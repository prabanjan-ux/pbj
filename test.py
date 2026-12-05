from pathlib import Path
import subprocess
import time

folders = {
    "downloads": Path.home() / "Downloads",
    "documents": Path.home() / "Documents",
    "desktop": Path.home() / "Desktop"
}


def test_folders():

    working = []
    not_working = []

    print("\n========== PBJ FOLDER TEST ==========\n")

    for name, folder_path in folders.items():

        print(f"Testing {name}...", end=" ")

        try:
            if folder_path.exists() and folder_path.is_dir():

                subprocess.Popen(["explorer.exe", str(folder_path)])

                working.append(name)
                print("SUCCESS")

                time.sleep(1)

            else:
                not_working.append((name, "Folder does not exist"))
                print("FAILED - Folder not found")

        except Exception as e:
            not_working.append((name, str(e)))
            print(f"FAILED - {e}")

    # Final Report
    print("\n========== TEST SUMMARY ==========\n")

    print(f"Total Folders : {len(folders)}")
    print(f"Working       : {len(working)}")
    print(f"Not Working   : {len(not_working)}")

    print("\n---------- WORKING FOLDERS ----------")

    for folder in working:
        print(f"[OK] {folder}")

    print("\n---------- FAILED FOLDERS ----------")

    for folder, reason in not_working:
        print(f"[FAILED] {folder} - {reason}")

    print("\n====================================")


if __name__ == "__main__":
    test_folders()