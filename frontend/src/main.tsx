import {useEffect, useRef, useState, type FormEvent, type ReactNode} from 'react'
import {createRoot} from 'react-dom/client'
import {Activity, Check, ChevronRight, CircleHelp, CreditCard, Fingerprint, House, LockKeyhole, LogOut, MessageCircle, Palette, RefreshCw, Shield, ShieldCheck, UserRound} from 'lucide-react'
import {api, message, type Account} from './api'
import {Chat} from './chat'
import {OwnerPanel} from './owner'
import {registerSW} from 'virtual:pwa-register'
import './style.css'

type Mode = 'login'|'register'|'enroll'|'otp'
type Page = 'inicio'|'conversas'|'assinatura'|'pagamentos'|'perfil'|'seguranca'|'suporte'|'owner'
type Payment = {plan:string; amount:number; status:string; created:number}
const nav = [
  {id:'inicio', title:'Visão geral', icon:House},
  {id:'conversas', title:'Conversas', icon:MessageCircle},
  {id:'assinatura', title:'Minha assinatura', icon:CreditCard},
  {id:'pagamentos', title:'Pagamentos', icon:Activity},
  {id:'perfil', title:'Meu perfil', icon:UserRound},
  {id:'seguranca', title:'Segurança', icon:Shield},
  {id:'suporte', title:'Ajuda', icon:CircleHelp},
  {id:'owner', title:'Administração', icon:ShieldCheck}
] as const

const currency = (amount:number) => new Intl.NumberFormat('pt-BR',{style:'currency',currency:'BRL'}).format(amount/100)
const date = (epoch:number) => new Intl.DateTimeFormat('pt-BR',{dateStyle:'medium'}).format(epoch*1000)
const planFeatures:Record<string,string[]> = {
  BASIC:['Conversas particulares','Autenticação em dois fatores'],
  PREMIUM:['Conversas particulares','Um grupo privado'],
  ELITE:['Conversas particulares','Até três grupos privados']
}

function Brand() {return <div className="brand">{__LOGO_AVAILABLE__?<img className="brand-logo" src="/icon-192.png" alt=""/>:<span className="brand-icon"><Shield size={23}/><LockKeyhole size={11}/></span>}<span>CONECTA<span>BR</span></span></div>}

function Auth({onLogin}:{onLogin:(account:Account)=>void}) {
  const [mode,setMode]=useState<Mode>('login')
  const [otp,setOtp]=useState<{secret:string;qr:string}>()
  const [error,setError]=useState('')
  const [busy,setBusy]=useState(false)
  const [terms,setTerms]=useState(false)
  function pick(value:Mode) {setMode(value);setError('')}
  async function submit(event:FormEvent<HTMLFormElement>) {
    event.preventDefault();setError('');setBusy(true)
    const data=Object.fromEntries(new FormData(event.currentTarget))
    try {
      if (mode==='login'||mode==='register') {
        if (mode==='register'&&data.password!==data.confirm) throw Error('As senhas precisam coincidir.')
        const result=await api<{enroll:boolean}>(mode,'POST',{...data,accepted:data.accepted==='on'})
        if (result.enroll) {
          setMode('enroll')
          setOtp(await api('otp/enroll'))
        } else setMode('otp')
      } else {
        await api('otp','POST',{code:data.code})
        onLogin(await api('me'))
      }
    } catch(err) {setError(message(err))}
    finally {setBusy(false)}
  }
  const title={login:'Entre na sua conta',register:'Crie sua conta',enroll:'Configure seu autenticador',otp:'Confirme sua identidade'}[mode]
  return <main className="auth-shell">
    <div className={__LOGO_AVAILABLE__?"auth-info with-logo":"auth-info"}><Brand/><div className="auth-intro"><div className="auth-badge"><ShieldCheck size={16}/> COMUNICAÇÃO PRIVADA</div><h1>Sua conversa.<br/>Sua privacidade.<br/><em>Suas regras.</em></h1><p>Mensagens privadas com criptografia de ponta a ponta e autenticação em dois fatores.</p></div><span className="auth-foot">CONECTA BR <span>·</span> Comunicação criptografada</span></div>
    <div className="auth-content"><div className="auth-card">
      <span className="eyebrow">CONTA CONECTA BR</span>
      <h2>{title}</h2>
      <p className="muted">{{login:'Acesse suas conversas e gerencie sua assinatura.',register:'Preencha os dados para começar.',enroll:'Escaneie o QR Code no seu aplicativo autenticador.',otp:'Digite o código de seis dígitos do autenticador.'}[mode]}</p>
      <form key={mode} onSubmit={submit} className="stack">
        {(mode==='login'||mode==='register') ? <>
          {mode==='register'&&<><label>Nome de exibição<input name="name" maxLength={80} minLength={2} required/></label><label>E-mail<input type="email" name="email" autoComplete="email" required/></label></>}
          <label>Usuário<input name="username" placeholder="seu_usuario" autoComplete="username" pattern={mode==='register'?'[a-z][a-z0-9_]{2,31}':undefined} maxLength={32} required/></label>
          <label>Senha<input type="password" name="password" minLength={mode==='register'?12:undefined} maxLength={128} autoComplete={mode==='register'?'new-password':'current-password'} required/></label>
          {mode==='register'&&<><label>Confirmar senha<input type="password" name="confirm" autoComplete="new-password" required/></label><label className="check"><input type="checkbox" name="accepted" required/> Aceito os termos desta instância.</label><button type="button" className="link" onClick={()=>setTerms(!terms)}>{terms?'Ocultar termos':'Ler termos'}</button>{terms&&<p className="muted">Use a plataforma para comunicações lícitas. A instância armazena dados de conta, registros de sessão e pagamentos. O acesso às conversas requer autenticação em dois fatores e um período pago vigente.</p>}</>}
        </> : <>
          {mode==='enroll'&&otp&&<div className="enroll"><img src={otp.qr} alt="Código QR para cadastrar o autenticador" width="152" height="152"/><small>Chave manual</small><code>{otp.secret}</code></div>}
          <label>Código do autenticador<input name="code" inputMode="numeric" autoComplete="one-time-code" maxLength={6} pattern="[0-9]{6}" placeholder="000000" required/></label>
        </>}
        {error&&<p role="alert" className="error">{error}</p>}
        <button className="primary full" disabled={busy}>{busy?'Aguarde…':mode==='login'?'Entrar':mode==='register'?'Criar conta':'Verificar código'}<ChevronRight size={18}/></button>
      </form>
      <div className="auth-switch">{mode==='login'?<>Primeira vez aqui? <button className="link" onClick={()=>pick('register')}>Criar conta</button></>:<button className="link" onClick={()=>pick('login')}>Voltar para o login</button>}</div>
    </div></div>
  </main>
}

