/* Video: the "lightweight" load method shows the video's cover and a play button; pressing it
   loads the player there and starts it (Breakdance uses lite-youtube and lite-vimeo for this). */
(function () {
  function play(lite) {
    if (lite.classList.contains("is-playing")) return;
    var frame = document.createElement("iframe");
    frame.src = lite.getAttribute("data-hw-video-src");
    frame.title = lite.getAttribute("data-hw-video-title") || "Video";
    frame.setAttribute("allow", "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; fullscreen");
    frame.setAttribute("frameborder", "0");
    frame.allowFullscreen = true;
    lite.appendChild(frame);
    lite.classList.add("is-playing");
    frame.focus();
  }

  HW.component(".hw-video__lite", function (lite) {
    lite.addEventListener("click", function () {
      if (HW.builder) return;
      play(lite);
    });
  });
})();
