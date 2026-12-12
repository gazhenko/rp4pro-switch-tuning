// A soft, sparse arpeggio. Create the audio context only on an explicit click.
export function soundtrack(toggle, dialog) {
  let audio,
    enabled = false,
    next = 0,
    beat = 0,
    timer
  const chords = [
    [50, 57, 62, 65, 69],
    [46, 53, 60, 62, 65],
    [48, 55, 60, 64, 67],
    [45, 52, 59, 60, 64],
  ]
  const melody = [1, 3, 2, 4, 1, 2, 3, 2, 1, 3, 2, 3, 4, 2, 3, 1]
  function note(pitch, at, volume, length, type) {
    const osc = audio.createOscillator(),
      gain = audio.createGain()
    osc.frequency.value = 440 * 2 ** ((pitch - 69) / 12)
    osc.type = type
    gain.gain.setValueAtTime(0.0001, at)
    gain.gain.exponentialRampToValueAtTime(volume, at + 0.05)
    gain.gain.exponentialRampToValueAtTime(0.0001, at + length)
    osc.connect(gain).connect(audio.destination)
    osc.start(at)
    osc.stop(at + length)
  }
  function sequence() {
    next = Math.max(next, audio.currentTime)
    while (next < audio.currentTime + 0.25) {
      const chord = chords[Math.floor(beat / 8) % 4]
      if (beat % 4 === 0) note(chord[0] - 12, next, 0.075, 3, 'sine')
      note(chord[melody[beat % 16]] + 12, next, 0.027, 1.8, 'triangle')
      if (beat % 3 === 0) note(chord[2], next, 0.025, 2.6, 'sine')
      next += 0.39
      beat++
    }
  }
  function update() {
    clearInterval(timer)
    if (!audio) return
    if (enabled && !dialog.open && !document.hidden) {
      audio.resume()
      sequence()
      timer = setInterval(sequence, 130)
    } else audio.suspend()
  }
  toggle.onclick = () => {
    audio ??= new AudioContext()
    enabled = !enabled
    toggle.setAttribute('aria-pressed', String(enabled))
    toggle.title = enabled ? 'Turn sound off' : 'Turn sound on'
    toggle.querySelector('use').setAttribute('href', enabled ? '#loud' : '#mute')
    update()
  }
  document.addEventListener('visibilitychange', update)
  new MutationObserver(update).observe(dialog, { attributes: true, attributeFilter: ['open'] })
}
