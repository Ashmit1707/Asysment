"""Exercise all seven methods over JSON lines, optionally in an offline container."""
import json
import subprocess
import sys
from tempfile import TemporaryDirectory

from tests.fixture import fixture


def smoke(docker=False):
    with TemporaryDirectory() as root:
        params, sha = fixture(root, mount="/data" if docker else None)
        cmd = (["docker", "run", "--rm", "-i", "--network=none", "--read-only",
                "-v", root + ":/data:ro", "submission"] if docker else [sys.executable, "main.py"])

        def run(requests):
            data = "".join(json.dumps(dict(method=m, params=p)) + "\n" for m, p in requests)
            out = subprocess.run(cmd, input=data, text=True, capture_output=True, timeout=60, check=True)
            replies = [json.loads(line) for line in out.stdout.splitlines()]
            if len(replies) != len(requests) or any("result" not in r for r in replies):
                raise RuntimeError(replies)
            return [r["result"] for r in replies]

        requests = [("start", params)]
        for question, answer in [
                ("What did you personally change in warehouse?", f"I added {sha} in inventory.py"),
                ("Which quantity guard is used?", "quantity >= 17")]:
            requests.extend([("suggest", {}), ("asked", {"question": question}),
                             ("record", {"candidate_answer": answer}), ("notes", {})])
        requests.append(("report", {}))
        params["mode"] = "copilot"
        replies = run(requests)
        report = replies[-1]
        if report["skills"]["understanding"]["level"] != 1:
            raise AssertionError(report)
        ranked = run([("rank", dict(job_description=params["job_description"],
                                    reports=[dict(candidate="one", report=report)]))])
        if [r["candidate"] for r in ranked[0]["ranking"]] != ["one"]:
            raise AssertionError(ranked)
        print("All seven methods completed over JSON lines.")


if __name__ == "__main__":
    smoke("--docker" in sys.argv)
