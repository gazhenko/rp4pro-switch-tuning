// Keep the in-model display and the enlarged player on separate media elements.
// Only one plays at a time, and the next recording is loaded on demand.
export function playlist(games, dialog, reduced, repaint) {
  const video = document.querySelector('#gameplay')
  const device = document.querySelector('#device')
  const toggle = document.querySelector('#transport')
  const name = document.querySelector('#playing')
  const icon = toggle.querySelector('use')
  let index = 0,
    visible = false,
    wantsPlay = !reduced.matches,
    errors = 0

  function describe() {
    icon.setAttribute('href', wantsPlay ? '#pause' : '#play')
    toggle.setAttribute('aria-label', (wantsPlay ? 'Pause' : 'Play') + ' gameplay')
    device.setAttribute('aria-label', 'Retroid Pocket 4 Pro showing ' + games[index].name)
    name.textContent = games[index].name
    name.title = 'Watch ' + games[index].name
    repaint()
  }
  async function sync() {
    if (!visible || document.hidden || dialog.open || !wantsPlay) {
      video.pause()
      return
    }
    try {
      await video.play()
    } catch (error) {
      if (error.name === 'NotAllowedError') {
        wantsPlay = false
        describe()
      }
    }
  }
  function select(i) {
    index = (i + games.length) % games.length
    video.poster = games[index].poster
    video.src = games[index].url
    describe()
    sync()
  }
  function flip() {
    wantsPlay = !wantsPlay
    describe()
    sync()
  }
  video.muted = true
  video.addEventListener('ended', () => select(index + 1))
  video.addEventListener('error', () => {
    if (++errors < games.length && wantsPlay) select(index + 1)
    else {
      wantsPlay = false
      describe()
    }
  })
  video.addEventListener('loadeddata', () => {
    errors = 0
    repaint()
  })
  video.addEventListener('playing', repaint)
  video.addEventListener('pause', repaint)
  document.addEventListener('visibilitychange', sync)
  new MutationObserver(sync).observe(dialog, { attributes: true, attributeFilter: ['open'] })
  reduced.addEventListener('change', (event) => {
    wantsPlay = !event.matches
    describe()
    sync()
  })
  toggle.onclick = flip
  document.querySelector('#skip').onclick = () => select(index + 1)
  select(0)
  return {
    video,
    current: () => games[index],
    show(isVisible) {
      visible = isVisible
      sync()
    },
    toggle: flip,
    advance(step) {
      select(index + step)
    },
  }
}
