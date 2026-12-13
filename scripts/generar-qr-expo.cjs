// Usa el mismo generador de códigos QR que Expo y la URL obtenida de su sesión activa.
const path = require('node:path');
const fs = require('node:fs');
const root = path.resolve(__dirname, '..', 'frontend');
const {toQR} = require(require.resolve('toqr', {paths: [path.join(root, 'node_modules/expo/node_modules/@expo/cli')]}));
const {PNG} = require(require.resolve('pngjs', {paths: [root]}));
const [url, output] = process.argv.slice(2);
if (!url || !url.startsWith('exp://') || !output) throw new Error('Se requiere la URL de Expo y la ruta de salida');
const modules = toQR(url), side = Math.sqrt(modules.length), scale = 8, quiet = 4;
const image = new PNG({width:(side+quiet*2)*scale,height:(side+quiet*2)*scale});
for (let y=0; y<image.height; y++) for (let x=0; x<image.width; x++) {
  const mx=Math.floor(x/scale)-quiet, my=Math.floor(y/scale)-quiet;
  const dark=mx>=0 && my>=0 && mx<side && my<side && modules[my*side+mx];
  const offset=(y*image.width+x)*4, color=dark?0:255;
  image.data[offset]=image.data[offset+1]=image.data[offset+2]=color;
  image.data[offset+3]=255;
}
fs.writeFileSync(output, PNG.sync.write(image));
