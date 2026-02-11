import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { Save, Info, Plus, Trash2 } from 'lucide-react';

const Settings = () => {
    const [vocabulary, setVocabulary] = useState('');
    const [saving, setSaving] = useState(false);
    const [message, setMessage] = useState<{ type: 'success' | 'error', text: string } | null>(null);

    useEffect(() => {
        const fetchVocab = async () => {
            try {
                const response = await axios.get('/api/settings/vocabulary');
                // Backend returns { terms: ["word1", "word2"] }
                // Frontend needs string with newlines
                const terms = response.data.terms || [];
                setVocabulary(terms.join('\n'));
            } catch (err) {
                console.error('Failed to fetch vocabulary', err);
            }
        };
        fetchVocab();
    }, []);

    const handleSave = async () => {
        setSaving(true);
        setMessage(null);
        try {
            // Frontend string -> Backend list
            const terms = vocabulary.split('\n').map(t => t.trim()).filter(t => t.length > 0);
            await axios.post('/api/settings/vocabulary', { terms });
            setMessage({ type: 'success', text: '설정이 성공적으로 저장되었습니다.' });
        } catch (err) {
            setMessage({ type: 'error', text: '저장 중 오류가 발생했습니다.' });
        } finally {
            setSaving(false);
        }
    };

    return (
        <div className="max-w-3xl mx-auto space-y-10 animate-in fade-in duration-500">
            <div>
                <h1 className="text-4xl font-extrabold tracking-tight">환경 설정</h1>
                <p className="text-gray-400 mt-1">애플리케이션의 동작 방식을 사용자 지정합니다.</p>
            </div>

            <div className="bg-gray-900 border border-gray-800 rounded-3xl overflow-hidden shadow-xl">
                <div className="p-8 border-b border-gray-800">
                    <h2 className="text-xl font-bold flex items-center">
                        <Plus className="mr-3 text-blue-500" />
                        사용자 지정 단어장
                    </h2>
                    <p className="text-sm text-gray-500 mt-2">
                        전문 용어나 고유 명사를 등록하여 AI 인식률을 높일 수 있습니다. (줄바꿈으로 구분)
                    </p>
                </div>

                <div className="p-8 space-y-6">
                    <textarea 
                        value={vocabulary}
                        onChange={(e) => setVocabulary(e.target.value)}
                        placeholder="예: 마이크로소프트&#10;쿠버네티스&#10;안티그래비티"
                        className="w-full h-64 bg-gray-950 border border-gray-800 rounded-2xl p-6 text-gray-200 focus:ring-2 focus:ring-blue-500 focus:border-transparent transition-all outline-none resize-none font-mono"
                    />

                    <div className="flex items-center justify-between">
                        <div className="flex items-center text-xs text-gray-500 bg-gray-800/50 px-4 py-2 rounded-full">
                            <Info size={14} className="mr-2" />
                            단어장 데이터는 로컬 `data/vocabulary.txt`에 저장됩니다.
                        </div>
                        
                        <button 
                            onClick={handleSave}
                            disabled={saving}
                            className="flex items-center px-8 py-3 bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white font-bold rounded-xl transition-all active:scale-95 shadow-lg shadow-blue-900/20"
                        >
                            <Save size={18} className="mr-2" />
                            {saving ? '저장 중...' : '설정 저장'}
                        </button>
                    </div>

                    {message && (
                        <div className={`p-4 rounded-xl text-sm font-medium animate-in slide-in-from-top-2 ${
                            message.type === 'success' ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20' : 'bg-red-500/10 text-red-400 border border-red-500/20'
                        }`}>
                            {message.text}
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
};

export default Settings;
