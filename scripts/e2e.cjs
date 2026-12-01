const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright')
const {createHmac} = require('node:crypto')
const {execFileSync} = require('node:child_process')
const assert = require('node:assert/strict')
const root = require('node:path').resolve(__dirname, '..')
const origin = process.env.CONECTA_E2E_ORIGIN || 'http://localhost:3000'
const database = process.env.CONECTA_E2E_DATABASE_NAME || 'conecta'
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
  const secret = await page.locator('.enroll code').innerText({timeout:15000}).catch(async error=>{
    const alert=await page.getByRole('alert').allTextContents()
    throw new Error(alert.join(' ') || error.message)
  })
  await page.getByLabel('Código do autenticador').fill(totp(secret))
  await page.getByRole('button',{name:'Verificar código'}).click()
  await page.getByRole('heading',{name:'Olá, '+suffix+'.'}).waitFor()
  execFileSync('docker',['compose','exec','-T','database','psql','-U','conecta','-d',database,'-v','ON_ERROR_STOP=1','-c',
    "UPDATE accounts SET plan='BASIC', paid_until=EXTRACT(EPOCH FROM NOW())::int+3600 WHERE username='"+username+"'"],{cwd:root})
  await page.getByRole('button',{name:'Minha assinatura',exact:true}).click()
  await page.getByRole('button',{name:'Atualizar status'}).click()
  await page.getByText('Ativa',{exact:true}).waitFor()
  await page.getByRole('button',{name:'Conversas',exact:true}).click()
  await page.getByText('Suas conversas e convites aparecerão aqui.').waitFor()
  return {page, username, secret}
}

async function extended(alpha, beta) {
  const data = Buffer.from('conteúdo de teste cifrado no navegador')
  const uploading = alpha.page.waitForRequest(request=>request.url().includes('/api/attachments/')&&request.method()==='PUT')
  await alpha.page.locator('input[type=file]').setInputFiles({name:'teste-conecta.txt',mimeType:'text/plain',buffer:data})
  const sent = await uploading
  assert.ok(!sent.postDataBuffer().equals(data))
  await beta.page.getByRole('button',{name:'Baixar anexo'}).waitFor()
  const getting = beta.page.waitForEvent('download')
  await beta.page.getByRole('button',{name:'Baixar anexo'}).click()
  const chunks = []
  for await (const chunk of await (await getting).createReadStream()) chunks.push(chunk)
  assert.deepEqual(Buffer.concat(chunks), data)

  const directDenied = await alpha.page.request.post(origin+'/api/groups',{headers:{origin},data:{name:'Limite Basic'}})
  assert.equal(directDenied.status(),403)
  execFileSync('docker',['compose','exec','-T','database','psql','-U','conecta','-d',database,'-v','ON_ERROR_STOP=1','-c',
    "UPDATE accounts SET plan='PREMIUM' WHERE username='"+alpha.username+"'"],{cwd:root})
  await alpha.page.getByRole('button',{name:'Minha assinatura',exact:true}).click()
  await alpha.page.getByRole('button',{name:'Atualizar status'}).click()
  await alpha.page.getByRole('heading',{name:'Conecta PREMIUM'}).waitFor()
  await alpha.page.getByRole('button',{name:'Conversas',exact:true}).click()
  await alpha.page.getByRole('button',{name:'Grupos privados',exact:true}).click()
  await alpha.page.getByLabel('Nome do grupo').fill('Grupo de teste')
  await alpha.page.getByLabel('Descrição').fill('Convites vinculados à conta')
  await alpha.page.getByRole('button',{name:'Criar grupo',exact:true}).click()
  await alpha.page.getByRole('button',{name:'Participantes',exact:true}).click()
  const overflow = await alpha.page.request.post(origin+'/api/groups',{headers:{origin},data:{name:'Segundo grupo'}})
  assert.equal(overflow.status(),403)
  await alpha.page.getByLabel('Usuário convidado').fill(beta.username)
  await alpha.page.getByRole('button',{name:'Gerar convite'}).click()
  const invitation = await alpha.page.locator('.secret-output').innerText()
  const stolen = await alpha.page.request.post(origin+'/api/groups/accept',{headers:{origin},data:{invitation,code:totp(alpha.secret)}})
  assert.equal(stolen.status(),404)
  await beta.page.getByRole('button',{name:'Grupos privados',exact:true}).click()
  await beta.page.getByLabel('Código de convite').fill(invitation)
  await beta.page.getByLabel('Código do autenticador').fill(totp(beta.secret))
  await beta.page.getByRole('button',{name:'Entrar com convite'}).click()
  const error=beta.page.getByText('Aguarde o próximo código do seu autenticador.',{exact:true})
  const state=await Promise.race([error.waitFor({timeout:10000}).then(()=>'retry'),beta.page.getByText('Preparando conversa',{exact:true}).waitFor({timeout:10000}).then(()=>'ok'),beta.page.getByRole('heading',{name:'Grupo de teste',exact:true}).waitFor({timeout:10000}).then(()=>'ok')])
  if (state==='retry') {
    await new Promise(resolve=>setTimeout(resolve,31000-(Date.now()%30000)))
    await beta.page.getByLabel('Código do autenticador').fill(totp(beta.secret))
    await beta.page.getByRole('button',{name:'Entrar com convite'}).click()
  }
  await beta.page.getByRole('heading',{name:'Grupo de teste',exact:true}).waitFor()
  const replay = await beta.page.request.post(origin+'/api/groups/accept',{headers:{origin},data:{invitation,code:totp(beta.secret)}})
  assert.equal(replay.status(),404)
  await alpha.page.getByRole('button',{name:'Abrir',exact:true}).click()
  await alpha.page.getByRole('heading',{name:'Grupo de teste',exact:true}).waitFor()
  const temporary='texto temporário '+prefix
  await alpha.page.getByLabel('Ocultar mensagem após').selectOption('10')
  await alpha.page.getByRole('textbox',{name:'Mensagem'}).fill(temporary)
  await alpha.page.getByRole('button',{name:'Enviar mensagem'}).click()
  await beta.page.getByText(temporary,{exact:true}).waitFor()
  await beta.page.getByText(temporary,{exact:true}).waitFor({state:'hidden',timeout:15000})
  const tabletContext=await alpha.page.context().browser().newContext({
    viewport:{width:768,height:1024},
    storageState:await alpha.page.context().storageState(),
  })
  const tablet=await tabletContext.newPage()
  await tablet.goto(origin)
  await tablet.getByRole('button',{name:'Conversas',exact:true}).waitFor()
  assert.ok(await tablet.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth))
  await tabletContext.close()
  console.log('OK: anexos cifrados, limites Basic/Premium, convite vinculado, temporizador e viewport tablet.')
  if (process.env.CONECTA_E2E_OWNER === '1') await ownerAndCommunity(alpha,beta)
}

