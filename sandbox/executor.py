
import docker
import time
from docker_manager import create_container, start_container


def execute_project(client, project_dir, filename="main.py"):

    container = None
    start_time = time.perf_counter()

    execution_result = {
        "exit_code": -1,
        "stdout": "",
        "stderr": "",
        "execution_time": 0,
        "memory_usage": 0
    }

    try:
        # Create and start isolated Docker container
        container = create_container(client, project_dir)
        start_container(container)

        # Python-based execution timeout (10 seconds)
        timeout_script = """
import runpy
import signal
import sys

def stop_execution(signum, frame):
    print("Execution exceeded the 10-second time limit.", file=sys.stderr)
    raise SystemExit(124)

signal.signal(signal.SIGALRM, stop_execution)
signal.alarm(10)

script_path = sys.argv[1]
sys.argv = [script_path]

try:
    runpy.run_path(script_path, run_name="__main__")
finally:
    signal.alarm(0)
"""

        # Execute submitted Python program
        result = container.exec_run(
            ["python", "-c", timeout_script, filename],
            workdir="/workspace",
            demux=True
        )

        # Calculate execution time
        execution_time = round(
            time.perf_counter() - start_time, 4
        )

        # Separate stdout and stderr
        stdout, stderr = result.output

        # Collect Docker memory statistics
        memory_usage = 0

        try:
            stats = container.stats(stream=False)

            memory_usage = stats.get(
                "memory_stats", {}
            ).get("max_usage", 0)

            if not memory_usage:
                memory_usage = stats.get(
                    "memory_stats", {}
                ).get("usage", 0)

        except Exception as e:
            print("Memory statistics unavailable:", e)

        # Store execution details
        execution_result = {
            "exit_code": result.exit_code,
            "stdout": stdout.decode(
                "utf-8", errors="replace"
            ) if stdout else "",
            "stderr": stderr.decode(
                "utf-8", errors="replace"
            ) if stderr else "",
            "execution_time": execution_time,
            "memory_usage": memory_usage
        }

    except docker.errors.DockerException as e:
        execution_result["stderr"] = str(e)

    except Exception as e:
        execution_result["stderr"] = str(e)

    finally:
        execution_result["execution_time"] = round(
            time.perf_counter() - start_time, 4
        )

        # Always remove the container
        if container:
            try:
                container.remove(force=True)
                print("Container removed successfully!")

            except docker.errors.DockerException as e:
                print("Container cleanup failed:", e)

    return execution_result
