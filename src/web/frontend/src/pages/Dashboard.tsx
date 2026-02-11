import { useEffect, useState } from 'react';
import axios from 'axios';
import { format } from 'date-fns';
import { FileAudio, Calendar, Clock, Mic, Edit2, Check, X } from 'lucide-react';
import { Link } from 'react-router-dom';

const StatCard = ({ icon: Icon, label, value, colorClass }: any) => (
  <div className="bg-gray-900 border border-gray-800 p-6 rounded-2xl flex items-center space-x-4 shadow-sm hover:shadow-md transition-shadow">
    <div className={`p-3 rounded-xl ${colorClass}`}>
      <Icon size={24} className="text-white" />
    </div>
    <div>
      <p className="text-sm text-gray-400 font-medium">{label}</p>
      <p className="text-2xl font-bold">{value}</p>
    </div>
  </div>
);

const Dashboard = () => {
    const [meetings, setMeetings] = useState<any[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [editingFile, setEditingFile] = useState<{ name: string, newName: string } | null>(null);

    const fetchMeetings = async () => {
        try {
            const response = await axios.get('/api/meetings');
            setMeetings(response.data);
        } catch (err) {
            setError('회의 목록을 불러오지 못했습니다.');
            console.error(err);
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        fetchMeetings();
    }, []);

    const handleRename = async (oldName: string, newName: string) => {
        if (!newName || oldName === newName) {
            setEditingFile(null);
            return;
        }

        try {
            await axios.post(`/api/meetings/${oldName}/rename`, { new_name: newName });
            setEditingFile(null);
            fetchMeetings();
        } catch (err) {
            console.error("Rename failed", err);
            alert("파일 이름 변경에 실패했습니다.");
        }
    };

    if (loading) return (
        <div className="flex flex-col items-center justify-center h-full space-y-4">
            <div className="animate-spin rounded-full h-12 w-12 border-t-2 border-b-2 border-blue-500"></div>
            <p className="text-gray-400 animate-pulse">회의 목록 불러오는 중...</p>
        </div>
    );

    if (error) return (
        <div className="bg-red-900/20 border border-red-500/50 p-6 rounded-2xl text-center">
            <p className="text-red-400">{error}</p>
            <button 
                onClick={() => window.location.reload()} 
                className="mt-4 text-sm font-medium text-red-400 hover:text-red-300 underline"
            >
                다시 시도
            </button>
        </div>
    );

    // Deriving some stats for visual interest
    const totalMeetings = meetings.length;
    const totalSizeMB = meetings.reduce((acc: number, cur: any) => acc + (cur.size || 0), 0) / (1024 * 1024);

    return (
        <div className="max-w-6xl mx-auto space-y-10 animate-in fade-in duration-700">
            {/* Header section */}
            <header className="flex flex-col md:flex-row md:items-center justify-between gap-4">
                <div>
                    <h1 className="text-4xl font-extrabold tracking-tight">대시보드</h1>
                    <p className="text-gray-400 mt-1">로컬 회의 기록 및 AI 요약을 한눈에 관리하세요.</p>
                </div>
                <Link 
                    to="/record" 
                    className="inline-flex items-center justify-center px-6 py-3 bg-blue-600 hover:bg-blue-500 text-white font-semibold rounded-xl shadow-lg shadow-blue-900/20 transition-all active:scale-95 group"
                >
                    <Mic className="mr-2 group-hover:animate-pulse" size={20} />
                    새 회의 시작
                </Link>
            </header>

            {/* Stats Grid */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                <StatCard 
                    icon={FileAudio} 
                    label="총 회의 수" 
                    value={`${totalMeetings}개`} 
                    colorClass="bg-blue-500/10 text-blue-500" 
                />
                <StatCard 
                    icon={Clock} 
                    label="최근 기록" 
                    value={meetings[0] ? format(new Date(meetings[0].created_at * 1000), 'p') : '-'} 
                    colorClass="bg-purple-500/10 text-purple-500" 
                />
                <StatCard 
                    icon={Calendar} 
                    label="저장 공간" 
                    value={`${totalSizeMB.toFixed(1)} MB`} 
                    colorClass="bg-emerald-500/10 text-emerald-500" 
                />
            </div>
            
            {/* Recent Recordings table shell */}
            <div className="bg-gray-900 border border-gray-800 rounded-2xl shadow-xl overflow-hidden">
                <div className="px-8 py-6 border-b border-gray-800 flex items-center justify-between">
                    <h2 className="text-xl font-bold">최근 회의 기록</h2>
                    <span className="text-xs bg-gray-800 text-gray-400 px-3 py-1 rounded-full border border-gray-700">
                        {totalMeetings}개의 기록
                    </span>
                </div>
                
                {meetings.length === 0 ? (
                    <div className="p-16 text-center space-y-4">
                        <div className="w-16 h-16 bg-gray-800 rounded-2xl flex items-center justify-center mx-auto">
                            <FileAudio className="text-gray-600" size={32} />
                        </div>
                        <p className="text-gray-400">저장된 회의 기록이 없습니다. 첫 번째 회의를 시작해 보세요!</p>
                    </div>
                ) : (
                    <div className="overflow-x-auto">
                        <table className="w-full text-left">
                            <thead className="bg-gray-950 text-gray-500 text-sm uppercase tracking-wider">
                                <tr>
                                    <th className="px-8 py-4 font-semibold">파일명</th>
                                    <th className="px-8 py-4 font-semibold">작성일</th>
                                    <th className="px-8 py-4 font-semibold">용량</th>
                                    <th className="px-8 py-4 text-right">관리</th>
                                </tr>
                            </thead>
                            <tbody className="divide-y divide-gray-800">
                                {meetings.map((meeting: any, index: number) => (
                                    <tr key={index} className="hover:bg-gray-800/30 transition-colors group">
                                        <td className="px-8 py-5">
                                            <div className="flex items-center space-x-3">
                                                <div className="p-2 bg-blue-500/10 rounded-lg text-blue-400 group-hover:bg-blue-500 group-hover:text-white transition-colors">
                                                    <FileAudio size={18} />
                                                </div>
                                                 {editingFile && editingFile.name === meeting.filename ? (
                                                     <div className="flex items-center space-x-1 animate-in slide-in-from-left-2 duration-200">
                                                         <input 
                                                             type="text" 
                                                             value={editingFile.newName}
                                                             onChange={(e) => setEditingFile({ name: editingFile.name, newName: e.target.value })}
                                                             className="bg-gray-800 border border-blue-500 rounded px-3 py-1 text-sm text-white focus:outline-none w-48"
                                                             autoFocus
                                                             onKeyDown={(e) => {
                                                                 if (e.key === 'Enter') handleRename(meeting.filename, editingFile.newName);
                                                                 if (e.key === 'Escape') setEditingFile(null);
                                                             }}
                                                         />
                                                         <button 
                                                             onClick={() => handleRename(meeting.filename, editingFile.newName)}
                                                             className="p-1.5 text-green-500 hover:bg-green-500/10 rounded-lg transition-colors"
                                                         >
                                                             <Check size={16} />
                                                         </button>
                                                         <button 
                                                             onClick={() => setEditingFile(null)}
                                                             className="p-1.5 text-red-500 hover:bg-red-500/10 rounded-lg transition-colors"
                                                         >
                                                             <X size={16} />
                                                         </button>
                                                     </div>
                                                ) : (
                                                    <div className="flex items-center group/name">
                                                        <span className="font-semibold group-hover:text-blue-400 transition-colors">{meeting.filename}</span>
                                                        <button 
                                                            onClick={() => setEditingFile({ name: meeting.filename, newName: meeting.filename.split('.')[0] })}
                                                            className="ml-2 opacity-0 group-hover/name:opacity-100 p-1 text-gray-500 hover:text-blue-400 transition-all"
                                                        >
                                                            <Edit2 size={12} />
                                                        </button>
                                                    </div>
                                                )}
                                            </div>
                                        </td>
                                        <td className="px-8 py-5 text-gray-400">
                                            <div className="flex items-center space-x-2">
                                                <Calendar size={14} className="opacity-50" />
                                                <span>{format(new Date(meeting.created_at * 1000), 'yyyy년 MM월 dd일')}</span>
                                            </div>
                                        </td>
                                        <td className="px-8 py-5 text-gray-400">
                                            {(meeting.size / 1024 / 1024).toFixed(2)} MB
                                        </td>
                                        <td className="px-8 py-5 text-right">
                                            <Link 
                                                to={`/editor/${meeting.filename}`}
                                                className="inline-flex items-center px-4 py-2 bg-gray-800 hover:bg-gray-700 text-blue-400 font-medium rounded-lg text-sm transition-all shadow-sm"
                                            >
                                                기록 보기
                                            </Link>
                                        </td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                )}
            </div>
        </div>
    );
};

export default Dashboard;
