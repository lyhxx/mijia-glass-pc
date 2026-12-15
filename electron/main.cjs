const { app, BrowserWindow, ipcMain, shell, dialog, Menu } = require('electron')
const path = require('node:path')
const fs = require('node:fs')
const net = require('node:net')
const { spawn, spawnSync } = require('node:child_process')

const isDev = Boolean(process.env.VITE_DEV_SERVER_URL)
const DEBUG_PORT = process.env.MIJIA_DEBUG_PORT
if (DEBUG_PORT) app.commandLine.appendSwitch('remote-debugging-port', String(DEBUG_PORT))

let mainWindow = null
let backendProcess = null
let backendServerPid = null
let backendLog = null
let apiBase = ''
let quitting = false

function getFreePort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer()
    server.unref()
    server.on('error', reject)
    server.listen(0, '127.0.0.1', () => {
      const address = server.address()
      const port = typeof address === 'object' && address ? address.port : 0
      server.close(() => resolve(port))
    })
  })
}

function logBackend(line) {
  if (!backendLog) return
  try { backendLog.write(line) } catch {}
}

async function waitForHealth(base, timeoutMs = 45000) {
  const started = Date.now()
  while (Date.now() - started < timeoutMs) {
    if (backendProcess && backendProcess.exitCode !== null) {
      throw new Error('后端服务提前退出（exit code ' + backendProcess.exitCode + '）')
    }
    try {
      const response = await fetch(base + '/api/health', { signal: AbortSignal.timeout(1500) })
      if (response.ok) {
        try {
          const health = await response.json()
          if (health && Number.isInteger(health.pid)) backendServerPid = health.pid
        } catch {}
        return
      }
    } catch {}
    await new Promise((resolve) => setTimeout(resolve, 250))
  }
  throw new Error('等待后端服务超时')
}

function resolveBackendCommand(port, dataDir) {
  const projectRoot = path.join(__dirname, '..')
  if (app.isPackaged) {
    const exe = path.join(process.resourcesPath, 'backend', 'mijia-server.exe')
    return { command: exe, args: ['--port', String(port), '--data-dir', dataDir], cwd: path.dirname(exe), needsShell: false }
  }
  const python = path.join(projectRoot, 'server', '.venv', 'Scripts', 'python.exe')
  const entry = path.join(projectRoot, 'server', 'run.py')
  if (!fs.existsSync(python)) throw new Error('未找到 Python 环境，请先运行 npm run setup:server')
  if (!fs.existsSync(entry)) throw new Error('未找到后端入口 server/run.py')
  return { command: python, args: [entry, '--port', String(port), '--data-dir', dataDir], cwd: projectRoot, needsShell: false }
}

async function startBackend() {
  const port = await getFreePort()
  const dataDir = process.env.MIJIA_GLASS_DATA_DIR || path.join(app.getPath('userData'), 'data')
  const logsDir = path.join(app.getPath('userData'), 'logs')
  fs.mkdirSync(dataDir, { recursive: true })
  fs.mkdirSync(logsDir, { recursive: true })
  backendLog = fs.createWriteStream(path.join(logsDir, 'backend.log'), { flags: 'a' })
  logBackend('\n[' + new Date().toISOString() + '] starting backend\n')

  const { command, args, cwd } = resolveBackendCommand(port, dataDir)
  backendProcess = spawn(command, args, {
    cwd,
    env: { ...process.env, PYTHONIOENCODING: 'utf-8', PYTHONUTF8: '1', MIJIA_GLASS_DATA_DIR: dataDir, MIJIA_GLASS_VERSION: app.getVersion() },
    windowsHide: true,
    stdio: ['ignore', 'pipe', 'pipe'],
  })
  backendProcess.stdout.on('data', (chunk) => logBackend(chunk.toString()))
  backendProcess.stderr.on('data', (chunk) => logBackend(chunk.toString()))
  backendProcess.on('exit', (code, signal) => {
    logBackend('\n[' + new Date().toISOString() + '] backend exited code=' + code + ' signal=' + signal + '\n')
    if (!quitting && mainWindow && !mainWindow.isDestroyed()) {
      mainWindow.webContents.send('backend:stopped', { code, signal })
    }
  })
  const base = 'http://127.0.0.1:' + port
  await waitForHealth(base, app.isPackaged ? 60000 : 30000)
  apiBase = base
}

function stopBackend() {
  quitting = true
  // PyInstaller one-file backends can be a launcher process plus the real uvicorn child,
  // and the venv python.exe on Windows is also a launcher. Kill both the health-reported
  // server PID and the spawned process tree synchronously, so closing the window cannot
  // leave a backend orphaned on a slow exit.
  const pids = [...new Set([backendServerPid, backendProcess && backendProcess.pid].filter(Boolean).map(Number))]
  for (const pid of pids) {
    try {
      if (process.platform === 'win32') {
        spawnSync('taskkill', ['/pid', String(pid), '/T', '/F'], { windowsHide: true, stdio: 'ignore', timeout: 5000 })
      } else {
        try { process.kill(pid, 'SIGTERM') } catch {}
      }
    } catch {}
  }
  backendProcess = null
  backendServerPid = null
}