function Billing({account,history}:{account:Account;history:boolean}) {
  const [prices,setPrices]=useState<Record<string,number>>({})
  const [payments,setPayments]=useState<Payment[]>([])
  const [error,setError]=useState('')
  const [busy,setBusy]=useState('')
  const checkoutAttempt=useRef<Record<string,string>>({})
  const [loading,setLoading]=useState(true)
  useEffect(()=>{
    let active=true
    setLoading(true)
    const fetchData=history ? api<Payment[]>('billing').then(value=>{if(active)setPayments(value)}) :
      api<Record<string,number>>('plans').then(value=>{if(active)setPrices(value)})
    void fetchData.catch(e=>{if(active)setError(message(e))}).finally(()=>{if(active)setLoading(false)})
    return ()=>{active=false}
  },[history])
  async function buy(plan:string) {
    setError('');setBusy(plan)
    try {
      checkoutAttempt.current[plan] ??= crypto.randomUUID()
      const {url}=await api<{url:string}>('checkout','POST',{plan, request_id:checkoutAttempt.current[plan]})
      const checkout=new URL(url)
      if (checkout.origin!=='https://checkout.stripe.com') throw new Error('Endereço de Checkout inválido.')
      window.location.assign(checkout.toString())
    } catch(err) {setError(message(err));setBusy('')}
  }
  async function openPortal() {
    setError('');setBusy('portal')
    try {
      const {url}=await api<{url:string}>('portal','POST')
      const target=new URL(url)
      if (target.origin!=='https://billing.stripe.com') throw new Error('Endereço do portal inválido.')
      window.location.assign(target.toString())
    } catch (err) {setError(message(err));setBusy('')}
  }
  return <><Heading eyebrow="FINANCEIRO" title={history?'Pagamentos':'Minha assinatura'} subtitle={history?'Acompanhe suas cobranças Pix.':'Acesso por períodos de 30 dias, com pagamento via Pix.'}/>
    {error&&<p role="alert" className="error">{error}</p>}
    {loading&&<p className="muted" role="status">Carregando…</p>}
    {history ? <section className="panel">
      <h2>Histórico</h2><button className="secondary" onClick={()=>void openPortal()} disabled={!!busy}>Abrir portal Stripe</button>
      {!payments.length&&!loading?<p className="muted">Nenhuma cobrança registrada.</p>:payments.map((item,i)=><div className="payment" key={i}><span><strong>Conecta {item.plan}</strong><small>{date(item.created)}</small></span><span>{currency(item.amount)}</span><span className={'pill '+ (item.status==='pago'?'green':'')}>{item.status}</span></div>)}
    </section> : <><section className="panel summary"><CreditCard size={23}/><div><h2>{account.active?'Conecta '+account.plan:'Assinatura inativa'}</h2><p>{account.active?'Válida até '+date(account.paid_until):'Escolha um plano para liberar as conversas.'}</p></div><span className={'pill '+(account.active?'green':'')}>{account.active?'Ativa':'Inativa'}</span></section>
      <div className="plans">{Object.entries(prices).map(([plan,amount])=><section className="panel plan" key={plan}><span className="eyebrow">CONECTA</span><h2>{plan}</h2><p className="price">{currency(amount)}<small> / 30 dias</small></p>{<ul>{planFeatures[plan].map(feature=><li key={feature}><Check size={17}/>{feature}</li>)}</ul>}<button className="primary full" onClick={()=>void buy(plan)} disabled={!!busy}>{busy===plan?'Preparando Pix…':'Pagar com Pix'}</button></section>)}</div></>}
  </>
}

