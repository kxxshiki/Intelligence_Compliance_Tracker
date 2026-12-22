import React, { useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Navigate, NavLink, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { Bell, ChevronDown, ChevronRight, ChevronsLeft, ChevronsRight, Command, Menu, Moon, Search, ShieldCheck, Sun, X } from 'lucide-react'
import { allItems, navigation } from './navigation'
import type { NavItem } from './navigation'
import Dashboard from './Dashboard'
import Controls from './Controls'
import Findings from './Findings'
import Drift from './Drift'
import Reports from './Reports'
import AuditLogs from './AuditLogs'
import Settings from './Settings'
import Evidence from './Evidence'
import './styles.css'

function Sidebar({ collapsed, mobileOpen, closeMobile, toggle }: { collapsed: boolean; mobileOpen: boolean; closeMobile: () => void; toggle: () => void }) {
  return <>
    {mobileOpen && <button className="mobile-backdrop" aria-label="Close navigation" onClick={closeMobile} />}
    <aside className={`sidebar ${collapsed ? 'sidebar-collapsed' : ''} ${mobileOpen ? 'sidebar-open' : ''}`}>
      <div className="brand"><div className="brand-mark"><ShieldCheck size={23} strokeWidth={1.8}/></div><div className="brand-copy"><strong>Cyber Tracker</strong><span>COMPLIANCE PLATFORM</span></div><button className="mobile-close" aria-label="Close navigation" onClick={closeMobile}><X size={20}/></button></div>
      <div className="workspace"><div className="workspace-icon">C</div><div className="workspace-copy"><strong>Cyber Compliance</strong><span>Admin workspace</span></div><ChevronDown className="workspace-chevron" size={15}/></div>
      <nav className="sidebar-nav" aria-label="Admin navigation">{navigation.map(section => <div className="nav-group" key={section.group}><div className="nav-label">{section.group}</div>{section.items.map(item => <NavLink key={item.path} to={item.path} title={collapsed ? item.label : undefined} onClick={closeMobile} className={({isActive}) => `nav-link ${isActive ? 'active' : ''}`}><item.icon size={18} strokeWidth={1.7}/><span>{item.label}</span><i /></NavLink>)}</div>)}</nav>
      <div className="sidebar-footer"><div className="security-note"><span className="status-dot"/><span>Workspace secured</span></div><button className="collapse-button" onClick={toggle} aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}>{collapsed ? <ChevronsRight size={17}/> : <><ChevronsLeft size={17}/><span>Collapse sidebar</span></>}</button></div>
    </aside>
  </>
}

