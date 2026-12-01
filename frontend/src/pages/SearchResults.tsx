import {useEffect,useMemo,useState} from "react";
import {useSearchParams,useNavigate} from "react-router-dom";
import {CalendarDays,ArrowRight,SlidersHorizontal,TrainFront,Users,MapPin,Clock3,Route as RouteIcon} from "lucide-react";
import api from "../services/api";
import StationPicker from "../components/StationPicker";
import "../search.css";

type Stop={station_id:number;code:string;name:string;city:string;arrival:string|null;departure:string|null;distance_km:number};
type ClassAvailability={class:string;class_name:string;type:string;available:number;total_seats:number;fare:number;status:string;rac:number;waiting_list:number};
type TrainResult={schedule_id:number;train_id:number;number:string;name:string;train_type:string;source:string;source_code:string;destination:string;destination_code:string;departure:string|null;arrival:string|null;duration:{minutes:number;text:string}|null;distance_km:number;starting_fare:number|null;journey_date:string;route:Stop[];availability:ClassAvailability[];simulated:boolean};
const period=(time:string|null)=>{if(!time)return "unknown";const hour=Number(time.slice(0,2));return hour<6?"night":hour<12?"morning":hour<17?"afternoon":hour<21?"evening":"night"};

export default function SearchResults(){
 const [params]=useSearchParams();const nav=useNavigate();
 const [source,setSource]=useState(params.get("source")||"");const [destination,setDestination]=useState(params.get("destination")||"");
 const [date,setDate]=useState(params.get("date")||new Date().toISOString().slice(0,10));
 const [trains,setTrains]=useState<TrainResult[]>([]);const [segments,setSegments]=useState<Record<number,TrainResult>>({});
 const [loading,setLoading]=useState(false);const [error,setError]=useState("");
 const [travelClass,setTravelClass]=useState("");const [departurePeriod,setDeparturePeriod]=useState("any");const [arrivalPeriod,setArrivalPeriod]=useState("any");
 const [priceMax,setPriceMax]=useState("10000");const [minSeats,setMinSeats]=useState("0");const [acType,setAcType]=useState("any");
 const [trainType,setTrainType]=useState("any");const [sort,setSort]=useState("departure");
 const load=async()=>{if(!source||!destination){setError("Select both stations from the suggestions");return}
  setLoading(true);setError("");try{const result=await api.get<TrainResult[]>("/api/trains/search",{params:{source,destination,journey_date:date}});
   setTrains(result.data);setSegments({});
  }catch(e:any){setTrains([]);setError(typeof e.response?.data?.detail==="string"?e.response.data.detail:"Unable to search trains")}finally{setLoading(false)}};
 useEffect(()=>{if(source&&destination)void load()},[]);
 const updateSegment=async(train:TrainResult,from:string,to:string)=>{
  const first=train.route.findIndex(stop=>stop.code===from),last=train.route.findIndex(stop=>stop.code===to);
  if(first<0||last<=first){setError("Choose a destination station after the boarding station");return}
  try{
   const response=await api.get<TrainResult[]>("/api/trains/search",{params:{source:from,destination:to,journey_date:date}});
   const segment=response.data.find(item=>item.schedule_id===train.schedule_id);
   if(!segment){setError("This train does not serve that station pair in this order");return}
   setSegments(current=>({...current,[train.schedule_id]:segment}));setError("");
  }catch(e:any){setError(typeof e.response?.data?.detail==="string"?e.response.data.detail:"Could not update route availability")}
 };
 const visible=useMemo(()=>{
  const results=trains.filter(train=>{
   const segment=segments[train.schedule_id]||train;
   const options=segment.availability.filter(item=>!travelClass||item.class===travelClass);
   const available=options.reduce((count,item)=>count+item.available,0);
   const fare=options.length?Math.min(...options.map(item=>item.fare)):Infinity;
   return (departurePeriod==="any"||period(segment.departure)===departurePeriod)
    &&(arrivalPeriod==="any"||period(segment.arrival)===arrivalPeriod)
    &&fare<=Number(priceMax||10000)&&available>=Number(minSeats||0)
    &&(acType==="any"||options.some(item=>acType==="ac"?item.type==="AC":item.type==="NON-AC"))
    &&(trainType==="any"||train.train_type===trainType);
  });
  results.sort((a,b)=>{
   const left=segments[a.schedule_id]||a,right=segments[b.schedule_id]||b;
   if(sort==="fare")return (left.availability[0]?.fare||99999)-(right.availability[0]?.fare||99999);
   if(sort==="duration")return (left.duration?.minutes||99999)-(right.duration?.minutes||99999);
   return (left.departure||"").localeCompare(right.departure||"");
  });
  return results;
 },[trains,segments,travelClass,departurePeriod,arrivalPeriod,priceMax,minSeats,acType,trainType,sort]);
 const allClasses=Array.from(new Set(trains.flatMap(train=>train.availability.map(item=>item.class))));
 const allTypes=Array.from(new Set(trains.map(train=>train.train_type)));
 const routeState=(train:TrainResult)=>{const current=segments[train.schedule_id]||train;return {from:current.source_code,to:current.destination_code}};
 const chooseBoarding=async(train:TrainResult,from:string)=>{
  const current=routeState(train);let to=current.to;
  if(train.route.findIndex(stop=>stop.code===to)<=train.route.findIndex(stop=>stop.code===from)){
   const next=train.route[train.route.findIndex(stop=>stop.code===from)+1];if(!next)return;
   to=next.code;
  }
  await updateSegment(train,from,to);
 };
 return <div className="page">
  <div className="resultsTop"><div><p className="eyebrow dark">Train search · simulated schedules</p><h1>Available journeys</h1></div>
   <form className="compactSearch" onSubmit={event=>{event.preventDefault();void load()}}>
    <StationPicker value={source} onChange={station=>setSource(station?.code||"")} placeholder="From city or station"/>
    <ArrowRight size={16}/>
    <StationPicker value={destination} onChange={station=>setDestination(station?.code||"")} placeholder="To city or station"/>
    <div><CalendarDays size={16}/><input type="date" min={new Date().toISOString().slice(0,10)} value={date} onChange={event=>setDate(event.target.value)}/></div>
    <button className="primary small">Search</button>
   </form>
  </div>
  <div className="resultsLayout">
   <aside className="searchFilters"><h3><SlidersHorizontal size={17}/>Filters</h3>
    <label>Departure<select value={departurePeriod} onChange={e=>setDeparturePeriod(e.target.value)}><option value="any">Any time</option><option value="morning">Morning</option><option value="afternoon">Afternoon</option><option value="evening">Evening</option><option value="night">Night</option></select></label>
    <label>Arrival<select value={arrivalPeriod} onChange={e=>setArrivalPeriod(e.target.value)}><option value="any">Any time</option><option value="morning">Morning</option><option value="afternoon">Afternoon</option><option value="evening">Evening</option><option value="night">Night</option></select></label>
    <label>Travel class<select value={travelClass} onChange={e=>setTravelClass(e.target.value)}><option value="">All classes</option>{allClasses.map(code=><option key={code} value={code}>{code}</option>)}</select></label>
    <label>AC type<select value={acType} onChange={e=>setAcType(e.target.value)}><option value="any">AC and Non-AC</option><option value="ac">AC only</option><option value="nonac">Non-AC only</option></select></label>
    <label>Train type<select value={trainType} onChange={e=>setTrainType(e.target.value)}><option value="any">All train types</option>{allTypes.map(type=><option key={type}>{type}</option>)}</select></label>
    <label>Minimum available seats<select value={minSeats} onChange={e=>setMinSeats(e.target.value)}><option value="0">Any availability</option><option value="1">At least 1</option><option value="6">At least 6</option><option value="20">At least 20</option></select></label>
    <label>Maximum fare · ₹{Number(priceMax).toLocaleString("en-IN")}<input className="priceRange" type="range" min="500" max="10000" step="250" value={priceMax} onChange={e=>setPriceMax(e.target.value)}/></label>
    <label>Sort by<select value={sort} onChange={e=>setSort(e.target.value)}><option value="departure">Departure time</option><option value="fare">Lowest fare</option><option value="duration">Shortest journey</option></select></label>
   </aside>
   <div className="trainList">
    {error&&<div className="error">{error}</div>}
    {loading?<div className="skeletons"><div/><div/><div/></div>:visible.length===0?
     <div className="empty"><TrainFront/><h3>{trains.length?"No trains match these filters":"No trains found"}</h3><p>{trains.length?"Adjust a filter or try a different boarding/destination station.":"Try another route or journey date."}</p></div>:
     visible.map(train=>{
      const current=segments[train.schedule_id]||train;const selectedRoute=routeState(train);
      const fromIndex=train.route.findIndex(stop=>stop.code===selectedRoute.from);
      const destinationOptions=train.route.slice(fromIndex+1);
      const classes=current.availability.filter(item=>!travelClass||item.class===travelClass);
      return <article className="trainCard expandedTrainCard" key={train.schedule_id}>
       <div className="trainIdentity"><div className="trainIcon"><TrainFront size={24}/></div><div><p>{train.number} · {train.train_type}</p><h3>{train.name}</h3><small>{train.journey_date} · Demo schedule</small></div></div>
       <div className="journey"><div><strong>{current.departure||"--:--"}</strong><span>{current.source}</span></div><div className="journeyLine"><span/><small><Clock3 size={12}/>{current.duration?.text||"Time n/a"}</small><span/></div><div><strong>{current.arrival||"--:--"}</strong><span>{current.destination}</span></div></div>
       <div className="fareBlock"><p>{current.distance_km} km</p><strong>From ₹{current.starting_fare?.toLocaleString("en-IN")||"--"}</strong><span><Users size={14}/>{classes.reduce((n,item)=>n+item.available,0)} seats</span></div>
       <section className="trainRoute"><h4><RouteIcon size={15}/>Complete route</h4><div className="routeStops">{train.route.map((stop,index)=><span className={index>=fromIndex&&index<=train.route.findIndex(item=>item.code===selectedRoute.to)?"routeStop activeRouteStop":"routeStop"} key={stop.code}>
        <b>{stop.name} ({stop.code})</b><small>{stop.arrival?`Arr ${stop.arrival}`:""}{stop.arrival&&stop.departure?" · ":""}{stop.departure?`Dep ${stop.departure}`:""}</small>
       </span>)}</div></section>
       <div className="boardingControls"><label>Boarding station<select value={selectedRoute.from} onChange={event=>void chooseBoarding(train,event.target.value)}>{train.route.slice(0,-1).map(stop=><option key={stop.code} value={stop.code}>{stop.name} ({stop.code})</option>)}</select></label>
        <label>Destination station<select value={selectedRoute.to} onChange={event=>void updateSegment(train,selectedRoute.from,event.target.value)}>{destinationOptions.map(stop=><option key={stop.code} value={stop.code}>{stop.name} ({stop.code})</option>)}</select></label>
        <span>{current.distance_km} km · {current.duration?.text||"—"}</span>
       </div>
       <div className="classCompare">{classes.map(item=><div className="classOption" key={item.class}>
        <div><strong>{item.class}</strong><span>{item.class_name}</span></div><div className="classPrice">₹{item.fare.toLocaleString("en-IN")}<small>demo fare</small></div>
        <div className="classSeats"><b>{item.available?`${item.available} available`:item.status}</b><small>{item.available?item.status:item.waiting_list?`WL ${item.waiting_list} (simulated)`:""}</small></div>
        <button className="primary small" disabled={!item.available} onClick={()=>nav(`/trains/${train.schedule_id}?trainId=${train.train_id}&date=${train.journey_date}&source=${current.source_code}&destination=${current.destination_code}&sourceId=${current.route.find(stop=>stop.code===current.source_code)?.station_id}&destinationId=${current.route.find(stop=>stop.code===current.destination_code)?.station_id}&travelClass=${item.class}`)}>Book</button>
       </div>)}</div>
      </article>
     })
    }
   </div>
  </div>
 </div>
}
