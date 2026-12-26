/* Runs before the page draws: light or dark, and the visitor's time zone.
   Times are written by the server from the mx_tz cookie; the first visit sets
   it and loads the page once more when the zone differs from the one used. */
{
  const root = document.documentElement;
  const cookie = name => decodeURIComponent(document.cookie.match("(?:^|; )" + name + "=([^;]*)")?.[1] || "");
  // Storage or the zone can be blocked: the site's own mode and zone stay.
  const quietly = work => { try { work(); } catch { /* see above */ } };

  // What a visitor chose counts only while the site lets them choose.
  const useTheme = () => {
    const saved = "mxFixed" in root.dataset ? "" : localStorage.getItem("fe-theme");
    const dark = root.dataset.mxMode === "system" && matchMedia("(prefers-color-scheme: dark)").matches;
    if (["dark", "light"].includes(saved)) root.dataset.theme = saved;
    else if (dark) root.dataset.theme = "dark";
  };

  window.mxSetZone = (zone, chosen) => {
    const tail = "; path=/; max-age=31536000; samesite=lax";
    document.cookie = "mx_tz=" + encodeURIComponent(zone) + tail;
    if (chosen) document.cookie = "mx_tz_own=1" + tail;
  };
  const useZone = () => {
    const zone = Intl.DateTimeFormat().resolvedOptions().timeZone;
    if (!zone || window.HW_BUILDER || cookie("mx_tz_own") || cookie("mx_tz") === zone) return;
    window.mxSetZone(zone);
    // Only when the cookie took, or a browser that refuses them would loop.
    if (cookie("mx_tz") === zone && window === window.top) location.reload();
  };

  root.classList.add("mx-has-js");
  quietly(useTheme);
  quietly(useZone);
}
