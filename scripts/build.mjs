// Assemble la page web dans dist/ : app, bibliothèques, et sons du dossier sons/.
// dist/ sert à la fois de site pour les invités et de contenu embarqué dans l'APK.
import { cpSync, mkdirSync, readdirSync, rmSync, writeFileSync, copyFileSync } from 'node:fs';
import { join, extname, basename, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const dist = join(root, 'dist');
const AUDIO = new Set(['.mp3', '.wav', '.ogg', '.m4a', '.aac', '.flac', '.opus', '.webm']);

rmSync(dist, { recursive: true, force: true });
mkdirSync(join(dist, 'vendor'), { recursive: true });
mkdirSync(join(dist, 'sons'), { recursive: true });

cpSync(join(root, 'web', 'index.html'), join(dist, 'index.html'));
copyFileSync(join(root, 'node_modules/mqtt/dist/mqtt.min.js'), join(dist, 'vendor/mqtt.min.js'));
copyFileSync(join(root, 'node_modules/qrcode-generator/qrcode.js'), join(dist, 'vendor/qrcode.js'));

// Sons : nom de fichier simplifié pour l'adresse, nom d'origine pour l'affichage.
const used = new Set();
const index = [];
for (const f of readdirSync(join(root, 'sons')).sort((a, b) => a.localeCompare(b, 'fr', { numeric: true }))) {
  const ext = extname(f).toLowerCase();
  if (!AUDIO.has(ext)) continue;
  const label = basename(f, extname(f)).replace(/^\d+[\s._-]+/, '').replace(/[_-]+/g, ' ').trim().replace(/^./, c => c.toUpperCase()) || 'Son';
  let slug = basename(f, extname(f)).normalize('NFD').replace(/[\u0300-\u036f]/g, '')
    .toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'son';
  while (used.has(slug + ext)) slug += '-2';
  used.add(slug + ext);
  copyFileSync(join(root, 'sons', f), join(dist, 'sons', slug + ext));
  index.push({ file: slug + ext, name: label });
}
writeFileSync(join(dist, 'sons/index.json'), JSON.stringify(index));

// Adresse de la version web, utilisée par l'APK pour le lien et le QR code d'invitation.
const repo = process.env.GITHUB_REPOSITORY || '';
const [owner, name] = repo.split('/');
const remoteUrl = process.env.SOUNDBOX_URL || (owner ? `https://${owner.toLowerCase()}.github.io/${name}/` : '');
writeFileSync(join(dist, 'config.js'),
  `window.PP_CONFIG = ${JSON.stringify({ remoteUrl, version: process.env.SOUNDBOX_VERSION || 'dev' })};\n`);

console.log(`dist/ prêt : ${index.length} son(s) de bibliothèque, lien invités = ${remoteUrl || '(aucun)'}`);
