const fs = require('node:fs'),
  net = require('node:net'),
  tls = require('node:tls');
const i = Number(process.argv[2]);
const read = (ext) => fs.readFileSync(__dirname + '/../.local/tls.' + ext);
tls
  .createServer({ key: read('key'), cert: read('crt') }, (client) => {
    const upstream = net.connect(4200 + i, '127.0.0.1');
    client.on('error', () => upstream.destroy());
    upstream.on('error', () => client.destroy());
    client.pipe(upstream).pipe(client);
  })
  .listen(4100 + i, '127.0.0.1');
