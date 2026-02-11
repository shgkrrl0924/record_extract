import React, { useState } from 'react';
import { Outlet, Link, useLocation } from 'react-router-dom';
import { LayoutDashboard, Mic, Settings, Search, Menu, UploadCloud, ChevronLeft } from 'lucide-react';
import { cn } from '@/lib/utils';

const SidebarItem = ({ icon: Icon, label, to, active, collapsed }: any) => (
  <Link
    to={to}
    className={cn(
      "flex items-center rounded-2xl transition-all duration-300",
      collapsed ? "justify-center p-3" : "space-x-3 px-4 py-3",
      active 
        ? "bg-blue-600 text-white shadow-lg shadow-blue-900/40" + (!collapsed ? " translate-x-1" : "")
        : "text-gray-400 hover:bg-gray-800/50 hover:text-white"
    )}
    title={collapsed ? label : undefined}
  >
    <Icon size={20} className={cn(active ? "text-white" : "text-gray-500 group-hover:text-blue-400")} />
    {!collapsed && <span className="font-semibold whitespace-nowrap">{label}</span>}
  </Link>
);

const Layout = () => {
  const location = useLocation();
  const [isHovered, setIsHovered] = useState(false);

  const navItems = [
    { icon: LayoutDashboard, label: '대시보드', to: '/' },
    { icon: Mic, label: '실시간 녹음', to: '/record' },
    { icon: UploadCloud, label: '파일 업로드', to: '/upload' },
    { icon: Search, label: '회의 검색', to: '/search' },
    { icon: Settings, label: '환경 설정', to: '/settings' },
  ];

  const collapsed = !isHovered;

  return (
    <div className="flex h-screen bg-black text-white overflow-hidden font-sans antialiased">
      {/* Sidebar - Expands on Hover */}
      <aside 
        onMouseEnter={() => setIsHovered(true)}
        onMouseLeave={() => setIsHovered(false)}
        className={cn(
          "bg-gray-950 border-r border-gray-900 flex flex-col z-20 transition-all duration-300 ease-in-out",
          collapsed ? "w-20" : "w-72"
        )}
      >
        <div className="p-6 flex items-center justify-between">
            {!collapsed ? (
                <div className="flex items-center space-x-3 overflow-hidden whitespace-nowrap animate-in fade-in duration-300">
                    <div className="w-8 h-8 bg-blue-600 rounded-lg flex items-center justify-center shadow-lg shadow-blue-900/40 flex-shrink-0">
                        <Mic size={20} className="text-white" />
                    </div>
                    <h1 className="text-xl font-black tracking-tighter bg-gradient-to-r from-white to-gray-400 bg-clip-text text-transparent">
                        MeetingAI
                    </h1>
                </div>
            ) : (
                 <div className="w-8 h-8 bg-blue-600 rounded-lg flex items-center justify-center shadow-lg shadow-blue-900/40 mx-auto transition-all duration-300">
                    <Mic size={20} className="text-white" />
                </div>
            )}
        </div>
        
        <nav className="flex-1 px-4 space-y-2 mt-2">
          {navItems.map((item) => (
            <SidebarItem
              key={item.to}
              {...item}
              active={location.pathname === item.to}
              collapsed={collapsed}
            />
          ))}
        </nav>

        <div className={cn("mt-auto p-4", collapsed ? "flex justify-center" : "p-6")}>
            <div className={cn(
                "bg-gray-900/50 border border-gray-800 rounded-2xl transition-all",
                collapsed ? "p-2" : "p-4"
            )}>
                <div className={cn("flex items-center text-xs", collapsed ? "justify-center" : "space-x-3 mb-3")}>
                    <div className="w-2 h-2 rounded-full bg-green-500 animate-pulse"></div>
                    {!collapsed && <span className="text-gray-400 font-medium whitespace-nowrap">백엔드 연결됨</span>}
                </div>
                {!collapsed && (
                    <p className="text-[10px] text-gray-600 leading-tight">
                        로컬 서버 저장 중
                    </p>
                )}
            </div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 flex flex-col min-w-0 overflow-hidden relative">
        {/* Subtle background glow */}
        <div className="absolute top-0 right-0 w-[500px] h-[500px] bg-blue-600/5 rounded-full blur-[120px] -z-10 pointer-events-none"></div>
        <div className="absolute bottom-0 left-0 w-[500px] h-[500px] bg-purple-600/5 rounded-full blur-[120px] -z-10 pointer-events-none"></div>
        
        <div className="flex-1 overflow-auto p-6 md:p-12 custom-scrollbar">
          <Outlet />
        </div>
      </main>
    </div>
  );
};

export default Layout;
