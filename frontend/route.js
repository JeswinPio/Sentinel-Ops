// Route overview: the lab drawn as a signal-box track diagram. Every lamp is driven by real API data
// (lab readings and incident status changes from app.js); nothing here animates on its own.
(() => {
  const HOSTS = [["lab-postgres", 170], ["lab-webapp", 270], ["lab-nginx", 370]];
  const svg = document.getElementById("route");
  if (!svg) return;
  svg.innerHTML = `
    <line class="r-track" x1="16" y1="56" x2="420" y2="56" />
    <text class="r-plate" x="16" y="40" text-anchor="start">Alerts in</text>
    <rect class="r-lock" x="101" y="44" width="6" height="24" />
    <line class="r-post" x1="80" y1="56" x2="80" y2="30" />
    <rect class="r-head" x="72" y="12" width="16" height="20" rx="8" />
    <circle class="r-lamp" id="r-home" cx="80" cy="22" r="5" />
    <text class="r-plate" x="104" y="88" text-anchor="middle">Contract lock</text>
    ${HOSTS.map(([h, x]) => `
      <polyline class="r-track" points="${x},56 ${x},150 ${x + 40},150" />
      <line class="r-section" data-host="${h}" x1="${x}" y1="110" x2="${x}" y2="150" />
      <text class="r-plate" x="${x}" y="178" text-anchor="middle">${h}</text>`).join("")}
    <line class="r-buffer" x1="420" y1="48" x2="420" y2="64" />`;

  const timers = {};
  const sectionOf = (host) => svg.querySelector(`.r-section[data-host="${host}"]`);
  // A short indication that clears itself; a later event on the same element replaces the earlier one.
  function flash(el, cls, ms) {
    if (!el) return;
    clearTimeout(timers[el.id || el.dataset.host]);
    el.classList.remove("ok", "wait", "bad");
    el.classList.add(cls);
    timers[el.id || el.dataset.host] = setTimeout(() => el.classList.remove(cls), ms);
  }

  window.Route = {
    setLab(bad) { HOSTS.forEach(([h]) => sectionOf(h)?.classList.toggle("down", !!bad[h])); },
    attack() { flash(document.getElementById("r-home"), "bad", 4000); },
    wait(host) { flash(sectionOf(host), "wait", 6000); },
    fixed(host) { flash(sectionOf(host), "ok", 4000); },
  };
})();
