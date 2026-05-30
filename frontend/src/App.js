import React from "react";
import { Routes, Route, Navigate } from "react-router-dom";
import "./App.css";
import ClientsListPage from "./pages/ClientsListPage";
import ClientWorkspacePage from "./pages/ClientWorkspacePage";

function App() {
  return (
    <div className="app-shell">
      <Routes>
        <Route path="/" element={<Navigate to="/clients" replace />} />
        <Route path="/clients" element={<ClientsListPage />} />
        <Route path="/clients/:name/*" element={<ClientWorkspacePage />} />
        <Route path="*" element={<Navigate to="/clients" replace />} />
      </Routes>
    </div>
  );
}

export default App;