function Heading({eyebrow,title,subtitle}:{eyebrow:string;title:string;subtitle:string}) {
  return <header className="heading"><span className="eyebrow">{eyebrow}</span><h1>{title}</h1><p>{subtitle}</p></header>
}

function Profile({account,onChange}:{account:Account;onChange:(account:Account)=>void}) {
  const [status,setStatus]=useState('')
  const [failure,setFailure]=useState('')
  const [busy,setBusy]=useState(false)
  async function submit(event:FormEvent<HTMLFormElement>) {
    event.preventDefault();setFailure('');setStatus('');setBusy(true)
    try {
      await api('profile','PUT',Object.fromEntries(new FormData(event.currentTarget)))
      onChange(await api('me'));setStatus('Perfil atualizado.')
    } catch(e) {setFailure(message(e))} finally {setBusy(false)}
  }
  return <><Heading eyebrow="PREFERÊNCIAS" title="Meu perfil" subtitle={'Gerencie sua aparência e o nome exibido no Conecta BR.'}/><form className="panel stack profile" onSubmit={submit}><label>Nome de exibição<input name="name" defaultValue={account.name} minLength={2} maxLength={80} required/></label><label><span className="label-icon"><Palette size={15}/> Cor de destaque</span><select name="theme" defaultValue={account.theme}><option value="vermelho">Vermelho</option><option value="violeta">Violeta</option><option value="ciano">Ciano</option></select></label><button className="primary" disabled={busy}>Salvar perfil</button>{status&&<p role="status" className="success">{status}</p>}{failure&&<p role="alert" className="error">{failure}</p>}</form></>
}

function SessionControls() {
  const [active,setActive]=useState<number>()
  const [error,setError]=useState('')
  const [status,setStatus]=useState('')
  const [busy,setBusy]=useState(false)
  useEffect(()=>{void api<{active:number}>('sessions').then(value=>setActive(value.active)).catch(err=>setError(message(err)))},[])
  async function revoke(event:FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form=event.currentTarget
    setBusy(true);setError('');setStatus('')
    try {
      const info=await api<{revoked:number}>('sessions/revoke-others','POST',Object.fromEntries(new FormData(form)))
      setActive(1);setStatus(info.revoked+' sessões revogadas.');form.reset()
    } catch (err) {setError(message(err))}
    finally {setBusy(false)}
  }
  return <form className="panel stack session-panel" onSubmit={revoke}>
    <h2>Sessões</h2>{active!==undefined&&<p>{active} sessões verificadas ativas.</p>}
    <label>Código para revogar outras sessões<input name="code" pattern="[0-9]{6}" inputMode="numeric" required autoComplete="one-time-code"/></label>
    <button className="secondary" disabled={busy}>Revogar outras sessões</button>
    {status&&<p role="status" className="success">{status}</p>}{error&&<p role="alert" className="error">{error}</p>}
  </form>
}

