import psutil
from tools.windows import windows
from tools.windows.processes import find_processes, close_process


def main():

    print("=" * 50)
    print("          PBJ PROCESS MANAGEMENT TEST")
    print("=" * 50)

    while True:

        process_name = input(
            "\nEnter process name to close (or 'exit'): "
        ).strip()

        if process_name.casefold() == "exit":
            print("Exiting...")
            break

        if not process_name:
            print("Please enter a process name.")
            continue

        # Find matching processes
        results = find_processes(process_name)

        if not results:
            print(f"\nNo running process found: {process_name}")
            continue

        print("\nMatching Processes:")
        print("-" * 50)

        for index, process in enumerate(results, start=1):
            print(
                f"{index}. {process['name']} "
                f"| PID: {process['pid']}"
            )

        # Select process
        if len(results) == 1:
            selected = results[0]

        else:
            try:
                choice = int(input("\nSelect process number: "))

                if choice < 1 or choice > len(results):
                    print("Invalid selection.")
                    continue

                selected = results[choice - 1]

            except ValueError:
                print("Please enter a valid number.")
                continue

        # Confirmation
        print(
            f"\nSelected: {selected['name']} "
            f"(PID: {selected['pid']})"
        )

        confirm = input("Do you want to close it? (y/n): ")

        if confirm.casefold() != "y":
            print("Operation cancelled.")
            continue

        # Close process
        result = close_process(
            pid=selected["pid"],
            confirm=True,
            force=False
        )

        print("\nResult:")
        print("-" * 50)
        print(result)


if __name__ == "__main__":
    main()