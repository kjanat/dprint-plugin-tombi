"""Select an unreleased Tombi revision without relying on the triggering push."""

import json
import os
import re
import subprocess
import tomllib

VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+")
ENGINE = re.compile(r"git\+https://github\.com/kjanat/tombi(?:\?[^#]*)?#([0-9a-f]{40})")


def run(*args):
    return subprocess.check_output(args, text=True).strip()


def versions(tags):
    return [tuple(map(int, tag.split("."))) for tag in tags if VERSION.fullmatch(tag)]


def revisions(ref):
    lock = tomllib.loads(run("git", "show", f"{ref}:Cargo.lock"))
    return {
        match[1]
        for package in lock["package"]
        if (match := ENGINE.fullmatch(package.get("source", "")))
    }


def plan(published, tags, current, head_revisions, published_revisions):
    if not head_revisions:
        raise ValueError("No pinned Tombi revision in Cargo.lock")
    if published and head_revisions == published_revisions:
        return None
    if tags:
        major, minor, patch = max(tags)
        version = ".".join(map(str, (major, minor, patch + 1)))
    else:
        version = current
    return {"tag": version, "bump": version != current}


if __name__ == "__main__":
    published_versions = versions(
        run(
            "gh", "api", "--paginate", f"repos/{os.environ['GITHUB_REPOSITORY']}/releases?per_page=100",
            "--jq", ".[] | select(.draft == false and .prerelease == false) | .tag_name",
        ).splitlines()
    )
    published = ".".join(map(str, max(published_versions))) if published_versions else None
    tags = versions(run("git", "tag", "--list").splitlines())
    current = tomllib.loads(run("git", "show", "HEAD:Cargo.toml"))["package"]["version"]
    print(json.dumps(plan(
        published, tags, current, revisions("HEAD"),
        revisions(f"refs/tags/{published}") if published else set(),
    )))
