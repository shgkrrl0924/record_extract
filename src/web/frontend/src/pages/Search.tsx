import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import axios from 'axios';
import { Search as SearchIcon, Calendar, User, ArrowRight, MessageSquare } from 'lucide-react';
import { cn } from '@/lib/utils';

const Search = () => {
    const [query, setQuery] = useState('');
    const [results, setResults] = useState<any[]>([]);
    const [loading, setLoading] = useState(false);

    const handleSearch = async (e: React.FormEvent) => {
        e.preventDefault();
        if (!query.trim()) return;

        setLoading(true);
        try {
            const response = await axios.get(`/api/search?q=${encodeURIComponent(query)}`);
            setResults(response.data);
        } catch (err) {
            console.error(err);
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="max-w-4xl mx-auto space-y-8 animate-in fade-in slide-in-from-bottom-4 duration-700">
            {/* Search Header */}
            <div className="text-center space-y-4">
                <h1 className="text-4xl font-extrabold tracking-tight bg-gradient-to-r from-white to-gray-500 bg-clip-text text-transparent italic">
                    Universal Search
                </h1>
                <p className="text-gray-500 max-w-lg mx-auto">
                    모든 회의 대화 기록에서 필요한 정보를 시맨틱 검색으로 찾아보세요.
                </p>
            </div>

            {/* Search Bar */}
            <form onSubmit={handleSearch} className="relative group">
                <div className="absolute -inset-1 bg-gradient-to-r from-blue-600 to-purple-600 rounded-2xl blur opacity-25 group-focus-within:opacity-50 transition duration-1000"></div>
                <div className="relative flex items-center bg-gray-950 border border-gray-900 rounded-2xl overflow-hidden shadow-2xl">
                    <SearchIcon className="ml-5 text-gray-500" size={20} />
                    <input 
                        type="text" 
                        value={query}
                        onChange={(e) => setQuery(e.target.value)}
                        placeholder="기억나지 않는 회의 내용을 질문해 보세요... (예: '지난주 디자인 결정 사항')"
                        className="flex-grow px-4 py-5 bg-transparent text-white focus:outline-none placeholder:text-gray-700 font-medium"
                    />
                    <button 
                        type="submit"
                        disabled={loading}
                        className="mr-2 px-8 py-3 bg-blue-600 hover:bg-blue-500 disabled:bg-gray-800 rounded-xl font-bold transition-all"
                    >
                        {loading ? '검색 중...' : 'Search'}
                    </button>
                </div>
            </form>

            {/* Results */}
            <div className="space-y-4">
                {results.length > 0 ? (
                    results.map((res, i) => (
                        <Link 
                            key={i} 
                            to={`/editor/${res.meeting_id}`}
                            className="block p-6 bg-gray-900/30 hover:bg-gray-800/40 border border-gray-800/50 rounded-2xl transition-all group hover:scale-[1.01] hover:border-blue-500/30"
                        >
                            <div className="flex justify-between items-start mb-4">
                                <div className="flex items-center space-x-3">
                                    <div className="w-10 h-10 rounded-xl bg-gray-800 flex items-center justify-center text-purple-400">
                                        <MessageSquare size={18} />
                                    </div>
                                    <div>
                                        <h3 className="font-bold text-gray-200 group-hover:text-blue-400 transition-colors uppercase tracking-wider text-xs">
                                            {res.meeting_id}
                                        </h3>
                                        <div className="flex items-center text-[10px] text-gray-500 space-x-3 mt-1">
                                            <span className="flex items-center"><Calendar size={10} className="mr-1" /> {res.date}</span>
                                            <span className="flex items-center"><User size={10} className="mr-1" /> {res.speaker}</span>
                                        </div>
                                    </div>
                                </div>
                                <div className="text-[10px] font-mono text-gray-600 bg-gray-950 px-2 py-1 rounded border border-gray-800">
                                    Score: {Math.round(res.score * 100)}%
                                </div>
                            </div>
                            <p className="text-gray-400 text-sm leading-relaxed line-clamp-2 italic italic opacity-80">
                                "...{res.text}..."
                            </p>
                            <div className="mt-4 flex items-center text-xs font-bold text-blue-500 opacity-0 group-hover:opacity-100 transition-opacity">
                                전체 대화 바로가기 <ArrowRight size={14} className="ml-1" />
                            </div>
                        </Link>
                    ))
                ) : !loading && query && (
                    <div className="text-center py-20 text-gray-600 italic">
                        검색 결과가 없습니다. 다른 키워드로 시도해 보세요.
                    </div>
                )}
            </div>
        </div>
    );
};

export default Search;
