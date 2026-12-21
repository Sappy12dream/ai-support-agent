"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  ArrowDownRight, ArrowLeft, ArrowRight, ArrowUpRight, BookOpen, Check, ChevronDown,
  ChevronRight, CircleHelp, Clock3, Database, ExternalLink, Headphones, Inbox,
  LifeBuoy, MessageCircle, Package, Plus, RefreshCw, Send, ShieldCheck, Sparkles,
  ThumbsDown, ThumbsUp, TrendingUp, UserRound, X
} from "lucide-react";

type Action = { type: string; id: string; status: string; order_id?: string; team?: string; return_reference?: string };
type Citation = {id: string; title: string; content: string};
type Tool = {name: string; transport: string};
type Message = {id: string; role: string; content: string; citations?: Citation[]; actions?: Action[]; run_id?: string; latency_ms?: number; cost_usd?: number; tools?: Tool[]};
type Order = {order_id: string; product: string; status: string; estimated_delivery: string | null; clearance: boolean; delivered_at: string | null};
type Return = {id: string; order_id: string; status: string; reason: string; details: string; created_at: string; return_reference: string | null; review_notes: string | null};
type Escalation = {id: string; status: string; team: string; reason: string; created_at: string};
type Metrics = {count: number; success_rate: number|null; avg_latency_ms: number|null; p95_latency_ms: number|null; cost_usd: number; tokens: number; helpful_rate: number|null; feedback_count: number; recent: {id:string; model:string; status:string; latency_ms:number; cost_usd:number; tools:string[]; created_at:string}[]};
type ChatResult = {conversation_id:string; message:Message; run_id:string; latency_ms:number; cost_usd:number; tools:Tool[]};
type View = "chat" | "queue" | "knowledge" | "metrics";

const people = [
  {token:"token-101", name:"Maya Patel", initials:"MP", id:"CUS-101"},
  {token:"token-102", name:"Alex Green", initials:"AG", id:"CUS-102"},
];
const initial: Message = {id:"welcome", role:"assistant", content:"Hi! I'm EverCart's AI support assistant. I can help with order tracking, return requests, and questions about store policies. What can I help you with today?"};
const prompts = [
  {icon:Package, label:"Track an order", description:"See your current shipment", text:"Where is my order ORD-1234?"},
  {icon:BookOpen, label:"Ask about returns", description:"Find a policy answer", text:"What is the clearance sale return policy?"},
  {icon:RefreshCw, label:"Request a return", description:"Start a human review", text:"I want to return ORD-1236. It arrived damaged."},
];

async function api<T>(path:string, token?:string, body?:unknown): Promise<T> {
  const response = await fetch("/api/" + path, {
    method: body === undefined ? "GET" : "POST",
    headers: {"Content-Type":"application/json", ...(token ? {Authorization:`Bearer ${token}`} : {})},
    body: body === undefined ? undefined : JSON.stringify(body)
  });
  const data = await response.json();
  if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Something went wrong.");
  return data as T;
}

function Badge({status}: {status:string}) {
  return <span className={`badge ${status}`}><span className="status-dot"/>{status.replaceAll("_"," ")}</span>;
}

function Empty({icon:Icon, title, text}: {icon:typeof Package; title:string; text:string}) {
  return <div className="empty"><div className="empty-icon"><Icon size={23}/></div><h3>{title}</h3><p>{text}</p></div>;
}

