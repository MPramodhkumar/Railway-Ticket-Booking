import {useForm} from "react-hook-form";import {useNavigate} from "react-router-dom";import {useAuth} from "../context/AuthContext";import {useState} from "react";import {getApiErrorMessage} from "../services/api";
export default function AuthPage({mode}:{mode:"login"|"register"}){const {login,register}=useAuth();const nav=useNavigate();const {register:field,handleSubmit}=useForm<any>();const [error,setError]=useState("");const [loading,setLoading]=useState(false);
 const submit=async(data:any)=>{setError("");if(mode==="register"){
  if(data.password!==data.confirm_password){setError("Passwords do not match.");return}
  if(data.password.length<8||!/[A-Z]/.test(data.password)||!/\d/.test(data.password)){setError("Use at least 8 characters, including an uppercase letter and a number.");return}
 }setLoading(true);try{if(mode==="login")await login(data.email,data.password);else await register(data);nav("/")}catch(e:unknown){setError(getApiErrorMessage(e,"Unable to continue"))}finally{setLoading(false)}};
 return <div className="authWrap"><form className="authCard" onSubmit={handleSubmit(submit)}><div className="authHead"><div className="brandMark">R</div><h1>{mode==="login"?"Welcome back":"Create your account"}</h1><p>{mode==="login"?"Continue to your journeys":"Join RailwayReserve in minutes"}</p></div>
 {mode==="register"&&<><label>Full name<input required minLength={2} placeholder="Aarav Sharma" {...field("full_name")}/></label><label>Phone number<input required placeholder="+91 98765 43210" {...field("phone")}/></label></>}
 <label>Email address<input required type="email" placeholder="you@example.com" {...field("email")}/></label><label>Password<input required type="password" placeholder="At least 8 characters" {...field("password")}/></label>
 {mode==="register"&&<label>Confirm password<input required type="password" placeholder="Repeat your password" {...field("confirm_password")}/></label>}
 {error&&<div className="error">{error}</div>}<button className="primary" disabled={loading}>{loading?"Please wait...":mode==="login"?"Login securely":"Create account"}</button>
 <p className="switch">{mode==="login"?<>New here? <button type="button" onClick={()=>nav("/register")}>Create account</button></>:<>Already registered? <button type="button" onClick={()=>nav("/login")}>Login</button></>}</p></form></div>
}
