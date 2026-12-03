
def handle_result(execution_result):

    exit_code = execution_result.get("exit_code", -1)

    stdout = execution_result.get("stdout", "")
    stderr = execution_result.get("stderr", "")

    if exit_code == 0:
        status = "Success"

    elif exit_code == 124:
        status = "Timeout"

    elif exit_code == -1:
        status = "Execution Failed"

    else:
        status = "Runtime Error"

    return {
        "status": status,
        "output": stdout,
        "error": stderr,
        "exit_code": exit_code,
        "execution_time": execution_result.get(
            "execution_time", 0
        ),
        "memory_usage": execution_result.get(
            "memory_usage", 0
        )
    }