async function ownerAndCommunity(alpha,beta) {
  const denied=await beta.page.request.get(origin+'/api/owner')
  assert.equal(denied.status(),403)
  execFileSync('docker',['compose','exec','-T','database','psql','-U','conecta','-d',database,'-v','ON_ERROR_STOP=1','-c',
    "INSERT INTO platform_owner (id,username) VALUES (1,'"+alpha.username+"')"],{cwd:root})
  await alpha.page.getByRole('button',{name:'Minha assinatura',exact:true}).click()
  await alpha.page.getByRole('button',{name:'Atualizar status'}).click()
  await alpha.page.getByRole('button',{name:'Administração',exact:true}).click()
  await alpha.page.getByRole('heading',{name:'Painel do proprietário',exact:true}).waitFor()
  await alpha.page.getByText('Comunidade principal',{exact:true}).click()
  await alpha.page.getByLabel('Código do autenticador da comunidade').fill(totp(alpha.secret))
  await alpha.page.getByRole('button',{name:'Abrir comunidade',exact:true}).click()
  await alpha.page.getByText('Comunidade disponível para assinantes.',{exact:true}).waitFor()
  for (const attendee of [alpha,beta]) {
    if (attendee===alpha) await attendee.page.getByRole('button',{name:'Conversas',exact:true}).click()
    await attendee.page.getByRole('button',{name:'Comunidade',exact:true}).click()
    await attendee.page.getByRole('heading',{name:'Comunidade Conecta BR',exact:true}).waitFor()
  }
  const text='mensagem comunitária '+prefix
  await alpha.page.getByRole('textbox',{name:'Mensagem'}).fill(text)
  await alpha.page.getByRole('button',{name:'Enviar mensagem'}).click()
  await beta.page.getByText(text,{exact:true}).waitFor()
  console.log('OK: painel do proprietário, rejeição de conta comum e conversa cifrada na comunidade.')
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
    if (process.env.CONECTA_E2E_EXTENDED === '1') await extended(alpha, beta)
    console.log('OK: cadastro, TOTP, PostgreSQL, dois navegadores, convite, transmissão Megolm, leitura no destinatário e bloqueio de sessão cruzada e texto aberto.')
  } finally {await browser.close()}
}
main().catch(error=>{console.error(error);process.exitCode=1})
