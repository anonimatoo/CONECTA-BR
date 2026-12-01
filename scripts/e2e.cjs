const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright')
const {createHmac} = require('node:crypto')
const {execFileSync} = require('node:child_process')
const assert = require('node:assert/strict')
const root = require('node:path').resolve(__dirname, '..')
const origin = process.env.CONECTA_E2E_ORIGIN || 'http://localhost:3000'
const prefix = 'qa' + Date.now().toString(36)
const phrase = 'mensagem privada ' + prefix

function totp(key) {
  const bits = Array.from(key, char => 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567'.indexOf(char).toString(2).padStart(5,'0')).join('')
  const bytes = Buffer.from(bits.match(/.{8}/g).map(chunk => parseInt(chunk,2)))
  const counter = Buffer.alloc(8)
  counter.writeBigUInt64BE(BigInt(Math.floor(Date.now()/30000)))
  const signature = createHmac('sha1', bytes).update(counter).digest()
  return String((signature.readUInt32BE(signature.at(-1)&15)&0x7fffffff) % 1e6).padStart(6,'0')
}

async function create(browser, suffix) {
  const page = await browser.newPage({viewport:{width:suffix==='alpha'?1280:430,height:850}})
  const username = prefix + suffix
  page.on('response', response => {
    if (response.url().includes(origin + '/_matrix') && (response.status() >= 400 || /\/send\//.test(response.url()))) {
      void response.text().then(body=>console.log(suffix, response.status(), new URL(response.url()).pathname, body.slice(0,260))).catch(()=>{})
    }
  })
  page.on('pageerror', err=>console.error(suffix, err.message))
  await page.goto(origin)
  await page.getByRole('button',{name:'Criar conta'}).click()
  await page.getByLabel('Nome de exibição').fill(suffix)
  await page.getByLabel('E-mail').fill(username+'@example.org')
  await page.getByLabel('Usuário',{exact:true}).fill(username)
  await page.getByLabel('Senha',{exact:true}).fill('Conta-testada-senha-longa')
  await page.getByLabel('Confirmar senha').fill('Conta-testada-senha-longa')
  await page.getByRole('checkbox').check()
  await page.getByRole('button',{name:'Criar conta',exact:true}).click()
  const secret = await page.locator('.enroll code').innerText()
  await page.getByLabel('Código do autenticador').fill(totp(secret))
  await page.getByRole('button',{name:'Verificar código'}).click()
  await page.getByRole('heading',{name:'Olá, '+suffix+'.'}).waitFor()
  execFileSync('docker',['compose','exec','-T','database','psql','-U','conecta','-d','conecta','-v','ON_ERROR_STOP=1','-c',
    "UPDATE accounts SET plan='BASIC', paid_until=EXTRACT(EPOCH FROM NOW())::int+3600 WHERE username='"+username+"'"],{cwd:root})
  await page.getByRole('button',{name:'Minha assinatura',exact:true}).click()
  await page.getByRole('button',{name:'Atualizar status'}).click()
  await page.getByText('Ativa',{exact:true}).waitFor()
  await page.getByRole('button',{name:'Conversas',exact:true}).click()
  await page.getByText('Suas conversas e convites aparecerão aqui.').waitFor()
  return {page, username}
}

async function main() {
  if (process.env.CONECTA_E2E_DATABASE !== 'descartavel') throw new Error('Use uma base descartável e defina CONECTA_E2E_DATABASE=descartavel.')
  const browser = await chromium.launch({executablePath:process.env.CONECTA_CHROMIUM})
  try {
    const alpha = await create(browser,'alpha')
    const beta = await create(browser,'beta')
    await alpha.page.getByRole('button',{name:'Nova conversa'}).click()
    await alpha.page.getByRole('textbox',{name:'Nome de usuário'}).fill(beta.username)
    await alpha.page.getByRole('button',{name:'Buscar',exact:true}).click()
    await alpha.page.getByRole('button',{name:new RegExp(beta.username)}).click()
    await beta.page.getByRole('button',{name:/Convite pendente/}).click()
    await beta.page.getByRole('button',{name:'Aceitar convite'}).click()
    await beta.page.getByRole('textbox',{name:'Mensagem'}).waitFor()
    await alpha.page.getByRole('textbox',{name:'Mensagem'}).fill(phrase)
    const ciphertext = alpha.page.waitForRequest(request=>request.url().includes('/send/m.room.encrypted/'))
    await alpha.page.getByRole('button',{name:'Enviar mensagem'}).click()
    const wire = (await ciphertext).postDataJSON()
    assert.equal(wire.algorithm,'m.megolm.v1.aes-sha2')
    assert.ok(wire.ciphertext)
    assert.ok(!JSON.stringify(wire).includes(phrase))
    const request = await ciphertext
    const authorization = await request.headerValue('authorization')
    const crossSession = await beta.page.request.put(request.url(), {
      headers:{origin, authorization}, data:wire,
    })
    assert.equal(crossSession.status(),403)
    const plaintext = await alpha.page.request.put(request.url().replace('m.room.encrypted','m.room.message'), {
      headers:{origin, authorization}, data:{body:phrase,msgtype:'m.text'},
    })
    assert.equal(plaintext.status(),403)
    await beta.page.getByText(phrase,{exact:true}).waitFor()
    console.log('OK: cadastro, TOTP, PostgreSQL, dois navegadores, convite, transmissão Megolm, leitura no destinatário e bloqueio de sessão cruzada e texto aberto.')
  } finally {await browser.close()}
}
main().catch(error=>{console.error(error);process.exitCode=1})