export default function Home() {
  const [view,setView] = useState<View>("chat");
  const [person,setPerson] = useState(0);
  const [messages,setMessages] = useState<Message[]>([initial]);
  const [conversation,setConversation] = useState<string|null>(null);
  const [draft,setDraft] = useState("");
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState("");
  const [mode,setMode] = useState("demo");
  const [mcp,setMcp] = useState(false);
  const [orders,setOrders] = useState<Order[]>([]);
  const [returns,setReturns] = useState<Return[]>([]);
  const [myReturns,setMyReturns] = useState<Return[]>([]);
  const [tickets,setTickets] = useState<Escalation[]>([]);
  const [policies,setPolicies] = useState<Citation[]>([]);
  const [metrics,setMetrics] = useState<Metrics|null>(null);
  const [expanded,setExpanded] = useState<string|null>(null);
  const [feedback,setFeedback] = useState<Record<string,boolean>>({});
  const [reviewing,setReviewing] = useState<string|null>(null);
  const [note,setNote] = useState("");
  const thread = useRef<HTMLDivElement>(null);
  const current = people[person];

  const reload = useCallback(async () => {
    try {
      const [health, orderList, myList, queue, ticketList, docs, stats] = await Promise.all([
        api<{mode:string; mcp:boolean}>("health"),
        api<Order[]>("orders", current.token),
        api<Return[]>("my-returns", current.token),
        api<Return[]>("admin/returns", "operator-demo"),
        api<Escalation[]>("admin/escalations", "operator-demo"),
        api<Citation[]>("policies"),
        api<Metrics>("admin/metrics", "operator-demo")
      ]);
      setMode(health.mode); setMcp(health.mcp); setOrders(orderList); setMyReturns(myList);
      setReturns(queue); setTickets(ticketList); setPolicies(docs); setMetrics(stats);
    } catch (e) { setError((e as Error).message); }
  },[current.token]);

  useEffect(() => {void reload();},[reload]);
  useEffect(() => {const element = thread.current; if (element) element.scrollTo({top:element.scrollHeight,behavior:"smooth"});},[messages,busy]);

  const reset = () => {setMessages([initial]); setConversation(null); setDraft(""); setError(""); setExpanded(null);};
  async function send(text:string) {
    const question = text.trim();
    if (!question || busy) return;
    setError(""); setBusy(true); setDraft("");
    setMessages(previous => [...previous,{id:crypto.randomUUID(),role:"user",content:question}]);
    try {
      const result = await api<ChatResult>("chat",current.token,{message:question,conversation_id:conversation});
      setConversation(result.conversation_id);
      setMessages(previous => [...previous,{...result.message,run_id:result.run_id,latency_ms:result.latency_ms,cost_usd:result.cost_usd,tools:result.tools}]);
      await reload();
    } catch (e) {setDraft(question); setError((e as Error).message);}
    finally {setBusy(false);}
  }
  async function review(id:string, decision:"approved"|"rejected") {
    try {
      await api("admin/returns/"+id+"/review","operator-demo",{decision,notes:note});
      setReviewing(null);setNote("");await reload();
    } catch(e) {setError((e as Error).message);}
  }
  async function rate(runId:string, helpful:boolean) {
    try {
      await api("runs/"+runId+"/feedback",current.token,{helpful});
      setFeedback(existing=>({...existing,[runId]:helpful}));await reload();
    } catch(e) {setError((e as Error).message);}
  }

  const pending = returns.filter(item=>item.status==="pending").length;
  const nav = [
    {key:"chat" as View, icon:MessageCircle, title:"AI assistant"},
    {key:"queue" as View, icon:Inbox, title:"Human review", count:pending},
    {key:"knowledge" as View, icon:BookOpen, title:"Knowledge base"},
    {key:"metrics" as View, icon:TrendingUp, title:"Observability"},
  ];
  return <div className="shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark"><Headphones size={22}/></div><div><strong>EverCart<span>.</span></strong><small>Support workspace</small></div></div>
      <div className="workspace"><div className="workspace-icon">E</div><div><strong>EverCart Store</strong><small>Demo workspace</small></div><ChevronDown size={15}/></div>
      <div className="nav-label">WORKSPACE</div>
      <nav>{nav.map(item=><button key={item.key} aria-label={item.title} className={"nav-item "+(view===item.key?"active":"")} onClick={()=>{setView(item.key);setError("");void reload();}}><item.icon size={18}/><span>{item.title}</span>{!!item.count&&<span className="nav-count">{item.count}</span>}</button>)}</nav>
      <div className="sidebar-bottom">
        <div className="environment"><span className="online-dot"/><div><strong>{mode==="openai"?"OpenAI connected":"Offline demo"}</strong><small>{mcp?"MCP tools enabled":"Local tool execution"}</small></div></div>
        <div className="divider"/>
        <div className="profile"><div className="avatar operator">SP</div><div><strong>Support workspace</strong><small>Demo operator</small></div><CircleHelp size={17}/></div>
      </div>
    </aside>
    <main className="main">
      <header className="topbar"><div className="breadcrumb">Workspace <ChevronRight size={14}/> <strong>{nav.find(n=>n.key===view)?.title}</strong></div><div className="top-actions"><span className="system-status"><span className="online-dot"/> System operational</span><button className="icon-button" onClick={()=>void reload()} title="Refresh data"><RefreshCw size={17}/></button></div></header>
      {error&&<div role="alert" className="alert">{error}<button onClick={()=>setError("")}><X size={16}/></button></div>}
      {view==="chat" ? <div className="chat-layout">
        <section className="chat-panel">
          <div className="panel-header"><div className="panel-title"><div className="assistant-icon"><Sparkles size={21}/></div><div><h1>AI support assistant</h1><p><span className="online-dot"/> Available now</p></div></div><button className="secondary small" onClick={reset} disabled={busy}><Plus size={16}/> New chat</button></div>
          <div className="thread" ref={thread}>
            <div className="date-divider"><span/> Today <span/></div>
            {messages.map(message=><div key={message.id} className={"message-row "+message.role}>
              {message.role==="assistant"&&<div className="message-avatar"><Sparkles size={17}/></div>}
              <div className="message-body"><div className="message-meta">{message.role==="user"?current.name:"EverCart AI"}{message.role==="assistant"&&<span className="ai-tag">AI</span>}</div><div className="bubble">{message.content}</div>
                {!!message.citations?.length&&<div className="sources"><span><BookOpen size={13}/> Sources</span>{message.citations.map(source=><div key={source.id}><button className="source-link" onClick={()=>setExpanded(expanded===message.id+source.id?null:message.id+source.id)}>{source.title}<ChevronDown size={12}/></button>{expanded===message.id+source.id&&<div className="source-content">{source.content}</div>}</div>)}</div>}
                {message.actions?.map(action=><div className="action-card" key={action.id}><div className="action-icon">{action.type==="return"?<ShieldCheck size={20}/>:<LifeBuoy size={20}/>}</div><div><strong>{action.type==="return"?"Return request":"Support ticket"}</strong><small>{action.order_id||action.team+" team"} · {action.id.slice(0,8)}</small></div><Badge status={action.status}/></div>)}
                {message.run_id&&<div className="message-tools"><button className="subtle-button" onClick={()=>setExpanded(expanded===message.id?null:message.id)}><Clock3 size={13}/> {message.latency_ms} ms · {message.tools?.length||0} tools <ChevronDown size={12}/></button><div className="ratings"><button title="Helpful" className={feedback[message.run_id]===true?"selected":""} onClick={()=>void rate(message.run_id!,true)}><ThumbsUp size={14}/></button><button title="Not helpful" className={feedback[message.run_id]===false?"selected":""} onClick={()=>void rate(message.run_id!,false)}><ThumbsDown size={14}/></button></div></div>}
                {expanded===message.id&&<div className="trace">{message.tools?.map((tool,index)=><div key={index}><span><Database size={13}/> {tool.name}</span><small>{tool.transport}</small></div>)}<div><span>Estimated API cost</span><strong>${(message.cost_usd||0).toFixed(5)}</strong></div></div>}
              </div>
              {message.role==="user"&&<div className="avatar user">{current.initials}</div>}
            </div>)}
            {messages.length===1&&<div className="suggestions"><div className="suggestion-label">How can we help?</div>{prompts.map(prompt=><button key={prompt.label} className="suggestion" onClick={()=>void send(person===1&&prompt.label==="Track an order"?"Where is my order ORD-1235?":person===1&&prompt.label==="Request a return"?"I want to return ORD-1238. It arrived damaged.":prompt.text)}><div className="suggestion-icon"><prompt.icon size={18}/></div><div><strong>{prompt.label}</strong><small>{prompt.description}</small></div><ArrowRight size={16}/></button>)}</div>}
            {busy&&<div className="message-row assistant"><div className="message-avatar"><Sparkles size={17}/></div><div className="typing"><span/><span/><span/></div></div>}
          </div>
          <form className="composer" onSubmit={event=>{event.preventDefault();void send(draft);}}><div className="input-box"><textarea required maxLength={1500} rows={2} placeholder="Ask about an order, a return, or a policy..." value={draft} onChange={event=>setDraft(event.target.value)} onKeyDown={event=>{if(event.key==="Enter"&&!event.shiftKey){event.preventDefault();void send(draft);}}}/><button type="submit" className="send" disabled={busy||!draft.trim()} aria-label="Send message"><Send size={18}/></button></div><p><ShieldCheck size={13}/> AI responses reference EverCart policies. Returns require human approval.</p></form>
        </section>
        <aside className="context-panel"><div className="context-header"><h2>Customer context</h2><span className="context-label">DEMO SESSION</span></div><div className="customer-card"><div className="avatar large">{current.initials}</div><div><strong>{current.name}</strong><small>{current.id}</small></div></div><label className="switch-label" htmlFor="customer">Switch customer</label><select id="customer" value={person} disabled={busy} onChange={e=>{setPerson(Number(e.target.value));reset();}}>{people.map((person,index)=><option key={person.id} value={index}>{person.name}</option>)}</select><div className="context-divider"/><div className="section-heading"><h3>Recent orders</h3><span>{orders.length}</span></div>{orders.map(order=><button className="order-card" key={order.order_id} disabled={busy} onClick={()=>void send("Where is my order "+order.order_id+"?")}><div className="order-top"><div className="order-icon"><Package size={17}/></div><div><strong>{order.product}</strong><small>{order.order_id}</small></div><ChevronRight size={15}/></div><div className="order-bottom"><Badge status={order.status}/>{order.clearance&&<span className="clearance">Clearance</span>}</div></button>)}<div className="context-divider"/><div className="section-heading"><h3>Return requests</h3><span>{myReturns.length}</span></div>{myReturns.length?myReturns.map(item=><div className="return-context" key={item.id}><strong>{item.order_id}</strong><Badge status={item.status}/>{item.return_reference&&<small>{item.return_reference}</small>}</div>):<p className="muted no-returns">No open return requests.</p>}
        <div className="context-tip"><ShieldCheck size={19}/><div><strong>Customer data is scoped</strong><p>Order tools use the current customer's authenticated identity.</p></div></div></aside>
      </div>: <div className="page">
        {view==="queue"&&<><div className="page-heading"><div><h1>Human review</h1><p>Review proposed returns and escalated support requests.</p></div><span className="pill">{pending} pending</span></div><div className="section-card"><div className="section-title"><div><h2>Return approval queue</h2><p>Approve eligible requests to issue a return reference.</p></div><ShieldCheck size={22}/></div>{!returns.length?<Empty icon={Inbox} title="Nothing to review" text="When a customer requests an eligible return, it will appear here."/>:<div className="queue-list">{returns.map(item=><div className="queue-item" key={item.id}><div className="queue-top"><div><h3>{item.order_id} <span className="muted">· {item.reason.replaceAll("_"," ")}</span></h3><small>Requested {new Date(item.created_at).toLocaleString()}</small></div><Badge status={item.status}/></div><p>{item.details}</p>{item.return_reference&&<div className="reference"><Check size={15}/> {item.return_reference}</div>}{item.review_notes&&<p className="muted">Review note — {item.review_notes}</p>}{item.status==="pending"&&(reviewing===item.id?<div className="review-form"><textarea placeholder="Review notes (optional)" value={note} onChange={e=>setNote(e.target.value)}/><div><button className="secondary" onClick={()=>{setReviewing(null);setNote("");}}>Cancel</button><button className="danger" onClick={()=>void review(item.id,"rejected")}>Reject</button><button className="primary" onClick={()=>void review(item.id,"approved")}><Check size={16}/> Approve return</button></div></div>:<button className="secondary" onClick={()=>{setReviewing(item.id);setNote("");}}>Review request <ArrowRight size={16}/></button>)}</div>)}</div>}</div><div className="section-card"><div className="section-title"><div><h2>Escalated issues</h2><p>Cases handed off to support or engineering.</p></div><LifeBuoy size={22}/></div>{!tickets.length?<Empty icon={LifeBuoy} title="No escalations" text="Complex customer issues are recorded in this queue."/>:<div className="queue-list">{tickets.map(ticket=><div className="queue-item" key={ticket.id}><div className="queue-top"><div><h3>{ticket.team} · {ticket.id.slice(0,8)}</h3><small>{new Date(ticket.created_at).toLocaleString()}</small></div><Badge status={ticket.status}/></div><p>{ticket.reason}</p></div>)}</div>}</div></>}
        {view==="knowledge"&&<><div className="page-heading"><div><h1>Knowledge base</h1><p>Source documents used to ground customer-facing answers.</p></div><span className="pill">{policies.length} policies</span></div><div className="knowledge-grid">{policies.map(policy=><article className="knowledge-card" key={policy.id}><div className="knowledge-icon"><BookOpen size={21}/></div><h2>{policy.title}</h2><p>{policy.content}</p><div><span className="badge approved"><span className="status-dot"/> Active</span><small>Source ID · {policy.id}</small></div></article>)}</div></>}
        {view==="metrics"&&<><div className="page-heading"><div><h1>Agent observability</h1><p>Track tool activity, response latency, model costs and human feedback.</p></div><button className="secondary" onClick={()=>void reload()}><RefreshCw size={16}/> Refresh</button></div><div className="metrics-grid">{[{label:"Agent runs",value:metrics?.count??0,icon:MessageCircle,sub:"Recorded agent responses"},{label:"Successful runs",value:metrics?.success_rate==null?"—":metrics.success_rate+"%",icon:Check,sub:"Execution outcome"},{label:"Average latency",value:metrics?.avg_latency_ms==null?"—":metrics.avg_latency_ms+" ms",icon:Clock3,sub:"P95 "+(metrics?.p95_latency_ms??"—")+" ms"},{label:"Estimated API cost",value:"$"+(metrics?.cost_usd??0).toFixed(4),icon:ArrowDownRight,sub:(metrics?.tokens??0)+" measured tokens"},{label:"Helpful responses",value:metrics?.helpful_rate==null?"—":metrics.helpful_rate+"%",icon:ThumbsUp,sub:(metrics?.feedback_count??0)+" feedback ratings"}].map(metric=><article className="metric-card" key={metric.label}><div><span>{metric.label}</span><metric.icon size={18}/></div><strong>{metric.value}</strong><small>{metric.sub}</small></article>)}</div><div className="section-card"><div className="section-title"><div><h2>Recent agent runs</h2><p>Every response records its execution trace.</p></div><Database size={22}/></div>{!metrics?.recent.length?<Empty icon={TrendingUp} title="No agent runs yet" text="Send a message in the AI assistant to generate your first trace."/>:<div className="table-scroll"><table><thead><tr><th>Run</th><th>Model</th><th>Status</th><th>Latency</th><th>Cost</th><th>Tools</th></tr></thead><tbody>{metrics.recent.map(run=><tr key={run.id}><td>{run.id.slice(0,8)}</td><td>{run.model}</td><td><Badge status={run.status}/></td><td>{run.latency_ms} ms</td><td>${run.cost_usd.toFixed(5)}</td><td>{run.tools.length}</td></tr>)}</tbody></table></div>}</div><div className="info-note"><CircleHelp size={17}/><span>Feedback is a measure of helpfulness. Offline automated evaluations are available in the repository to measure expected outcomes.</span></div></>}
      </div>}
    </main>
  </div>;
}
