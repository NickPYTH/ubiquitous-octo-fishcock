import {Outlet} from "react-router-dom";
import {Navbar} from "widgets/navbar";

export const PrivateLayout = () => {
    return (
        <div style={{height: "100vh", display: "flex", flexDirection: "column", overflow: "hidden"}}>
            <Navbar/>
            <div style={{flex: 1, minHeight: 0, padding: 16, display: "flex", flexDirection: "column", overflow: "hidden"}}>
                <Outlet/>
            </div>
        </div>
    );
};
