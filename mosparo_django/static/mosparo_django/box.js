"use strict"
;(() => {
  // Every rendered mosparo field includes this script. Each run initializes
  // the boxes which aren't initialized yet, which also covers boxes inserted
  // later (e.g. with htmx).
  const frontends = window.mosparoDjangoFrontends || new Map()
  window.mosparoDjangoFrontends = frontends

  function loadFrontend(host) {
    if (typeof mosparo !== "undefined") {
      return Promise.resolve()
    }
    let frontend = frontends.get(host)
    if (!frontend) {
      frontend = new Promise((resolve, reject) => {
        const script = document.createElement("script")
        script.src = `${host}/build/mosparo-frontend.js`
        script.addEventListener("load", resolve)
        script.addEventListener("error", reject)
        document.head.append(script)
      })
      frontends.set(host, frontend)
    }
    return frontend
  }

  function showLoadError(box) {
    box.classList.add("mosparo__load-error")
    box.setAttribute("role", "alert")
    box.textContent = box.dataset.mosparoLoadError
  }

  function init() {
    for (const box of document.querySelectorAll(
      "[data-mosparo-uuid]:not([data-mosparo-initialized])",
    )) {
      box.dataset.mosparoInitialized = ""
      const { mosparoHost, mosparoUuid, mosparoPublicKey } = box.dataset
      loadFrontend(mosparoHost).then(
        () => {
          new mosparo(box.id, mosparoHost, mosparoUuid, mosparoPublicKey, {
            loadCssResource: true,
            // Browsers don't submit disabled fields, so the backend can't
            // send them to mosparo either.
            inputFieldSelector: "[name]:not(.mosparo__ignored-field):not(:disabled)",
          })
        },
        () => showLoadError(box),
      )
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init)
  } else {
    init()
  }
})()
