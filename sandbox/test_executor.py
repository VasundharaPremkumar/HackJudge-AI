from docker_manager import get_docker_client
from executor import execute_project
from result_handler import handle_result

client = get_docker_client()

if client:
    project = input("Enter project name (success/runtime_error/infinite_loop): ")

    project_dir = f"test_projects/{project}"

    result = execute_project(client, project_dir)

    final_result = handle_result(result)

    print(final_result)