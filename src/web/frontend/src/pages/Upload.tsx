import React, { useState, useRef } from 'react';
import axios from 'axios';
import { useNavigate } from 'react-router-dom';
import { UploadCloud, FileAudio, CheckCircle, AlertCircle, Loader2, Cpu, Globe, Zap, BrainCircuit } from 'lucide-react';
import { cn } from '@/lib/utils';

const Upload = () => {
    const navigate = useNavigate();
    const [dragActive, setDragActive] = useState(false);
    const [file, setFile] = useState<File | null>(null);
    const [uploading, setUploading] = useState(false);
    const [progress, setProgress] = useState(0);
    const [error, setError] = useState<string | null>(null);
    const inputRef = useRef<HTMLInputElement>(null);
    const [selectedModel, setSelectedModel] = useState("auto");

    const models = [
        { id: "auto", name: "Auto (Online: Gemini / Offline: Llama)", icon: <Zap size={16} /> },
        { id: "gemini-3-pro-preview", name: "Gemini 3 Pro (Online)", icon: <Globe size={16} /> },
        { id: "llama3.1:8b", name: "Llama 3.1 (Local)", icon: <Cpu size={16} /> },
        { id: "deepseek-r1:8b", name: "DeepSeek R1 (Local)", icon: <BrainCircuit size={16} /> },
        { id: "gemma3:12b", name: "Gemma 3 (Local)", icon: <Zap size={16} /> },
    ];

    const handleDrag = (e: React.DragEvent) => {
        e.preventDefault();
        e.stopPropagation();
        if (e.type === "dragenter" || e.type === "dragover") {
            setDragActive(true);
        } else if (e.type === "dragleave") {
            setDragActive(false);
        }
    };

    const handleDrop = (e: React.DragEvent) => {
        e.preventDefault();
        e.stopPropagation();
        setDragActive(false);
        
        if (e.dataTransfer.files && e.dataTransfer.files[0]) {
            validateAndSetFile(e.dataTransfer.files[0]);
        }
    };

    const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
        e.preventDefault();
        if (e.target.files && e.target.files[0]) {
            validateAndSetFile(e.target.files[0]);
        }
    };

    const validateAndSetFile = (file: File) => {
        const validTypes = ['audio/wav', 'audio/mp3', 'audio/mpeg', 'audio/webm', 'audio/x-m4a', 'video/mp4', 'video/webm'];
        // Simple extension check as fallback
        const validExtensions = ['.wav', '.mp3', '.webm', '.m4a', '.mp4'];
        const ext = file.name.substring(file.name.lastIndexOf('.')).toLowerCase();
        
        if (validTypes.includes(file.type) || validExtensions.includes(ext)) {
            setFile(file);
            setError(null);
        } else {
            setError("지원되지 않는 파일 형식입니다. (MP4, WAV, MP3, WEBM, M4A 지원)");
            setFile(null);
        }
    };

    const handleUpload = async () => {
        if (!file) return;

        setUploading(true);
        setProgress(0);
        setError(null);

        const formData = new FormData();
        formData.append("file", file);
        if (selectedModel) {
            formData.append("model_name", selectedModel);
        }

        try {
            const response = await axios.post('/api/upload/', formData, {
                headers: {
                    'Content-Type': 'multipart/form-data',
                },
                onUploadProgress: (progressEvent) => {
                    if (progressEvent.total) {
                        const percent = Math.round((progressEvent.loaded * 100) / progressEvent.total);
                        setProgress(percent);
                    }
                },
            });

            if (response.data.status === 'success') {
                // Navigate to dashboard or editor after short delay
                setTimeout(() => {
                    navigate('/');
                }, 1500);
            }
        } catch (err: any) {
            console.error('Upload failed', err);
            setError(err.response?.data?.detail || "업로드 중 오류가 발생했습니다.");
            setUploading(false);
        }
    };

    return (
        <div className="max-w-3xl mx-auto space-y-8 animate-in fade-in duration-500">
            <div>
                <h1 className="text-4xl font-extrabold tracking-tight">파일 업로드</h1>
                <p className="text-gray-400 mt-1">기존 회의 녹음 파일(MP4, WAV 등)을 업로드하여 분석합니다.</p>
            </div>

            <div 
                className={cn(
                    "relative border-2 border-dashed rounded-3xl p-12 text-center transition-all duration-300",
                    dragActive ? "border-blue-500 bg-blue-500/10 scale-[1.02]" : "border-gray-800 bg-gray-900/50 hover:bg-gray-900",
                    uploading ? "opacity-50 pointer-events-none" : ""
                )}
                onDragEnter={handleDrag}
                onDragLeave={handleDrag}
                onDragOver={handleDrag}
                onDrop={handleDrop}
            >
                <input 
                    ref={inputRef}
                    type="file" 
                    className="hidden" 
                    onChange={handleChange}
                    accept=".mp4,.wav,.mp3,.webm,.m4a"
                />

                {!file ? (
                    <div className="flex flex-col items-center space-y-4">
                        <div className="w-20 h-20 bg-gray-800 rounded-full flex items-center justify-center text-gray-400 mb-2">
                            <UploadCloud size={40} />
                        </div>
                        <h3 className="text-xl font-bold text-gray-200">파일을 드래그하거나 클릭하여 선택</h3>
                        <p className="text-sm text-gray-500">
                            MP4, WAV, MP3, M4A, WEBM 지원 (최대 2GB)
                        </p>
                        <button 
                            onClick={() => inputRef.current?.click()}
                            className="px-6 py-2 bg-blue-600 hover:bg-blue-500 text-white font-bold rounded-xl transition-all mt-4"
                        >
                            파일 선택
                        </button>
                    </div>
                ) : (
                    <div className="flex flex-col items-center space-y-6">
                        <div className="w-20 h-20 bg-blue-600/20 text-blue-400 rounded-full flex items-center justify-center mb-2 animate-bounce">
                            <FileAudio size={40} />
                        </div>
                        <div>
                            <h3 className="text-xl font-bold text-gray-200">{file.name}</h3>
                            <p className="text-sm text-gray-500">{(file.size / (1024 * 1024)).toFixed(2)} MB</p>
                        </div>
                        
                        {!uploading ? (
                            <div className="flex space-x-3">
                                <button 
                                    onClick={() => setFile(null)}
                                    className="px-6 py-2 bg-gray-800 hover:bg-gray-700 text-gray-300 font-bold rounded-xl transition-all"
                                >
                                    취소
                                </button>
                                <button 
                                    onClick={handleUpload}
                                    className="px-8 py-2 bg-blue-600 hover:bg-blue-500 text-white font-bold rounded-xl transition-all shadow-lg shadow-blue-900/20"
                                >
                                    분석 시작
                                </button>
                            </div>
                        ) : (
                            <div className="w-full max-w-sm space-y-2">
                                <div className="flex justify-between text-xs text-gray-400 uppercase font-bold tracking-wider">
                                    <span>Uploading...</span>
                                    <span>{progress}%</span>
                                </div>
                                <div className="w-full h-2 bg-gray-800 rounded-full overflow-hidden">
                                    <div 
                                        className="h-full bg-blue-500 transition-all duration-300 ease-out"
                                        style={{ width: `${progress}%` }}
                                    ></div>
                                </div>
                                {progress === 100 && (
                                    <p className="text-center text-sm text-green-400 mt-2 flex items-center justify-center animate-pulse">
                                        <Loader2 size={14} className="mr-2 animate-spin" />
                                        PDF 변환 및 분석 준비 중...
                                    </p>
                                )}
                            </div>
                        )}
                    </div>
                )}
            </div>

            {/* Model Selection Dropdown */}
            {!uploading && (
                <div className="bg-gray-900/50 border border-gray-800 rounded-2xl p-6 space-y-4 animate-in fade-in slide-in-from-bottom-4 duration-700 delay-200">
                    <div className="flex items-center justify-between">
                        <div>
                            <h3 className="text-lg font-bold text-gray-200 flex items-center">
                                <BrainCircuit size={20} className="mr-2 text-blue-400" />
                                AI 모델 선택
                            </h3>
                            <p className="text-xs text-gray-500 mt-1">분석에 사용할 인공지능 모델을 선택하세요.</p>
                        </div>
                    </div>
                    
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                        {models.map((model) => (
                            <button
                                key={model.id}
                                onClick={() => setSelectedModel(model.id)}
                                className={cn(
                                    "flex items-center p-3 rounded-xl border transition-all text-left",
                                    selectedModel === model.id 
                                        ? "bg-blue-600/10 border-blue-500 text-blue-400 shadow-[0_0_15px_rgba(59,130,246,0.1)]" 
                                        : "bg-gray-800/30 border-gray-800 text-gray-400 hover:border-gray-700"
                                )}
                            >
                                <div className={cn(
                                    "w-8 h-8 rounded-lg flex items-center justify-center mr-3",
                                    selectedModel === model.id ? "bg-blue-600 text-white" : "bg-gray-800 text-gray-500"
                                )}>
                                    {model.icon}
                                </div>
                                <span className="text-sm font-medium">{model.name}</span>
                            </button>
                        ))}
                    </div>
                </div>
            )}

            {error && (
                <div className="flex items-center p-4 bg-red-500/10 border border-red-500/20 rounded-xl text-red-400 animate-in slide-in-from-top-2">
                    <AlertCircle size={20} className="mr-3 flex-shrink-0" />
                    <span className="font-medium">{error}</span>
                </div>
            )}

            <div className="grid grid-cols-1 md:grid-cols-3 gap-6 text-sm text-gray-500">
                <div className="bg-gray-900/30 p-4 rounded-xl border border-gray-800/50">
                    <strong className="block text-gray-300 mb-1">🎯 자동 변환</strong>
                    MP4 동영상 파일도 자동으로 오디오만 추출하여 분석합니다.
                </div>
                <div className="bg-gray-900/30 p-4 rounded-xl border border-gray-800/50">
                    <strong className="block text-gray-300 mb-1">⚡ 백그라운드 처리</strong>
                    업로드 후 분석은 서버에서 진행되며, 완료되면 대시보드에 나타납니다.
                </div>
                <div className="bg-gray-900/30 p-4 rounded-xl border border-gray-800/50">
                    <strong className="block text-gray-300 mb-1">🔒 안전한 저장</strong>
                    모든 파일은 로컬 서버에 안전하게 저장됩니다.
                </div>
            </div>
        </div>
    );
};

export default Upload;
