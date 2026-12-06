import { BrowserRouter, Routes, Route, Link } from "react-router-dom";
import Home from "./pages/Home";
import Events from "./pages/Events";

function App() {
    return (
        <BrowserRouter>
            <nav>
                <Link to="/">Home</Link>
                {" | "}
                <Link to="/events">Events</Link>
            </nav>

            <Routes>
                <Route path="/" element={<Home />} />
                <Route path="/events" element={<Events />} />
            </Routes>
        </BrowserRouter>
    );
}

export default App;