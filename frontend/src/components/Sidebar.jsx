import React from "react";
import {
  ChartIcon,
  DocIcon,
  FlowIcon,
  HomeIcon,
  SettingsIcon,
  ShieldUmbrellaIcon,
} from "./Icons";

const NAV_ITEMS = [
  { id: "workspace", label: "Workspace", icon: HomeIcon },
  { id: "agent-flow", label: "Agent Flow", icon: FlowIcon },
  { id: "documents", label: "Documents", icon: DocIcon },
  { id: "analytics", label: "Analytics", icon: ChartIcon },
  { id: "settings", label: "Settings", icon: SettingsIcon },
];

export function Sidebar({ activeTab, onSelectTab, user, onLogout }) {
  const initials = (user?.full_name || "U")
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join("");

  return (
    <aside className="relative flex w-60 shrink-0 flex-col justify-between overflow-hidden bg-gradient-to-b from-[#2B1B12] via-[#23150D] to-[#1A0F09] px-4 py-6 text-[#EFE2D1]">
      {/* Subtle decorative warm wave */}
      <svg
        viewBox="0 0 240 400"
        className="pointer-events-none absolute inset-x-0 bottom-0 h-72 w-full opacity-20"
        fill="none"
      >
        <path d="M-20 340C40 280 120 380 260 270" stroke="#C9955B" strokeWidth="1.5" />
        <path d="M-20 365C50 305 130 405 260 295" stroke="#C9955B" strokeWidth="1" />
      </svg>

      <div>
        <div className="mb-8 flex flex-col items-center text-center">
          <div className="animate-float-slow mb-2 flex h-12 w-12 items-center justify-center rounded-2xl bg-[#3D271A] shadow-lg ring-1 ring-[#9C6B43]/40">
            <ShieldUmbrellaIcon className="h-8 w-8" />
          </div>
          <div className="text-lg font-bold tracking-tight text-[#FFF8EE]">
            Agent<span className="text-[#D9A76C]">Insure</span>
          </div>
          <div className="mt-0.5 text-[11px] leading-tight text-[#B59B82]">
            AI-Powered Insurance Advisory
          </div>
        </div>

        <nav className="space-y-1.5">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onSelectTab(item.id)}
                className={`flex w-full items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition-all duration-200 ${
                  active
                    ? "bg-gradient-to-r from-[#E6C396] to-[#C8965E] text-[#23150D] shadow-md"
                    : "text-[#CBB6A0] hover:bg-[#3A2518]/70 hover:text-[#FFF8EE]"
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>
      </div>

      {/* Logged-in User Profile & Logout */}
      <div className="relative z-10 space-y-2.5">
        <div className="flex items-center gap-2.5 rounded-xl border border-[#573A26]/60 bg-[#2E1D13]/95 px-3 py-2.5">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-[#E6C396] to-[#C8965E] text-xs font-bold text-[#23150D]">
            {initials}
          </div>
          <div className="min-w-0 flex-1">
            <div className="truncate text-xs font-semibold text-[#FFF8EE]">
              {user?.full_name || "Authenticated User"}
            </div>
            <div className="truncate text-[10px] text-[#B59B82]">
              {user?.email || ""}
            </div>
          </div>
        </div>
        <button
          type="button"
          onClick={onLogout}
          className="w-full rounded-xl border border-[#6E492D]/60 bg-[#3A2518]/80 py-2 text-xs font-medium text-[#F5E7D6] transition hover:bg-[#4E3221]"
        >
          Sign Out
        </button>
      </div>
    </aside>
  );
}
