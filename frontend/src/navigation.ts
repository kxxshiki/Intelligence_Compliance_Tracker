import { Activity, BarChart3, ClipboardCheck, FileCheck2, FileClock, FolderKey, Gauge, GitBranch, LayoutDashboard, ListChecks, Settings, ShieldAlert, ShieldCheck, Users, Wrench } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'

export type NavItem = { label: string; path: string; icon: LucideIcon; description: string }
export const navigation: { group: string; items: NavItem[] }[] = [
  { group: 'Overview', items: [{ label: 'Dashboard', path: '/admin/dashboard', icon: LayoutDashboard, description: 'Your compliance workspace at a glance.' }] },
  { group: 'Compliance Management', items: [
    { label: 'Frameworks & Mapping', path: '/admin/frameworks', icon: GitBranch, description: 'Organize your compliance frameworks and mappings.' },
    { label: 'Controls', path: '/admin/controls', icon: ListChecks, description: 'Manage controls across your organization.' },
    { label: 'Evidence Management', path: '/admin/evidence', icon: FolderKey, description: 'Keep compliance evidence organized.' },
    { label: 'Assessments & Evaluations', path: '/admin/assessments', icon: ClipboardCheck, description: 'Coordinate assessments and evaluations.' },
  ] },
  { group: 'Risk & Monitoring', items: [
    { label: 'Findings & Risks', path: '/admin/findings', icon: ShieldAlert, description: 'Track findings and organizational risks.' },
    { label: 'Drift Monitoring', path: '/admin/drift', icon: Activity, description: 'Monitor changes to your compliance posture.' },
    { label: 'Remediation', path: '/admin/remediation', icon: Wrench, description: 'Coordinate remediation activities.' },
  ] },
  { group: 'Administration', items: [
    { label: 'Reports & Analytics', path: '/admin/reports', icon: BarChart3, description: 'Explore reports and compliance insights.' },
    { label: 'User Management', path: '/admin/users', icon: Users, description: 'Manage users in your workspace.' },
    { label: 'Roles & Permissions', path: '/admin/roles', icon: ShieldCheck, description: 'Define access across your organization.' },
    { label: 'Audit Logs', path: '/admin/audit-logs', icon: FileClock, description: 'Review activity across your workspace.' },
    { label: 'System Health', path: '/admin/system-health', icon: Gauge, description: 'View the health of your system.' },
    { label: 'Settings', path: '/admin/settings', icon: Settings, description: 'Configure your workspace preferences.' },
  ] },
]
export const allItems = navigation.flatMap(section => section.items)
export { FileCheck2 }
