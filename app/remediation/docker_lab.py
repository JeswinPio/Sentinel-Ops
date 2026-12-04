"""Real lab backend (LAB_BACKEND=docker): the Postgres disk path and the nginx crash path run against real containers.

Real: the disk fault (log files written into lab-postgres's 64 MB tmpfs volume) and the nginx fault (a broken config,
then a restart that kills nginx); both metrics, read back through Prometheus with PromQL; cleanup_old_logs,
restore_config and restart_container (run against the containers); and the rollback snapshots. Every other metric
and tool falls through to the simulator, so the remaining scenarios keep working; the benchmark always uses
SimulatedInfra for reproducibility.

Docker is driven through the docker CLI with fixed argv lists: no shell string ever contains a tool argument.
"""

import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import httpx

from app.remediation.simulator import _SELECTOR, SimulatedInfra, ToolError

LOGS = "/var/log/postgresql"
SNAP = "/var/lib/sentinel-snapshot"
REAL_METRIC = 'disk_used_percent{instance="lab-postgres"}'
NGINX_UP = 'up{instance="lab-nginx"}'
REAL = {REAL_METRIC, NGINX_UP}  # selectors answered by Prometheus; the rest by the simulator
NGINX_CONF = "/etc/nginx/conf.d/default.conf"
GOOD_CONF = Path(__file__).resolve().parents[2] / "lab" / "nginx" / "default.conf"  # "last_known_good"
NGINX_SNAP = Path(tempfile.gettempdir()) / "sentinel-lab-nginx-snapshot.conf"
CONTAINERS = {"lab-postgres", "lab-webapp", "lab-nginx"}
_EMPTY_LOGS = f"find {LOGS} -mindepth 1 -delete"  # empties only the log volume, never the directory itself
_HTTP = httpx.Client(timeout=3, trust_env=False)  # one kept-alive connection; ignore system proxies for localhost
_DOCKER = shutil.which("docker") or r"C:\Program Files\Docker\Docker\resources\bin\docker.exe"


