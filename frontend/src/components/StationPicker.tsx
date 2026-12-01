import {useEffect,useRef,useState} from "react";
import {MapPin} from "lucide-react";
import api from "../services/api";

export type Station={id:number;code:string;name:string;city:string;state:string;label:string};

export default function StationPicker({value,onChange,placeholder}:{value:string;onChange:(station:Station|null)=>void;placeholder:string}){
 const [text,setText]=useState("");const [options,setOptions]=useState<Station[]>([]);const [open,setOpen]=useState(false);const root=useRef<HTMLDivElement>(null);
 useEffect(()=>{let mounted=true;const query=value||text;if(!query){setText("");return}
  const timer=window.setTimeout(()=>api.get<Station[]>("/api/stations",{params:{q:query,limit:12}})
   .then(r=>{if(!mounted)return;setOptions(r.data);if(value){const match=r.data.find(s=>s.code===value);if(match)setText(match.label)}})
   .catch(()=>{if(mounted)setOptions([])}),value?0:180);
  return()=>{mounted=false;window.clearTimeout(timer)}
 },[value,text]);
 useEffect(()=>{const close=(event:MouseEvent)=>{if(root.current&&!root.current.contains(event.target as Node))setOpen(false)};document.addEventListener("mousedown",close);return()=>document.removeEventListener("mousedown",close)},[]);
 return <div className="stationPicker" ref={root}>
  <div className="stationPickerInput"><MapPin size={17}/><input value={text} placeholder={placeholder} autoComplete="off"
   onFocus={()=>setOpen(true)} onChange={event=>{setText(event.target.value);setOpen(true);onChange(null)}} aria-label={placeholder}/></div>
  {open&&text.trim().length>0&&<div className="stationSuggestions" role="listbox">
   {options.length?options.map(station=><button type="button" role="option" key={station.id} onClick={()=>{setText(station.label);onChange(station);setOpen(false)}}>
    <span><strong>{station.city}</strong><small>{station.name}, {station.state}</small></span><b>{station.code}</b>
   </button>):<div className="stationNoMatch">No matching stations</div>}
  </div>}
 </div>
}
