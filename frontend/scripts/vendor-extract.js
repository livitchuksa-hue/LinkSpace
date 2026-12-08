/**
 * Распаковка vendor-архивов, лежащих в репозитории.
 *
 * На машинах без интернета (колледж) скачивание JDK и бинарника
 * Electron невозможно. Поэтому в репозиторий закоммичены zip-части
 * (<100 МБ на файл — ограничение GitHub):
 *   vendor/jdk/part-*.zip            -> <repo>/jdk/
 *   frontend/vendor/electron/*.zip   -> frontend/node_modules/electron/
 *
 * Распаковка выполняется один раз при первом запуске; результат
 * (jdk/, node_modules/) находится в .gitignore и повторно не проверяется
 * архивами — сначала всегда проверяется, есть ли уже распакованная версия.
 */
const fs = require('fs');
const path = require('path');
const { spawnSync } = require('child_process');

const FRONTEND_DIR = path.join(__dirname, '..');
const REPO_ROOT = path.join(FRONTEND_DIR, '..');

function listZipParts(dir) {
  try {
    return fs.readdirSync(dir)
      .filter((name) => /^part-\d+\.zip$/i.test(name))
      .sort()
      .map((name) => path.join(dir, name));
  } catch {
    return [];
  }
}

function extractOneZip(zipPath, destDir) {
  fs.mkdirSync(destDir, { recursive: true });

  // 1) tar.exe из System32 (bsdtar, умеет zip) — самый быстрый вариант
  const systemTar = path.join(process.env.SystemRoot || 'C:\\Windows', 'System32', 'tar.exe');
  const tarCandidates = [systemTar, 'tar.exe', 'tar'];
  for (const tar of tarCandidates) {
    const result = spawnSync(tar, ['-xf', zipPath, '-C', destDir], {
      stdio: 'pipe',
      windowsHide: true,
    });
    if (!result.error && result.status === 0) return true;
  }

  // 2) PowerShell Expand-Archive — есть на любой Windows
  const escapedZip = zipPath.replace(/'/g, "''");
  const escapedDest = destDir.replace(/'/g, "''");
  const result = spawnSync('powershell.exe', [
    '-NoProfile', '-NonInteractive', '-Command',
    `Expand-Archive -LiteralPath '${escapedZip}' -DestinationPath '${escapedDest}' -Force`,
  ], { stdio: 'pipe', windowsHide: true });

  if (result.error || result.status !== 0) {
    const detail = result.stderr ? result.stderr.toString().slice(0, 300) : String(result.error || 'unknown');
    throw new Error(`Не удалось распаковать ${zipPath}: ${detail}`);
  }
  return true;
}

function extractParts(zipPaths, destDir, label) {
  for (const zip of zipPaths) {
    console.log(`[vendor] распаковка ${label}: ${path.basename(zip)}`);
    extractOneZip(zip, destDir);
  }
}

/**
 * Распаковывает vendor-части Electron в node_modules/electron/.
 * Возвращает true, если dist оказался на месте.
 */
function ensureElectronVendor() {
  const distDir = path.join(FRONTEND_DIR, 'node_modules', 'electron', 'dist');
  try {
    if (fs.existsSync(distDir) && fs.readdirSync(distDir).length > 0) return true;
  } catch { /* dist нет — идём распаковывать */ }

  const parts = listZipParts(path.join(FRONTEND_DIR, 'vendor', 'electron'));
  if (parts.length === 0) return false;

  console.log(`[vendor] бинарник Electron не найден — распаковываю ${parts.length} частей из vendor/`);
  extractParts(parts, path.join(FRONTEND_DIR, 'node_modules', 'electron'), 'electron');
  return fs.existsSync(distDir) && fs.readdirSync(distDir).length > 0;
}

/**
 * Распаковывает vendor-части JDK в <repo>/jdk/.
 * Возвращает true, если распаковка выполнялась (или JDK уже был).
 */
function ensureJdkVendor() {
  const jdkDir = path.join(REPO_ROOT, 'jdk');
  const javaBin = path.join(jdkDir, 'bin', process.platform === 'win32' ? 'java.exe' : 'java');
  if (fs.existsSync(javaBin)) return true;

  const parts = listZipParts(path.join(REPO_ROOT, 'vendor', 'jdk'));
  if (parts.length === 0) return false;

  console.log(`[vendor] портативный JDK не найден — распаковываю ${parts.length} частей из vendor/jdk (займёт ~1-2 минуты)`);
  extractParts(parts, jdkDir, 'jdk');
  return fs.existsSync(javaBin);
}

module.exports = { ensureElectronVendor, ensureJdkVendor };
