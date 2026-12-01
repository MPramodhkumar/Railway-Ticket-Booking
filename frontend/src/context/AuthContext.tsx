import {createContext,useContext,useEffect,useState,ReactNode} from "react";
import api from "../services/api";
type User={id:number;full_name:string;email:string;phone:string;role:string};
type Auth={user:User|null;loading:boolean;login:(email:string,password:string)=>Promise<void>;register:(data:any)=>Promise<void>;logout:()=>void};
const C=createContext<Auth|null>(null);
export function AuthProvider({children}:{children:ReactNode}){const [user,setUser]=useState<User|null>(null);const [loading,setLoading]=useState(true);
 useEffect(()=>{const token=localStorage.getItem("accessToken");if(!token){setLoading(false);return}api.get("/api/auth/me").then(r=>setUser(r.data)).catch(()=>{localStorage.removeItem("accessToken");localStorage.removeItem("refreshToken")}).finally(()=>setLoading(false))},[]);
 const save=(d:any)=>{localStorage.setItem("accessToken",d.access_token);localStorage.setItem("refreshToken",d.refresh_token);api.get("/api/auth/me").then(r=>setUser(r.data))}
 const login=async(email:string,password:string)=>{const r=await api.post("/api/auth/login",{email,password});save(r.data)};
 const register=async(data:any)=>{const r=await api.post("/api/auth/register",data);save(r.data)};
 const logout=()=>{localStorage.removeItem("accessToken");localStorage.removeItem("refreshToken");setUser(null)};
 return <C.Provider value={{user,loading,login,register,logout}}>{children}</C.Provider>;
}
export const useAuth=()=>useContext(C)!;
