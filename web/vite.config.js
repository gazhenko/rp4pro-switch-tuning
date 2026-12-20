import { defineConfig } from 'vite'
import { project, root } from './scripts/project.js'

const projectId = '\0project'
const day = 86400000
const dailyRun = (10 * 60 + 17) * 60000

export default defineConfig({
  base: './',
  build: {
    rolldownOptions: {
      output: {
        // Keep the WebGL renderer and geometry cacheable across scene edits.
        codeSplitting: {
          groups: [
            { name: 'three-core', test: /three\.core\.js$/ },
            { name: 'three-webgl', test: /three\.module\.js$/ },
          ],
        },
      },
    },
  },
  server: { fs: { allow: [root] } },
  plugins: [
    {
      name: 'rp4-benchmarks',
      resolveId(id) {
        if (id === 'virtual:project') return projectId
      },
      load(id) {
        if (id !== projectId) return
        for (const file of ['README.md', 'STATUS.md', 'RESULTS.md', 'OPTIMIZATIONS.md',
          'configs/OPTIMIZATION_PROFILES.md', 'demos/README.md', 'docs/guides.md']) {
          this.addWatchFile(root + file)
        }
        return 'export default ' + JSON.stringify(project())
      },
      // A long-running local comparison picks up new commits and sample runs
      // even when no Markdown files changed. This only reads the local checkout.
      configureServer(server) {
        let timeout
        function schedule() {
          const delay = (dailyRun - (Date.now() % day) + day) % day || day
          timeout = setTimeout(() => {
            const mod = server.moduleGraph.getModuleById(projectId)
            if (mod) {
              server.moduleGraph.invalidateModule(mod)
              server.ws.send({ type: 'full-reload' })
            }
            schedule()
          }, delay)
          timeout.unref()
        }
        schedule()
        server.httpServer?.once('close', () => clearTimeout(timeout))
      },
    },
  ],
})
