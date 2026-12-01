import {useEffect,useState,type FormEvent} from 'react'
import {api,message} from './api'

type Summary={users:number;active:number;groups:number;payments:{status:string;count:number;cents:number}[]}
type User={username:string;plan:string;paid_until:number}
type Mode='test'|'live'
type Gateway={mode:Mode;configured:boolean;account:string|null;checked:number|null;pix:string|null;webhook_seen:number|null;portal:boolean;webhook_url:string}
type StripeStatus={active:Mode|null; modes:Gateway[]; webhook_events:string[]}

export function OwnerPanel() {
  const [summary,setSummary]=useState<Summary>()
  const [users,setUsers]=useState<User[]>([])
  const [stripe,setStripe]=useState<StripeStatus>()
  const [mode,setMode]=useState<Mode>('test')
  const [error,setError]=useState('')
  const [notice,setNotice]=useState('')
  const [busy,setBusy]=useState(false)
  const gateway=stripe?.modes.find(item=>item.mode===mode)
  const money=(cents:number)=>new Intl.NumberFormat('pt-BR',{style:'currency',currency:'BRL'}).format(cents/100)
  async function refresh() {
    const [dashboard,accounts,settings]=await Promise.all([
      api<Summary>('owner'),api<User[]>('owner/users'),api<StripeStatus>('owner/stripe')
    ])
    setSummary(dashboard);setUsers(accounts);setStripe(settings)
  }
  useEffect(()=>{void refresh().catch(e=>setError(message(e)))},[])
  async function submit(event:FormEvent<HTMLFormElement>, save:boolean) {
    event.preventDefault()
    const form=event.currentTarget
    const data=new FormData(form)
    const button=(event.nativeEvent as SubmitEvent).submitter as HTMLButtonElement|null
    setBusy(true);setError('');setNotice('')
    try {
      const path='owner/stripe/'+mode
      const result=await api<{url?:string}>(save?path:path+'/'+button?.value,save?'PUT':'POST',Object.fromEntries(data))
      if (result.url && new URL(result.url).origin==='https://checkout.stripe.com') window.location.assign(result.url)
      form.reset()
      await refresh();setNotice('Operação confirmada.')
    } catch (e) {setError(message(e))}
    finally {setBusy(false)}
  }
  async function openCommunity(event:FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form=event.currentTarget
    setBusy(true);setNotice('');setError('')
    try {await api('community','POST',Object.fromEntries(new FormData(form)));form.reset();setNotice('Comunidade disponível para assinantes.')}
    catch (err) {setError(message(err))}
    finally {setBusy(false)}
  }
  return <div className="stack">
    <header className="heading"><span className="eyebrow">ADMINISTRAÇÃO</span><h1>Painel do proprietário</h1></header>
    {error&&<p className="error" role="alert">{error}</p>}
    {notice&&<p className="success" role="status">{notice}</p>}
    {summary&&<section className="panel stack"><h2>Visão geral</h2><p>{summary.users} contas · {summary.active} assinaturas ativas · {summary.groups} grupos</p>
      {summary.payments.map(row=><div className="payment" key={row.status}><span>{row.status}</span><span>{row.count} cobranças</span><span>{money(row.cents)}</span></div>)}</section>}
    <details className="panel"><summary>Usuários cadastrados</summary>{users.map(user=><p key={user.username}>@{user.username} · {user.plan||'Sem plano'}</p>)}</details>
    <details className="panel"><summary>Comunidade principal</summary><p>Abra Conversas para provisionar o Matrix, depois confirme a abertura da comunidade.</p>
      <form className="stack" onSubmit={e=>void openCommunity(e)}><label>Código do autenticador da comunidade<input name="code" required pattern="[0-9]{6}" inputMode="numeric"/></label><button className="secondary" disabled={busy}>Abrir comunidade</button></form>
    </details>
    {gateway&&<section className="panel stack">
      <header><span className="eyebrow">INTEGRAÇÕES</span><h2>Stripe Pix</h2></header>
      <p>Gateway selecionado {stripe?.active==='live'?'Produção':stripe?.active==='test'?'Teste':'Desativado'}</p>
      <label>Ambiente<select value={mode} onChange={e=>{setMode(e.target.value as Mode);setNotice('');setError('')}} disabled={busy}><option value="test">Teste</option><option value="live">Produção</option></select></label>
      <p>{gateway.configured?'Credenciais salvas':'Credenciais pendentes'} · Pix {gateway.pix||'aguardando diagnóstico'}</p>
      {gateway.account&&<p>Conta Stripe <code>{gateway.account}</code></p>}
      <form key={mode+'keys'} className="stack" onSubmit={e=>void submit(e,true)}>
        <label>Secret Key<input type="password" name="secret_key" autoComplete="off" maxLength={300} required/></label>
        <label>Webhook Signing Secret<input type="password" name="webhook_secret" autoComplete="off" maxLength={300} required/></label>
        <label>Código do autenticador<input name="code" required pattern="[0-9]{6}" inputMode="numeric" autoComplete="one-time-code"/></label>
        <button className="primary" disabled={busy}>{gateway.configured?'Substituir chaves':'Salvar chaves'}</button>
      </form>
      {gateway.configured&&<form key={mode+'gateway'} className="stack" onSubmit={e=>void submit(e,false)}>
        <label>Código para confirmar operação<input name="code" required pattern="[0-9]{6}" inputMode="numeric" autoComplete="one-time-code"/></label>
        <p>Portal {gateway.portal?'configurado':'pendente'} · Webhook {gateway.webhook_seen ? new Date(gateway.webhook_seen*1000).toLocaleString('pt-BR') : 'sem entrega confirmada'}</p><div className="group-row"><button className="secondary" value="testar" disabled={busy}>Testar conexão</button><button className="secondary" value="ativar" disabled={busy}>Ativar gateway</button><button className="secondary" value="desativar" disabled={busy}>Desativar gateway</button><button className="secondary" value="desconectar" disabled={busy}>Desconectar Stripe</button><button className="secondary" value="config/sincronizar" disabled={busy}>Sincronizar planos</button><button className="secondary" value="config/portal" disabled={busy}>Configurar portal</button>{mode==='test'&&<button className="secondary" value="config/checkout" disabled={busy}>Testar checkout</button>}</div>
      </form>}
      <details><summary>Configuração do webhook</summary><p className="secret-output">{gateway.webhook_url}</p>{stripe?.webhook_events.map(event=><p key={event}><code>{event}</code></p>)}</details>
    </section>}
  </div>
}