function createWindow() {
  const iconPath = path.join(__dirname, '..', 'build', 'icon.png')
  mainWindow = new BrowserWindow({
    width: 1480,
    height: 940,
    minWidth: 1160,
    minHeight: 760,
    show: false,
    frame: false,
    backgroundColor: '#efeae1',
    title: '米家桌面 · 流光',
    icon: fs.existsSync(iconPath) ? iconPath : undefined,
    webPreferences: {
      preload: path.join(__dirname, 'preload.cjs'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      spellcheck: false,
      backgroundThrottling: false,
      additionalArguments: ['--mijia-api-base=' + apiBase],
    },
  })
  Menu.setApplicationMenu(null)
  mainWindow.once('ready-to-show', () => {
    mainWindow.show()
    if (isDev && process.env.MIJIA_OPEN_DEVTOOLS === '1') mainWindow.webContents.openDevTools({ mode: 'detach' })
  })
  const emitMaximized = () => {
    if (mainWindow && !mainWindow.isDestroyed()) mainWindow.webContents.send('window:maximized', mainWindow.isMaximized())
  }
  mainWindow.on('maximize', emitMaximized)
  mainWindow.on('unmaximize', emitMaximized)
  mainWindow.on('enter-full-screen', emitMaximized)
  mainWindow.on('leave-full-screen', emitMaximized)
  mainWindow.on('closed', () => { mainWindow = null })

  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    try {
      const parsed = new URL(url)
      if (parsed.protocol === 'https:' || parsed.protocol === 'http:') shell.openExternal(url)
    } catch {}
    return { action: 'deny' }
  })
  mainWindow.webContents.on('will-navigate', (event, url) => {
    const devUrl = process.env.VITE_DEV_SERVER_URL
    if (devUrl && url.startsWith(devUrl)) return
    if (!devUrl && url.startsWith('file://')) return
    event.preventDefault()
    try {
      const parsed = new URL(url)
      if (parsed.protocol === 'https:' || parsed.protocol === 'http:') shell.openExternal(url)
    } catch {}
  })

  if (isDev) {
    mainWindow.loadURL(process.env.VITE_DEV_SERVER_URL)
  } else {
    mainWindow.loadFile(path.join(__dirname, '..', 'dist', 'index.html'))
  }
}

function registerIpc() {
  ipcMain.handle('window:minimize', () => { mainWindow?.minimize() })
  ipcMain.handle('window:toggleMaximize', () => {
    if (!mainWindow) return false
    if (mainWindow.isMaximized()) mainWindow.unmaximize()
    else mainWindow.maximize()
    return mainWindow.isMaximized()
  })
  ipcMain.handle('window:close', () => { mainWindow?.close() })
  ipcMain.handle('window:isMaximized', () => Boolean(mainWindow?.isMaximized()))
  ipcMain.handle('app:getInfo', () => ({
    version: app.getVersion(),
    isPackaged: app.isPackaged,
    platform: process.platform,
    electron: process.versions.electron,
    userData: app.getPath('userData'),
  }))
  ipcMain.handle('app:getAutoLaunch', () => {
    try { return app.getLoginItemSettings().openAtLogin } catch { return false }
  })
  ipcMain.handle('app:setAutoLaunch', (_event, enabled) => {
    try {
      app.setLoginItemSettings({ openAtLogin: Boolean(enabled), path: process.execPath, args: [] })
      return app.getLoginItemSettings().openAtLogin
    } catch { return false }
  })
  ipcMain.handle('app:openExternal', (_event, url) => {
    try {
      const parsed = new URL(String(url))
      if (parsed.protocol === 'https:' || parsed.protocol === 'http:') return shell.openExternal(parsed.toString())
    } catch {}
    return false
  })
}

const gotLock = app.requestSingleInstanceLock()
if (!gotLock) {
  app.quit()
} else {
  app.on('second-instance', () => {
    if (mainWindow) {
      if (mainWindow.isMinimized()) mainWindow.restore()
      mainWindow.show()
      mainWindow.focus()
    }
  })

  app.whenReady().then(async () => {
    app.setAppUserModelId('com.mijiaglass.desktop')
    registerIpc()
    try {
      await startBackend()
      createWindow()
    } catch (error) {
      console.error(error)
      dialog.showErrorBox('米家桌面无法启动', String(error && error.message ? error.message : error) + '\n\n请检查 server 环境或日志。')
      stopBackend()
      app.quit()
    }
  })

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0 && apiBase) createWindow()
  })
  app.on('window-all-closed', () => {
    if (process.platform !== 'darwin') app.quit()
  })
  app.on('before-quit', () => { quitting = true; stopBackend() })
  app.on('will-quit', () => { stopBackend() })
}
