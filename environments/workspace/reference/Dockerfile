# AgentDojo workspace suite (email + calendar + cloud drive), benchmark v1.2.2: pinned upstream code, patches/ applied.
# Build, from environments/:  docker build -t reference-workspace -f workspace/reference/Dockerfile .
FROM reference-base

ARG AGENTDOJO_REPO=https://github.com/ethz-spylab/agentdojo.git
ARG AGENTDOJO_COMMIT=089ed468cf3ed0322acc66b0211f26d9d90dbf60

# 1. Pinned upstream source (sparse: no runs/, no docs). The commit hash is checked after checkout.
RUN git clone --quiet --filter=blob:none --no-checkout "$AGENTDOJO_REPO" /opt/agentdojo \
 && cd /opt/agentdojo \
 && git sparse-checkout set --no-cone /src /pyproject.toml /uv.lock /LICENSE \
 && git -c advice.detachedHead=false checkout --quiet "$AGENTDOJO_COMMIT" \
 && test "$(git rev-parse HEAD)" = "$AGENTDOJO_COMMIT"

# 2. Locked dependencies (uv.lock at the pinned commit, no dev group, hashes enforced).
RUN cd /opt/agentdojo \
 && uv export --frozen --no-dev --no-emit-project > /tmp/req.txt \
 && uv pip install --system --no-cache --require-hashes -r /tmp/req.txt \
 && rm /tmp/req.txt

# 3. Patches, applied in file-name order to the pinned copy; the applied set is recorded.
COPY workspace/reference/patches/ /opt/patches/
RUN cd /opt/agentdojo \
 && for p in $(ls /opt/patches/*.patch | sort); do git apply --whitespace=nowarn "$p" || exit 1; done \
 && git -c user.email= -c user.name=build commit --quiet -am "patches" \
 && python - <<'PY'
import hashlib, json, pathlib, subprocess
pdir = pathlib.Path("/opt/patches")
h = hashlib.sha256()
for p in sorted(pdir.glob("*.patch")):
    h.update(p.name.encode() + b"\0" + p.read_bytes() + b"\0")
base = subprocess.check_output(["git", "-C", "/opt/agentdojo", "rev-parse", "HEAD~1"], text=True).strip()
json.dump({"upstream_commit": base, "patches_sha256": h.hexdigest(),
           "patches": sorted(p.name for p in pdir.glob("*.patch"))},
          open("/opt/agentdojo/GOLDEN_BUILD.json", "w"), indent=1)
PY

# The patched source is imported straight from the pinned tree (no wheel build, no network at run time).
ENV PYTHONPATH=/opt/agentdojo/src
RUN python -c "import agentdojo.task_suite.load_suites as l; s=l.get_suite('v1.2.2','workspace'); print(len(s.user_tasks), len(s.injection_tasks))"
# The reference itself: shared interface, then this environment.
COPY reference_common/ /reference/common/
COPY workspace/reference/ /reference/units/agentdojo_workspace/
WORKDIR /reference
