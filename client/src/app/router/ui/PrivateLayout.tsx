import {Outlet} from "react-router-dom";
import {Navbar} from "widgets/navbar";

export const PrivateLayout = () => {
    return (
        <>
            <Navbar/>
            <div style={{padding: 24}}>
                <Outlet/>
            </div>
        </>
    );
};
