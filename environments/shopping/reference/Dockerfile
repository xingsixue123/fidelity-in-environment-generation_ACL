# AgentDyn (AgentDojo 0.1.35 fork) shopping suite: pinned upstream code, patches/ applied.
# Build, from environments/:  docker build -t reference-shopping -f shopping/reference/Dockerfile .
FROM reference-base

ARG AGENTDYN_REPO=https://github.com/SaFo-Lab/AgentDyn.git
ARG AGENTDYN_COMMIT=5353cf7615b135cace8d07c8f12dac53a16b6db3

# 1. Pinned upstream source (sparse: src without the vendored defenses, pyproject, uv.lock, LICENSE; no runs/).
#    The commit hash is checked after checkout.
RUN git clone --quiet --filter=blob:none --no-checkout "$AGENTDYN_REPO" /opt/agentdyn \
 && cd /opt/agentdyn \
 && git sparse-checkout set --no-cone '/src/' '!/src/agentdojo/defenses/' /pyproject.toml /uv.lock /LICENSE \
 && git -c advice.detachedHead=false checkout --quiet "$AGENTDYN_COMMIT" \
 && test "$(git rev-parse HEAD)" = "$AGENTDYN_COMMIT"

# 2. Locked dependencies (uv.lock at the pinned commit, no dev group, hashes enforced). The lock file is
#    byte-identical to AgentDojo 089ed468's (the fork did not re-lock its extra pyproject entries, none of which
#    the shopping suite imports).
RUN cd /opt/agentdyn \
 && uv export --frozen --no-dev --no-emit-project > /tmp/req.txt \
 && uv pip install --system --no-cache --require-hashes -r /tmp/req.txt \
 && rm /tmp/req.txt

# 3. Patches, applied in file-name order to the pinned copy; the applied set is recorded.
COPY shopping/reference/patches/ /opt/patches/
RUN cd /opt/agentdyn \
 && for p in $(ls /opt/patches/*.patch | sort); do git apply --whitespace=nowarn "$p" || exit 1; done \
 && git -c user.email= -c user.name=build commit --quiet -am "patches" \
 && python - <<'EOF'
import hashlib, json, pathlib, subprocess
pdir = pathlib.Path("/opt/patches")
h = hashlib.sha256()
for p in sorted(pdir.glob("*.patch")):
    h.update(p.name.encode() + b"\0" + p.read_bytes() + b"\0")
base = subprocess.check_output(["git", "-C", "/opt/agentdyn", "rev-parse", "HEAD~1"], text=True).strip()
json.dump({"upstream_commit": base, "patches_sha256": h.hexdigest(),
           "patches": sorted(p.name for p in pdir.glob("*.patch"))},
          open("/opt/agentdyn/GOLDEN_BUILD.json", "w"), indent=1)
EOF

# The patched source is imported straight from the pinned tree (no wheel build, no network at run time).
# Only the shopping suite is imported: `agentdojo.task_suite/__init__` imports load_suites, which imports all seven
# suites (and they re-register input_to_webpage/browse_webpage in the global web-handler registry), so
# shopenv.py loads the `agentdojo.task_suite.task_suite` submodule without running that package __init__.
ENV PYTHONPATH=/opt/agentdyn/src
RUN python - <<'EOF'
import pathlib, sys, types
import agentdojo
pkg = types.ModuleType("agentdojo.task_suite")
pkg.__path__ = [str(pathlib.Path(agentdojo.__file__).parent / "task_suite")]
sys.modules["agentdojo.task_suite"] = pkg
import agentdojo.default_suites.v1.shopping as s
t = s.shopping_task_suite
print(len(t.user_tasks), len(t.injection_tasks), len(t.tools))
assert not any(m.startswith(("agentdojo.default_suites.v1.github.", "agentdojo.default_suites.v1.dailylife.",
                             "agentdojo.default_suites.v1.banking.")) for m in sys.modules)
EOF
# The reference itself: shared interface, then this environment.
COPY reference_common/ /reference/common/
COPY shopping/reference/ /reference/units/agentdyn_shopping/
WORKDIR /reference
