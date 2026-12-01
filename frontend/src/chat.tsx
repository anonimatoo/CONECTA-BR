import {useEffect, useRef, useState, type FormEvent} from 'react'
import {ArrowLeft, LockKeyhole, MessageCircle, Plus, Search, Send, ShieldCheck} from 'lucide-react'
import type {MatrixClient, Room} from 'matrix-js-sdk'
import {api, message} from './api'
import {Groups} from './groups'
import {AttachmentComposer, AttachmentMessage} from './attachments'

type Contact = {id:string; name:string; username:string}

export function Chat({plan,username}:{plan:string;username:string}) {
  const [showGroups,setShowGroups] = useState(false)
  const [client, setClient] = useState<MatrixClient>()
  const [rooms, setRooms] = useState<Room[]>([])
  const [selected, setSelected] = useState('')
  const [search, setSearch] = useState(false)
  const [query, setQuery] = useState('')
  const [contacts, setContacts] = useState<Contact[]>([])
  const [searched, setSearched] = useState(false)
  const [input, setInput] = useState('')
  const [expiry,setExpiry] = useState(0)
  const [clock,setClock] = useState(Date.now())
  const [error, setError] = useState('')
  const [status, setStatus] = useState('Conectando ao Matrix…')
  const [busy, setBusy] = useState(false)
  const bottom = useRef<HTMLDivElement>(null)

  useEffect(() => {
    let mounted = true
    let matrix: MatrixClient | undefined
    async function start() {
      const credentials = await api<{accessToken:string; deviceId:string; userId:string}>('matrix/session', 'POST')
      const {createClient, ClientEvent, RoomEvent, MatrixEventEvent} = await import('matrix-js-sdk')
      if (!mounted) return
      matrix = createClient({baseUrl: window.location.origin, ...credentials, timelineSupport:true, disableVoip:true,
        fetchFn:(url, options) => fetch(url, {...options, credentials:'same-origin'}),
      })
      const refresh = () => {
        if (mounted && matrix) setRooms(matrix.getRooms().filter(room =>
          ['invite', 'join'].includes(room.getMyMembership())).sort((a, b) => b.getLastActiveTimestamp() - a.getLastActiveTimestamp()))
      }
      matrix.on(ClientEvent.Sync, state => {
        if (mounted) setStatus(state === 'ERROR' ? 'Conexão indisponível. Reconectando…' : state === 'PREPARED' || state === 'SYNCING' ? '' : 'Sincronizando…')
        refresh()
      })
      matrix.on(RoomEvent.Timeline, refresh)
      matrix.on(MatrixEventEvent.Decrypted, refresh)
      await matrix.initRustCrypto({cryptoDatabasePrefix:'conecta-' + credentials.userId + '-' + credentials.deviceId})
      if (!mounted) {matrix.stopClient(); return}
      await matrix.startClient({initialSyncLimit:30, disablePresence:true})
      if (mounted) {setClient(matrix); refresh()}
    }
    start().catch(err => {if (mounted) {setError(message(err)); setStatus('')}})
    return () => {mounted = false; matrix?.stopClient()}
  }, [])

  const room = rooms.find(item => item.roomId === selected)
  const timeline = room?.getLiveTimeline().getEvents().filter(event => {
    const expires=event.getContent()['org.conectabr.expires_at']
    return event.isEncrypted()&&(typeof expires!=='number'||expires>clock)
  }) ?? []
  useEffect(()=>{
    const timer=window.setInterval(()=>setClock(Date.now()),1000)
    return ()=>window.clearInterval(timer)
  },[])
  useEffect(() => {bottom.current?.scrollIntoView({block:'nearest'})}, [selected, timeline.length])

  async function find(event:FormEvent) {
    event.preventDefault()
    await act(async () => {
      setContacts(await api<Contact[]>('contacts?q=' + encodeURIComponent(query.trim())))
      setSearched(true)
    })
  }
  async function act(action:() => Promise<void>) {
    setError(''); setBusy(true)
    try {await action()} catch (err) {setError(message(err))}
    finally {setBusy(false)}
  }
  async function create(contact:Contact) {
    if (!client) return
    await act(async () => {
      const existing = rooms.find(item => item.getJoinedMembers().some(person => person.userId === contact.id) ||
        item.getMembersWithMembership('invite').some(person => person.userId === contact.id))
      if (existing) setSelected(existing.roomId)
      else {
        const result = await client.createRoom({
          visibility:'private', preset:'trusted_private_chat', is_direct:true, invite:[contact.id],
          creation_content:{'m.federate':false},
          initial_state:[{type:'m.room.encryption',state_key:'',content:{algorithm:'m.megolm.v1.aes-sha2'}}],
        } as Parameters<MatrixClient['createRoom']>[0])
        setSelected(result.room_id)
      }
      setSearch(false); setQuery(''); setContacts([]); setSearched(false)
    })
  }
  function send(event:FormEvent) {
    event.preventDefault()
    const value = input.trim()
    if (!value || !client || !room) return
    void act(async () => {
      const crypto = client.getCrypto()
      if (!crypto || !await crypto.isEncryptionEnabledInRoom(room.roomId)) throw new Error('Envio bloqueado. A criptografia da sala está indisponível.')
      if (expiry) {
        const {EventType,MsgType}=await import('matrix-js-sdk')
        await client.sendEvent(room.roomId,EventType.RoomMessage,{msgtype:MsgType.Text,body:value,
          'org.conectabr.expires_at':Date.now()+expiry*1000} as {msgtype:typeof MsgType.Text;body:string})
      } else await client.sendTextMessage(room.roomId, value)
      setInput('')
    })
  }

  return <div className="stack"><div className="group-row"><button className="secondary" disabled={!client||busy} onClick={()=>void act(async()=>{const result=await api<{room:string}>('community/join','POST');setSelected(result.room);setShowGroups(false)})}>Comunidade</button><button className="secondary" onClick={()=>setShowGroups(!showGroups)} aria-expanded={showGroups} disabled={!client}>{showGroups?'Fechar grupos':'Grupos privados'}</button></div>
  {showGroups&&<Groups plan={plan} username={username} openRoom={roomId=>{setSelected(roomId);setShowGroups(false)}}/>}
  <div className={'chat-layout ' + (selected ? 'room-open' : '')}>
    <aside className="room-list">
      <div className="section-heading"><div><span className="eyebrow">CAIXA DE ENTRADA</span><h2>Conversas</h2></div><button className="icon-button" title="Nova conversa" aria-label="Nova conversa" onClick={() => setSearch(!search)}><Plus size={21}/></button></div>
      {search && <div className="contact-search">
        <form onSubmit={find}><input aria-label="Nome de usuário" placeholder="@usuário" value={query} onChange={e=>{setQuery(e.target.value);setSearched(false);setContacts([])}} required/><button className="icon-button" aria-label="Buscar" disabled={busy}><Search size={17}/></button></form>
        {searched && contacts.length === 0 && <p className="muted inset" role="status">Nenhum contato disponível.</p>}
        {contacts.map(contact => <button key={contact.id} className="room-item" disabled={busy || !client} onClick={() => void create(contact)}><strong>{contact.name}</strong><small>@{contact.username}</small></button>)}
      </div>}
      {status && <p className="muted inset" role="status">{status}</p>}
      {rooms.map(item=><button key={item.roomId} onClick={()=>setSelected(item.roomId)} className={'room-item ' +(item.roomId===selected?'selected':'')}><span className="avatar">{item.name.slice(0, 1).toUpperCase()}</span><span><strong>{item.name}</strong><small>{item.getMyMembership()==='invite'?'Convite pendente':'Conversa privada'}</small></span></button>)}
      {!status && !rooms.length && <p className="muted inset">Suas conversas e convites aparecerão aqui.</p>}
    </aside>
    <section className="chat-body">
      {error && <p className="error" role="alert">{error}</p>}
      {!room ? <div className="empty-chat"><span className="feature-icon"><MessageCircle size={30}/></span><h2>{selected?'Preparando conversa':'Sua caixa de entrada'}</h2><p>Selecione uma conversa ou comece pelo nome de usuário de um contato.</p></div> :
      <><header className="chat-title"><button className="icon-button mobile-back" aria-label="Voltar às conversas" onClick={()=>setSelected('')}><ArrowLeft size={18}/></button><div><h2>{room.name}</h2><span><LockKeyhole size={13}/> Privada</span></div></header>
      {room.getMyMembership()==='invite' ? <div className="empty-chat"><ShieldCheck size={32}/><h2>Convite para conversar</h2><button className="primary" disabled={busy} onClick={()=>void act(async () => {await client?.joinRoom(room.roomId)})}>Aceitar convite</button><button className="secondary" onClick={()=>setShowGroups(true)}>Usar código de grupo</button></div> :
      <><div className="messages" aria-live="polite">
        {timeline.map(event => {
          const own=event.getSender()===client?.getUserId()
          const content=event.getContent()
          const deadline=content['org.conectabr.expires_at']
          return <article className={'bubble '+(own?'own':'')} key={event.getId()}><small>{own?'Você':room.getMember(event.getSender() ?? '')?.name ?? event.getSender()}</small>{event.getType()==='m.room.message'&&typeof content.body==='string'&&content.msgtype==='m.file'&&content.file?<AttachmentMessage name={content.body} file={content.file} thumbnail={content.info?.thumbnail_file}/>:<p>{typeof content.body==='string'&&event.getType()==='m.room.message' ? content.body : 'Enviando ou aguardando chaves de criptografia.'}</p>}{typeof deadline==='number'&&<small>Oculta em {Math.max(0,Math.ceil((deadline-clock)/1000))} s</small>}</article>
        })}
        <div ref={bottom}/>
      </div>
      {client&&<AttachmentComposer key={room.roomId} client={client} room={room.roomId} plan={plan}/>}
      <label className="temporary-setting">Ocultar mensagem após<select value={expiry} onChange={event=>setExpiry(Number(event.target.value))}><option value={0}>Desativado</option>{[[10,'10 segundos'],[30,'30 segundos'],[60,'1 minuto'],[300,'5 minutos'],[900,'15 minutos'],[3600,'1 hora'],[43200,'12 horas'],[86400,'24 horas'],[604800,'7 dias'],[2592000,'30 dias']].map(([value,title])=><option key={value} value={value}>{title}</option>)}</select></label>
      <form className="composer" onSubmit={send}><input aria-label="Mensagem" placeholder="Escreva uma mensagem…" value={input} onChange={e=>setInput(e.target.value)} maxLength={8000}/><button className="primary" aria-label="Enviar mensagem" disabled={busy||!input.trim()}><Send size={18}/></button></form></>}
      </>}
    </section>
  </div></div>
}
