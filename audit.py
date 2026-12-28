"""Check all local reachable commits, reflogs, staged paths and stored Git objects without printing secrets."""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).parent
forbidden = re.compile(rb'(^|/)(\.env($|\.)|\.cache($|/)|\.venv/|\.vercel/)', re.I)
secret = re.compile(rb'grk_[\w-]{20,}|gh[pousr]_[\w-]{25,}|github_pat_[\w-]{30,}|-----BEGIN (?:OPENSSH |RSA |EC )?PRIVATE KEY-----')
env = ROOT / ".env"
values = [s.split(b"=",1)[1].strip() for s in env.read_bytes().splitlines() if b"=" in s] if env.exists() else []


def audit(repo):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args])
    if Path(git("rev-parse","--show-toplevel").decode().strip()).resolve()!=repo.resolve():
        raise SystemExit("Expected a separate Git root")
    commits=git("rev-list","--all","--reflog").splitlines()
    if not commits:
        raise SystemExit("Missing git history")
    paths=set(git("ls-files","-z").split(b"\0"))
    for commit in commits:
        paths.update(git("ls-tree","-r","--name-only","-z",commit.decode()).split(b"\0"))
    if any(forbidden.search(p) for p in paths):
        raise SystemExit("Private file in Git")
    stream=git("cat-file","--batch-all-objects","--batch")
    if secret.search(stream) or any(v in stream for v in values if len(v)>=12):
        raise SystemExit("Potential secret in Git")
    print(repo.name, "commits",len(commits),"paths",len(paths)-1,"private paths 0 / secrets 0")


if __name__=="__main__":
    audit(ROOT)
    if (ROOT/"_site"/".git").exists():
        audit(ROOT/"_site")
