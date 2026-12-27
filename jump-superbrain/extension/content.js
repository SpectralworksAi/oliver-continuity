// Content script: claims one job for this host from the local helper,
// runs it in this tab, posts the reply back. Runs only when the panel
// started a run and opened this tab. No credentials touched.
(function () {
  "use strict";
  var HELPER = "http://127.0.0.1:8797";
  var host = location.hostname;
  var tries = 0;
  function claim() {
    fetch(HELPER + "/job?host=" + encodeURIComponent(host))
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (!data.job) {
          if (++tries < 30) setTimeout(claim, 2000);
          return;
        }
        var job = data.job;
        window.OliverJumpCore.runJob(document, window, host, job.packet,
          { timeoutMs: Math.max(10000, (job.timeout - 5) * 1000) },
          function (result) {
            fetch(HELPER + "/result", {
              method: "POST", headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ run_id: job.run_id, seat: job.seat,
                state: result.state, reply: result.reply || "",
                reason: result.reason || "" })
            }).catch(function () {});
          });
      })
      .catch(function () { if (++tries < 30) setTimeout(claim, 2000); });
  }
  setTimeout(claim, 1500);
})();