function Dashboard({account,onChange,onLogout}:{account:Account;onChange:(account:Account)=>void;onLogout:()=>void}) {
  const [page,setPage]=useState<Page>(new URLSearchParams(location.search).has('pagamento')?'assinatura':'inicio')
  const [error,setError]=useState('')
  const [busy,setBusy]=useState(false)
  async function logout() {
    setBusy(true);setError('')
    try {await api('logout','POST');history.replaceState(null,'','/');onLogout()}
    catch(e) {setError(message(e))} finally {setBusy(false)}
  }
  async function refresh() {
    setBusy(true);setError('')
    try {onChange(await api('me'))} catch(e) {setError(message(e))}
    finally {setBusy(false)}
  }
  const security=<><Heading eyebrow="PROTEÇÃO DA CONTA" title="Segurança" subtitle="Consulte a proteção aplicada à sua sessão."/><section className="panel summary"><Fingerprint size={24}/><div><h2>Autenticador TOTP</h2><p>Segundo fator verificado nesta sessão.</p></div><span className="pill green">Ativo</span></section><SessionControls/></>
  const support=<><Heading eyebrow="CONECTA BR" title="Ajuda" subtitle="Informações para acessar sua conta e suas conversas."/><section className="panel faq"><details><summary>Quando o Pix libera minhas conversas?</summary><p>Depois que a Stripe confirmar o pagamento por webhook. Use Atualizar status em Minha assinatura para consultar.</p></details><details><summary>Por que um usuário não aparece na busca?</summary><p>A busca usa o nome de usuário exato. O contato precisa ter assinatura ativa e já ter aberto a área de conversas.</p></details><details><summary>Onde encontro o código de seis dígitos?</summary><p>Abra o aplicativo em que você cadastrou a conta Conecta BR e use o código atual.</p></details></section></>
  return <div className={'dashboard theme-'+account.theme}><aside className="sidebar"><Brand/><nav aria-label="Menu principal">{nav.filter(item=>item.id!=='owner'||account.owner).map(({id,title,icon:Icon})=><button className={id===page?'active':''} key={id} onClick={()=>{setPage(id);setError('')}}><Icon size={19}/><span>{title}</span></button>)}</nav><div className="sidebar-bottom"><span className="avatar">{account.name.charAt(0).toUpperCase()}</span><div><strong>{account.name}</strong><small>@{account.username}</small></div><button className="icon-button" title="Sair" aria-label="Sair" onClick={()=>void logout()} disabled={busy}><LogOut size={18}/></button></div></aside>
    <main className="workspace"><div className="topbar"><span>Área do assinante</span><span className="pill green"><ShieldCheck size={15}/> Sessão autenticada</span></div><div className="content">
      {error&&<p role="alert" className="error">{error}</p>}
      {page==='inicio'&&<><Heading eyebrow="VISÃO GERAL" title={'Olá, '+account.name+'.'} subtitle="Acompanhe sua conta e acesse suas conversas."/><section className="hero"><span className="eyebrow">CONECTA BR</span><h2>Sua conversa.<br/>Sua privacidade.</h2><p>{account.active?'Abra sua caixa de entrada para conversar.':'Ative sua assinatura para começar a conversar.'}</p><button className="primary" onClick={()=>setPage(account.active?'conversas':'assinatura')}>{account.active?'Abrir conversas':'Ver planos'}<ChevronRight size={18}/></button><Shield className="hero-shield" aria-hidden="true"/></section><div className="overview"><Quick title="Minha assinatura" desc={account.active?'CONECTA '+account.plan:'Sem assinatura ativa'} icon={<CreditCard size={21}/>} onClick={()=>setPage('assinatura')}/><Quick title="Segurança" desc="Autenticação em dois fatores ativa" icon={<ShieldCheck size={21}/>} onClick={()=>setPage('seguranca')}/></div></>}
      {page==='conversas'&&(account.active?<Chat plan={account.plan} username={account.username}/>:<><Heading eyebrow="MENSAGENS" title="Conversas" subtitle="Ative sua assinatura para acessar a caixa de entrada."/><button className="primary" onClick={()=>setPage('assinatura')}>Ver planos</button></>)}
      {(page==='assinatura'||page==='pagamentos')&&<><Billing key={page} account={account} history={page==='pagamentos'}/>{page==='assinatura'&&<button className="secondary refresh" onClick={()=>void refresh()} disabled={busy}><RefreshCw size={16}/> Atualizar status</button>}</>}
      {page==='perfil'&&<Profile account={account} onChange={onChange}/>}
      {page==='owner'&&account.owner&&<OwnerPanel/>}{page==='seguranca'&&security}{page==='suporte'&&support}
    </div></main></div>
}

function Quick({title,desc,icon,onClick}:{title:string;desc:string;icon:ReactNode;onClick:()=>void}) {
  return <button className="panel quick" onClick={onClick}><span className="feature-icon">{icon}</span><span><strong>{title}</strong><small>{desc}</small></span><ChevronRight size={18}/></button>
}

function App() {
  const [account,setAccount]=useState<Account>()
  const [loading,setLoading]=useState(true)
  const [update,setUpdate]=useState(false)
  const [updater,setUpdater]=useState<(reload?:boolean)=>Promise<void>>()
  useEffect(()=>{
    void api<Account>('me').then(setAccount).catch(()=>undefined).finally(()=>setLoading(false))
    const updateApp=registerSW({onNeedRefresh:()=>setUpdate(true)})
    setUpdater(()=>updateApp)
  },[])
  return <>{update&&<div className="update"><span>Atualização do Conecta BR disponível.</span><button className="secondary" onClick={()=>void updater?.(true)}>Atualizar</button></div>}
    {loading?<div className="loading"><Brand/><p role="status">Carregando…</p></div>:account?<Dashboard account={account} onChange={setAccount} onLogout={()=>setAccount(undefined)}/>:<Auth onLogin={setAccount}/>}</>
}
createRoot(document.getElementById('root')!).render(<App/>)
