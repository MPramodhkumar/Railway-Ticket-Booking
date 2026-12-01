import {useRef, useState} from "react";
import type {FormEvent, KeyboardEvent} from "react";
import {MessageCircle, Send, TrainFront, X} from "lucide-react";
import api, {getApiErrorMessage} from "../services/api";
import {useAuth} from "../context/AuthContext";

type Message = {role:"user"|"assistant";content:string};

export default function RailwayAssistant(){
 const {user}=useAuth();
 const [open,setOpen]=useState(false);
 const [messages,setMessages]=useState<Message[]>([]);
 const [input,setInput]=useState("");
 const [loading,setLoading]=useState(false);
 const [error,setError]=useState("");
 const sessionId=useRef(crypto.randomUUID());
 const listRef=useRef<HTMLDivElement>(null);

 if(!user)return null;

 const send=async(event?:FormEvent)=>{
  event?.preventDefault();
  const text=input.trim();
  if(!text||loading)return;
  setMessages(current=>[...current,{role:"user",content:text}]);
  setInput("");
  setError("");
  setLoading(true);
  try{
   const response=await api.post("/api/assistant/chat",{
    chat_input:text,
    session_id:sessionId.current
   });
   setMessages(current=>[...current,{role:"assistant",content:response.data.output}]);
  }catch(requestError){
   setError(getApiErrorMessage(requestError,"Could not reach the railway assistant."));
  }finally{
   setLoading(false);
   requestAnimationFrame(()=>listRef.current?.scrollTo({top:listRef.current.scrollHeight,behavior:"smooth"}));
  }
 };

 const onKeyDown=(event:KeyboardEvent<HTMLTextAreaElement>)=>{
  if(event.key==="Enter"&&!event.shiftKey){
   event.preventDefault();
   void send();
  }
 };

 return <div className="assistantWidget">
  {open&&<section className="assistantPanel" aria-label="Railway AI assistant">
   <header className="assistantHeader">
    <span className="assistantAvatar"><TrainFront size={19}/></span>
    <div><strong>Railway Assistant</strong><small>Ask about trains and routes</small></div>
    <button className="assistantClose" type="button" aria-label="Close assistant" onClick={()=>setOpen(false)}><X size={19}/></button>
   </header>
   <div className="assistantMessages" ref={listRef} aria-live="polite">
    {!messages.length&&<div className="assistantWelcome">
     <span className="assistantWelcomeIcon"><MessageCircle size={23}/></span>
     <strong>How can I help with your journey?</strong>
     <p>Ask me to find trains by route and travel date.</p>
    </div>}
    {messages.map((message,index)=><div className={`assistantMessage ${message.role}`} key={`${index}-${message.role}`}>
     {message.content}
    </div>)}
    {loading&&<div className="assistantMessage assistant">Checking train options…</div>}
    {error&&<div className="assistantError" role="alert">{error}</div>}
   </div>
   <form className="assistantComposer" onSubmit={send}>
    <textarea
     aria-label="Message the railway assistant"
     placeholder="e.g. Bengaluru to Tirupati tomorrow"
     value={input}
     maxLength={1200}
     rows={2}
     onChange={event=>setInput(event.target.value)}
     onKeyDown={onKeyDown}
     disabled={loading}
    />
    <button className="assistantSend" type="submit" aria-label="Send message" disabled={loading||!input.trim()}>
     <Send size={17}/>
    </button>
   </form>
   <p className="assistantNote">Train details are simulated demo data.</p>
  </section>}
  <button
   className={`assistantLauncher${open?" open":""}`}
   type="button"
   aria-label={open?"Close railway assistant":"Open railway assistant"}
   aria-expanded={open}
   onClick={()=>setOpen(value=>!value)}
  >
   {open?<X size={22}/>:<MessageCircle size={22}/>}
   {!open&&<span>Ask AI</span>}
  </button>
 </div>;
}
