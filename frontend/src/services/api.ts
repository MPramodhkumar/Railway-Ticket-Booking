import axios from "axios";
const api=axios.create({baseURL:import.meta.env.VITE_API_URL||"http://127.0.0.1:8000"});
export function getApiErrorMessage(error:unknown,fallback="Request failed"):string{
 if(!axios.isAxiosError(error))return error instanceof Error?error.message:fallback;
 const detail=error.response?.data?.detail;
 if(typeof detail==="string")return detail;
 if(Array.isArray(detail)){
  const messages=detail.map(item=>{
   if(typeof item==="string")return item;
   if(item&&typeof item.msg==="string"){
    const location=Array.isArray(item.loc)?item.loc.filter((part:string)=>part!=="body").join(" "):"";
    return `${location?`${location}: `:""}${item.msg.replace(/^Value error,\s*/,"")}`;
   }
   return "";
  }).filter(Boolean);
  if(messages.length)return messages.join("; ");
 }
 return error.message||fallback;
}
api.interceptors.request.use(config=>{const token=localStorage.getItem("accessToken");if(token)config.headers.Authorization=`Bearer ${token}`;return config});
api.interceptors.response.use(v=>v,async error=>{
 if(error.response?.status===401){localStorage.removeItem("accessToken");localStorage.removeItem("refreshToken")}
 return Promise.reject(error)
});
export default api;
