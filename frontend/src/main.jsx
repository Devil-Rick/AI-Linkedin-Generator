import React from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router";
import AppLayout from "./components/layout/AppLayout.jsx";
import "./styles/app.css";

createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <BrowserRouter><AppLayout /></BrowserRouter>
  </React.StrictMode>
);
