import { NavLink, Route, Routes } from 'react-router-dom'

import HomePage from './pages/HomePage'
import ReportPage from './pages/ReportPage'

function App() {
  return (
    <div className="app-shell">
      <div className="candy-orb orb-strawberry" aria-hidden="true" />
      <div className="candy-orb orb-mint" aria-hidden="true" />
      <div className="candy-orb orb-lemon" aria-hidden="true" />
      <header className="topbar">
        <div>
          <p className="eyebrow">Sentiment Intelligence Platform</p>
          <h1>Equity Research Dashboard</h1>
        </div>
        <nav className="nav-links" aria-label="Primary">
          <NavLink
            to="/"
            className={({ isActive }) => (isActive ? 'nav-link active' : 'nav-link')}
            end
          >
            Home
          </NavLink>
          <NavLink
            to="/report"
            className={({ isActive }) => (isActive ? 'nav-link active' : 'nav-link')}
          >
            Report
          </NavLink>
        </nav>
      </header>

      <main className="page-frame">
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/report" element={<ReportPage />} />
        </Routes>
      </main>
    </div>
  )
}

export default App
