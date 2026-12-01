import {useEffect, useState, type FormEvent} from 'react'
import {api, message} from './api'

type Group = {room:string; name:string; description:string}
type GroupsState = {owned:Group[]; invitations:{name:string; expires:number}[]}
type Membership = {members:{id:string; name:string}[]; pending:{id:string;username:string}[]}

export function Groups({plan,username,openRoom}:{plan:string;username:string;openRoom:(room:string)=>void}) {
  const [data,setData]=useState<GroupsState>()
  const [selected,setSelected]=useState<Group>()
  const [people,setPeople]=useState<Membership>()
  const [issued,setIssued]=useState('')
  const [error,setError]=useState('')
  const [busy,setBusy]=useState(false)
  const groupLimit = plan==='ELITE'?3:plan==='PREMIUM'?1:0
  async function refresh() {setData(await api<GroupsState>('groups'))}
  async function handle(action:()=>Promise<void>) {
    setError('');setBusy(true)
    try {await action()} catch (err) {setError(message(err))}
    finally {setBusy(false)}
  }
  useEffect(()=>{void handle(refresh)},[])
  async function manage(group:Group) {
    const result=await api<Membership>('groups/'+encodeURIComponent(group.room)+'/members')
    setSelected(group);setPeople(result)
  }
  function submit(event:FormEvent<HTMLFormElement>,action:(body:Record<string,FormDataEntryValue>)=>Promise<void>) {
    event.preventDefault()
    const form=event.currentTarget
    void handle(async()=>{await action(Object.fromEntries(new FormData(form)));form.reset()})
  }
  return <section className="panel stack group-panel">
    <h2>Grupos privados</h2>
    {error&&<p className="error" role="alert">{error}</p>}
    {data && <><p>{data.owned.length} de {groupLimit} grupos próprios no plano {plan}.</p>
      {data.owned.map(group=><div className="group-row" key={group.room}><div><strong>{group.name}</strong><p>{group.description}</p></div>
        <button className="secondary" disabled={busy} onClick={()=>openRoom(group.room)}>Abrir</button>
        <button className="secondary" disabled={busy} onClick={()=>void handle(async()=>{setIssued('');await manage(group)})}>Participantes</button></div>)}
      {data.owned.length<groupLimit&&<form className="stack" onSubmit={e=>submit(e,async body=>{await api<Group>('groups','POST',body);await refresh()})}>
        <label>Nome do grupo<input name="name" required maxLength={80}/></label>
        <label>Descrição<input name="description" maxLength={500}/></label>
        <button className="primary" disabled={busy}>Criar grupo</button>
      </form>}
      <h3>Convites recebidos</h3>
      {data.invitations.map((invite,index)=><p key={index}>{invite.name} · vence em {new Date(invite.expires*1000).toLocaleDateString('pt-BR')}</p>)}
      <form className="stack" onSubmit={e=>submit(e,async body=>{const result=await api<{room:string}>('groups/accept','POST',body);await refresh();openRoom(result.room)})}>
        <label>Código de convite<input name="invitation" required maxLength={64} autoComplete="off"/></label>
        <label>Código do autenticador<input name="code" inputMode="numeric" pattern="[0-9]{6}" required autoComplete="one-time-code"/></label>
        <button className="secondary" disabled={busy}>Entrar com convite</button>
      </form>
    </>}
    {selected&&people&&<div className="stack">
      <h3>Participantes de {selected.name}</h3>
      {people.members.map(person=>{
        const name=person.id.slice(1).split(':',1)[0]
        return <div className="group-row" key={person.id}><span>{person.name}</span>{name!==username&&<button className="secondary" disabled={busy} onClick={()=>void handle(async()=>{await api('groups/'+encodeURIComponent(selected.room)+'/members/'+encodeURIComponent(name),'DELETE');await manage(selected)})}>Remover</button>}</div>
      })}
      {people.pending.map(invite=><div className="group-row" key={invite.id}><span>@{invite.username}</span><button className="secondary" disabled={busy} onClick={()=>void handle(async()=>{await api('groups/'+encodeURIComponent(selected.room)+'/invites/'+invite.id,'DELETE');setIssued('');await manage(selected)})}>Revogar convite</button></div>)}
      <form className="stack" onSubmit={e=>submit(e,async body=>{const result=await api<{code:string}>('groups/'+encodeURIComponent(selected.room)+'/invites','POST',body);setIssued(result.code);await manage(selected)})}>
        <label>Usuário convidado<input name="username" required pattern="[a-z][a-z0-9_]{2,31}"/></label>
        <button className="primary" disabled={busy}>Gerar convite</button>
      </form>
      {issued&&<p role="status">Compartilhe o código com a conta convidada <code className="secret-output">{issued}</code></p>}
    </div>}
  </section>
}
