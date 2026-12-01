import {Navigate,Route,Routes,useLocation,useNavigate} from "react-router-dom";
import type {ReactNode} from "react";
import {TrainFront,LogOut,User,Menu} from "lucide-react";
import {useAuth} from "./context/AuthContext";
import Home from "./pages/Home";
import AuthPage from "./pages/AuthPage";
import SearchResults from "./pages/SearchResults";
import SeatBooking from "./pages/SeatBooking";
import Bookings from "./pages/Bookings";
import Admin from "./pages/Admin";
import RailwayAssistant from "./components/RailwayAssistant";

function Protected({children,admin=false}:{children:ReactNode;admin?:boolean}){const {user,loading}=useAuth();if(loading)return <div className="loader">Loading...</div>;if(!user)return <Navigate to="/login" replace/>;if(admin&&user.role!=="ADMIN")return <Navigate to="/" replace/>;return <>{children}</>}
function Shell(){const {user,logout}=useAuth();const nav=useNavigate();const loc=useLocation();
 return <header className="nav"><button className="brand" onClick={()=>nav("/")}><span className="brandMark"><TrainFront size={22}/></span><span>Railway<span>Reserve</span></span></button>
 <nav><button className={loc.pathname==="/"?"active":""} onClick={()=>nav("/")}>Home</button><button onClick={()=>nav("/search")}>Search trains</button>{user&&<button onClick={()=>nav("/bookings")}>My bookings</button>}{user?.role==="ADMIN"&&<button onClick={()=>nav("/admin")}>Admin</button>}</nav>
 <div className="navActions">{user?<><span className="userPill"><User size={16}/>{user.full_name.split(" ")[0]}</span><button className="iconBtn" title="Logout" onClick={()=>{logout();nav("/")}}><LogOut size={18}/></button></>:<><button className="textBtn" onClick={()=>nav("/login")}>Login</button><button className="primary small" onClick={()=>nav("/register")}>Register</button></>}</div></header>
}
export default function App(){return <><Shell/><main><Routes>
<Route path="/" element={<Home/>}/><Route path="/login" element={<AuthPage mode="login"/>}/><Route path="/register" element={<AuthPage mode="register"/>}/>
<Route path="/search" element={<SearchResults/>}/><Route path="/trains/:scheduleId" element={<Protected><SeatBooking/></Protected>}/>
<Route path="/bookings" element={<Protected><Bookings/></Protected>}/><Route path="/admin" element={<Protected admin><Admin/></Protected>}/>
<Route path="*" element={<Navigate to="/" replace/>}/>
</Routes></main><RailwayAssistant/></>}