function Header({ item, toggle, dark, setDark }: { item: NavItem; toggle: () => void; dark: boolean; setDark: (value: boolean) => void }) {
  const [profileOpen, setProfileOpen] = useState(false)
  const [notificationsOpen, setNotificationsOpen] = useState(false)
  const [query, setQuery] = useState('')
  const navigate = useNavigate()
  const profileRef = useRef<HTMLDivElement>(null)
  const notificationRef = useRef<HTMLDivElement>(null)
  useEffect(() => { const close = (event: MouseEvent) => { if (!profileRef.current?.contains(event.target as Node)) setProfileOpen(false); if (!notificationRef.current?.contains(event.target as Node)) setNotificationsOpen(false) }; document.addEventListener('mousedown', close); return () => document.removeEventListener('mousedown', close) }, [])
  const matches = query.trim() ? allItems.filter(i => i.label.toLowerCase().includes(query.toLowerCase())).slice(0, 6) : []
  return <header className="topbar"><div className="topbar-left"><button className="icon-button menu-toggle" onClick={toggle} aria-label="Toggle sidebar"><Menu size={20}/></button><div className="breadcrumbs"><span>Admin</span><ChevronRight size={15}/><strong>{item.label}</strong></div></div><div className="top-actions"><div className="search-wrap"><Search size={17}/><input aria-label="Search navigation" placeholder="Search anything..." value={query} onChange={e => setQuery(e.target.value)} onKeyDown={e => { if (e.key === 'Escape') setQuery(''); if (e.key === 'Enter' && matches[0]) { navigate(matches[0].path); setQuery('') } }}/><span className="search-hint"><Command size={12}/> K</span>{query.trim() && <div className="search-results">{matches.length ? matches.map(match => <button key={match.path} onClick={() => { navigate(match.path); setQuery('') }}><match.icon size={16}/>{match.label}</button>) : <p>No pages found</p>}</div>}</div><div className="header-popover" ref={notificationRef}><button className="icon-button notification-button" aria-label="Notifications" aria-expanded={notificationsOpen} onClick={() => { setNotificationsOpen(!notificationsOpen); setProfileOpen(false) }}><Bell size={19}/><span /></button>{notificationsOpen && <div className="popover notification-popover"><strong>Notifications</strong><p>You're all caught up.</p></div>}</div><button className="icon-button theme-button" onClick={() => setDark(!dark)} aria-label={dark ? 'Switch to light mode' : 'Switch to dark mode'}>{dark ? <Sun size={19}/> : <Moon size={19}/>}</button><div className="top-divider"/><div className="header-popover" ref={profileRef}><button className="profile-button" aria-expanded={profileOpen} onClick={() => { setProfileOpen(!profileOpen); setNotificationsOpen(false) }}><span className="avatar">AD</span><span className="profile-copy"><strong>Admin User</strong><small>Administrator</small></span><ChevronDown size={15}/></button>{profileOpen && <div className="popover profile-popover"><strong>Admin User</strong><p>Administrator</p><div className="popover-divider"/><NavLink to="/admin/settings" onClick={() => setProfileOpen(false)}>Workspace settings</NavLink></div>}</div></div></header>
}

function Placeholder({ item }: { item: NavItem }) { return <main className="content"><div className="page-heading"><div><div className="eyebrow"><span /> ADMIN WORKSPACE</div><h1>{item.label}</h1><p>{item.description}</p></div><div className="page-meta"><span className="status-dot"/> Admin portal</div></div><div className="content-divider"/><section className="placeholder"><div className="placeholder-icon"><item.icon size={25} strokeWidth={1.5}/></div><h2>{item.label}</h2><p>This space is ready for your {item.label.toLowerCase()} tools and information.</p><span className="placeholder-tag">ADMIN WORKSPACE</span></section></main> }

function AdminLayout() {
  const location = useLocation()
  const item = allItems.find(i => i.path === location.pathname) || allItems[0]
  const [collapsed, setCollapsed] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)
  const [dark, setDark] = useState(() => localStorage.getItem('cyber-theme') === 'dark')
  useEffect(() => { document.documentElement.classList.toggle('dark', dark); localStorage.setItem('cyber-theme', dark ? 'dark' : 'light') }, [dark])
  useEffect(() => { const key = (event: KeyboardEvent) => { if (event.key === 'Escape') setMobileOpen(false); if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') { event.preventDefault(); document.querySelector<HTMLInputElement>('[aria-label="Search navigation"]')?.focus() } }; window.addEventListener('keydown', key); return () => window.removeEventListener('keydown', key) }, [])
  return <div className={`app-shell ${collapsed ? 'is-collapsed' : ''}`}><Sidebar collapsed={collapsed} mobileOpen={mobileOpen} closeMobile={() => setMobileOpen(false)} toggle={() => setCollapsed(!collapsed)}/><div className="main-shell"><Header item={item} dark={dark} setDark={setDark} toggle={() => window.innerWidth < 1024 ? setMobileOpen(!mobileOpen) : setCollapsed(!collapsed)}/><Routes>{allItems.map(i => <Route key={i.path} path={i.path.replace('/admin/', '')} element={i.path === '/admin/dashboard' ? <Dashboard/> : i.path === '/admin/controls' ? <Controls/> : i.path === '/admin/evidence' ? <Evidence/> : i.path === '/admin/findings' ? <Findings/> : i.path === '/admin/drift' ? <Drift/> : i.path === '/admin/reports' ? <Reports/> : i.path === '/admin/audit-logs' ? <AuditLogs/> : i.path === '/admin/settings' ? <Settings/> : <Placeholder item={i}/>}/>) }<Route index element={<Navigate to="dashboard" replace/>}/><Route path="*" element={<Navigate to="dashboard" replace/>}/></Routes></div></div>
}

createRoot(document.getElementById('root')!).render(<React.StrictMode><BrowserRouter><Routes><Route path="/admin/*" element={<AdminLayout/>}/><Route path="*" element={<Navigate to="/admin/dashboard" replace/>}/></Routes></BrowserRouter></React.StrictMode>)
