"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import {
  MessageSquare,
  LayoutDashboard,
  GitBranch,
  Bell,
  FolderOpen,
  ChevronLeft,
  ChevronRight,
  Database,
  Zap,
} from "lucide-react";
import { clsx } from "clsx";

interface NavItem {
  href: string;
  label: string;
  icon: React.ReactNode;
  badge?: string;
}

const navItems: NavItem[] = [
  {
    href: "/chat",
    label: "Ask DBAI",
    icon: <MessageSquare className="w-5 h-5" />,
  },
  {
    href: "/dashboards",
    label: "AI Dashboards",
    icon: <LayoutDashboard className="w-5 h-5" />,
  },
  {
    href: "/causal-chain",
    label: "Causal Chain",
    icon: <GitBranch className="w-5 h-5" />,
  },
  {
    href: "/alerts",
    label: "Alerts & Schedules",
    icon: <Bell className="w-5 h-5" />,
  },
  {
    href: "/projects",
    label: "Projects",
    icon: <FolderOpen className="w-5 h-5" />,
  },
];

export function Sidebar() {
  const pathname = usePathname();
  const [collapsed, setCollapsed] = useState(false);

  return (
    <aside
      className={clsx(
        "flex flex-col bg-slate-900 border-r border-slate-800 transition-all duration-300 select-none shrink-0",
        collapsed ? "w-16" : "w-60"
      )}
    >
      {/* Logo */}
      <div
        className={clsx(
          "flex items-center gap-3 px-4 py-5 border-b border-slate-800",
          collapsed && "justify-center px-2"
        )}
      >
        <div className="flex items-center justify-center w-8 h-8 rounded-lg bg-blue-600 shrink-0">
          <Database className="w-4 h-4 text-white" />
        </div>
        {!collapsed && (
          <div>
            <span className="font-bold text-white text-lg leading-none">DBAI</span>
            <p className="text-xs text-slate-500 mt-0.5">Database Intelligence</p>
          </div>
        )}
      </div>

      {/* Nav */}
      <nav className="flex-1 px-2 py-4 space-y-1 overflow-y-auto">
        {navItems.map(({ href, label, icon, badge }) => {
          const active = pathname === href || pathname.startsWith(`${href}/`);
          return (
            <Link
              key={href}
              href={href}
              title={collapsed ? label : undefined}
              className={clsx(
                "flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-all duration-150",
                active
                  ? "bg-blue-600 text-white shadow-lg shadow-blue-900/30"
                  : "text-slate-400 hover:bg-slate-800 hover:text-slate-200",
                collapsed && "justify-center px-2"
              )}
            >
              <span className="shrink-0">{icon}</span>
              {!collapsed && (
                <span className="flex-1 truncate">{label}</span>
              )}
              {!collapsed && badge && (
                <span className="ml-auto text-xs bg-red-500 text-white rounded-full px-1.5 py-0.5 leading-none">
                  {badge}
                </span>
              )}
            </Link>
          );
        })}
      </nav>

      {/* Footer / Collapse toggle */}
      <div className="border-t border-slate-800 p-2">
        <div className={clsx("flex items-center gap-2 px-2 py-1.5", collapsed && "justify-center")}>
          {!collapsed && (
            <div className="flex items-center gap-1.5 flex-1">
              <Zap className="w-3.5 h-3.5 text-blue-400" />
              <span className="text-xs text-slate-500">Powered by Groq</span>
            </div>
          )}
          <button
            onClick={() => setCollapsed(!collapsed)}
            className="p-1.5 rounded-lg text-slate-500 hover:text-slate-300 hover:bg-slate-800 transition-colors"
            title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {collapsed ? (
              <ChevronRight className="w-4 h-4" />
            ) : (
              <ChevronLeft className="w-4 h-4" />
            )}
          </button>
        </div>
      </div>
    </aside>
  );
}
