
from pathlib import Path

from docker_manager import get_docker_client
from executor import execute_project
from result_handler import handle_result


def main():

    client = get_docker_client()

    if not client:
        print("Docker is unavailable.")
        return

    project = input(
        "Enter project name (success/runtime_error/infinite_loop): "
    ).strip()

    allowed_projects = [
        "success",
        "runtime_error",
        "infinite_loop"
    ]

    if project not in allowed_projects:
        print("Invalid project name.")
        return

    project_dir = (
        Path(__file__).resolve().parent.parent
        / "test_projects"
        / project
    )

    if not project_dir.is_dir():
        print("Test project not found:", project_dir)
        return

    result = execute_project(client, str(project_dir))

    final_result = handle_result(result)

    print("\n========== EXECUTION RESULT ==========")

    for key, value in final_result.items():
        print(f"{key}: {value}")

    client.close()


if __name__ == "__main__":
    main()