def _docker(*argv: str, timeout: float = 30) -> str:
    try:
        r = subprocess.run([_DOCKER, *argv], capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ToolError(f"docker unavailable: {exc}") from exc
    if r.returncode:
        raise ToolError(f"docker {argv[0]} failed: {r.stderr.strip()[:200]}")
    return r.stdout


def _sh(script: str) -> str:
    """Runs a fixed, argument-free script inside lab-postgres (chaos and snapshots only)."""
    return _docker("exec", "lab-postgres", "sh", "-c", script)


def _write(name: str, mb: int, old: bool) -> str:
    stamp = f"touch -d '2026-10-01 00:00:00' {LOGS}/{name}; " if old else ""
    return f"dd if=/dev/zero of={LOGS}/{name} bs=512K count={mb * 2} 2>/dev/null; {stamp}"


def _put_nginx_conf(path: Path) -> None:
    """docker cp works on a stopped container, so this also revives a crashed nginx."""
    _docker("cp", str(path), f"lab-nginx:{NGINX_CONF}")
    _docker("start", "lab-nginx")


class DockerLab(SimulatedInfra):
    def __init__(self, prometheus_url: str = "http://127.0.0.1:9090", post_wait_s: float = 8,
                 alertmanager_url: str = "http://127.0.0.1:9093") -> None:
        super().__init__()
        self.prometheus_url = prometheus_url
        self.alertmanager_url = alertmanager_url
        self.post_wait_s = post_wait_s

    # ---- metrics: the real ones come from Prometheus ------------------------------------------------
    def query(self, promql: str) -> float:
        selector = promql.replace(" ", "")
        if selector not in REAL:
            return super().query(promql)
        try:
            r = _HTTP.get(f"{self.prometheus_url}/api/v1/query", params={"query": selector})
            result = r.json()["data"]["result"]
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            raise ToolError(f"prometheus unavailable: {exc}") from exc
        if not result:
            raise ToolError("prometheus has no sample for " + selector)
        value = float(result[0]["value"][1])
        m = _SELECTOR.match(selector)
        self.state[m[2]][m[1]] = round(value, 1)  # keeps /lab and the dashboard real
        return value

    def check(self, condition: dict, wait: bool = False) -> dict:
        """A real recovery check may need a scrape or two to show the fix: with wait, poll until it holds or time runs out."""
        deadline = time.monotonic() + (min(float(condition.get("within_seconds") or self.post_wait_s), self.post_wait_s) if wait else 0)
        while True:
            result = super().check(condition)
            if result["ok"] or condition["promql"].replace(" ", "") not in REAL or time.monotonic() >= deadline:
                return result
            time.sleep(0.3)

    def refresh(self) -> dict:
        for selector in REAL:
            try:
                self.query(selector)
            except ToolError:
                pass  # the dashboard keeps the last reading; tools and checks still fail loudly
        return self.state

    # ---- chaos -----------------------------------------------------------------------------------------
    def reset(self) -> None:
        SimulatedInfra.__init__(self)
        _put_nginx_conf(GOOD_CONF)
        _sh(f"{_EMPTY_LOGS}; find {SNAP} -delete 2>/dev/null; " + _write("postgresql-current.log", 28, old=False))
        self._wait_for(lambda: self.query(REAL_METRIC) < 60 and self.query(NGINX_UP) == 1)
        # Old alerts must clear in Prometheus and in Alertmanager first: Alertmanager merges a new firing into an alert it
        # still holds as active, keeping the old startsAt, and the webhook would skip it as a repeat.
        self._wait_for(self._alerts_cleared, seconds=20)  # a leftover alert from before a restart can take ~10 s

    def _alerts_cleared(self) -> bool:
        return (not _HTTP.get(f"{self.prometheus_url}/api/v1/alerts").json()["data"]["alerts"]
                and not _HTTP.get(f"{self.alertmanager_url}/api/v2/alerts", params={"active": "true"}).json())

    def fill_disk(self, *, with_junk_data: bool = False) -> None:
        super().fill_disk(with_junk_data=with_junk_data)
        if with_junk_data:  # junk is new, so a log cleanup cannot recover it (failed-fix case)
            script = "".join(_write(f"postgresql-old-{i}.log", 5, old=True) for i in (1, 2)) + _write("junk.bin", 25, old=False)
        else:
            script = "".join(_write(f"postgresql-old-{i}.log", 11, old=True) for i in (1, 2, 3)) + _write("rotated.log", 1, old=True)
        _sh(script)
        self._wait_for(lambda: self.query(REAL_METRIC) > 95)

    def break_nginx_config(self) -> None:
        super().break_nginx_config()
        # One step: nginx is PID 1, so stopping it exits the container, and the broken config means it cannot come back.
        # (A docker restart here raced the fix: the alert fired while the restart was still in flight.)
        _docker("exec", "lab-nginx", "sh", "-c", f"echo 'server {{ listen 80; broken' > {NGINX_CONF}; kill -TERM 1")
        self._wait_for(lambda: self.query(NGINX_UP) == 0)

    def _wait_for(self, ok, seconds: float = 10) -> None:
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            try:
                if ok():
                    return
            except (ToolError, httpx.HTTPError, KeyError, ValueError):
                pass
            time.sleep(0.5)

    # ---- tools: real where the lab is real --------------------------------------------------------
    def cleanup_old_logs(self, container: str, path: str, older_than_days: int) -> str:
        if container != "lab-postgres" or path != LOGS:
            return super().cleanup_old_logs(container, path, older_than_days)
        before = self.query(REAL_METRIC)
        _docker("exec", container, "find", path, "-type", "f", "-mtime", f"+{int(older_than_days)}", "-delete")
        return f"deleted files older than {int(older_than_days)}d under {path} in {container} (disk was {before:.0f}%)"

    def restore_config(self, container: str, version: str) -> str:
        if container != "lab-nginx" or version != "last_known_good":
            return super().restore_config(container, version)
        _put_nginx_conf(GOOD_CONF)
        return super().restore_config(container, version) + " (docker cp, then start)"

    def restart_container(self, container: str) -> str:
        if container not in CONTAINERS:
            raise ToolError(f"unknown container {container!r}")
        _docker("restart", container, timeout=60)
        return super().restart_container(container) + " (docker)"

    def snapshot_all(self) -> None:
        super().snapshot_all()
        _sh(f"find {SNAP} -delete 2>/dev/null; cp -a {LOGS} {SNAP}")
        _docker("cp", f"lab-nginx:{NGINX_CONF}", str(NGINX_SNAP))

    def restore_snapshot(self, container: str) -> str:
        out = super().restore_snapshot(container)
        if container == "lab-postgres":
            _sh(f"{_EMPTY_LOGS} && cp -a {SNAP}/. {LOGS}/")
        elif container == "lab-nginx":
            _put_nginx_conf(NGINX_SNAP)
        return out


def make_lab(backend: str, prometheus_url: str) -> SimulatedInfra:
    return DockerLab(prometheus_url) if backend == "docker" else SimulatedInfra()
