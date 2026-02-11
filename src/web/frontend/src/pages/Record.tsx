import React, { useState, useRef, useEffect } from 'react';
import { Mic, Square, Loader } from 'lucide-react';
import { cn } from '@/lib/utils';

const Record = () => {
    const [isRecording, setIsRecording] = useState(false);
    const [status, setStatus] = useState<'idle' | 'connecting' | 'recording' | 'error'>('idle');
    const [timer, setTimer] = useState(0);
    const ws = useRef<WebSocket | null>(null);
    const mediaRecorder = useRef<MediaRecorder | null>(null);
    const timerRef = useRef<number | null>(null);

    useEffect(() => {
        if (isRecording) {
            timerRef.current = window.setInterval(() => {
                setTimer(prev => prev + 1);
            }, 1000);
        } else {
            if (timerRef.current) clearInterval(timerRef.current);
            setTimer(0);
        }
        return () => {
            if (timerRef.current) clearInterval(timerRef.current);
        };
    }, [isRecording]);

    const formatTime = (seconds: number) => {
        const mins = Math.floor(seconds / 60);
        const secs = seconds % 60;
        return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
    };

    const startRecording = async () => {
        try {
            setStatus('connecting');
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            
            const socketProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
            const socketUrl = `${socketProtocol}//${window.location.host}/ws/audio`;

            ws.current = new WebSocket(socketUrl);

            ws.current.onopen = () => {
                setStatus('recording');
                setIsRecording(true);
                
                mediaRecorder.current = new MediaRecorder(stream, { mimeType: 'audio/webm' });
                
                mediaRecorder.current.ondataavailable = (event) => {
                    if (event.data.size > 0 && ws.current?.readyState === WebSocket.OPEN) {
                        ws.current.send(event.data);
                    }
                };

                mediaRecorder.current.start(500); // 500ms chunks for balance
            };

            ws.current.onerror = (error) => {
                console.error('WebSocket error:', error);
                setStatus('error');
            };
            
            ws.current.onclose = () => {
                if (isRecording) stopRecording();
            };

        } catch (err) {
            console.error('Error accessing microphone:', err);
            setStatus('error');
            alert('마이크 접근 권한이 필요합니다.');
        }
    };

    const stopRecording = () => {
        if (mediaRecorder.current && mediaRecorder.current.state !== 'inactive') {
            mediaRecorder.current.stop();
            mediaRecorder.current.stream.getTracks().forEach(track => track.stop());
        }
        
        if (ws.current) {
            ws.current.close();
        }

        setIsRecording(false);
        setStatus('idle');
    };

    return (
        <div className="max-w-4xl mx-auto h-[calc(100vh-160px)] flex flex-col items-center justify-center space-y-12 animate-in zoom-in duration-500">
            <div className="text-center space-y-4">
                <h1 className="text-5xl font-black tracking-tighter bg-gradient-to-b from-white to-gray-500 bg-clip-text text-transparent">
                    새 회의 녹음
                </h1>
                <p className="text-gray-400 text-lg">실시간으로 오디오를 스트리밍하여 분석합니다.</p>
            </div>

            <div className="relative group">
                {/* Visualizer Ring */}
                <div className={cn(
                    "absolute -inset-8 rounded-full blur-2xl transition-all duration-1000 opacity-20",
                    isRecording ? "bg-red-500 animate-pulse" : "bg-blue-500 opacity-0 group-hover:opacity-10"
                )}></div>
                
                {/* Main Mic Button */}
                <button
                    onClick={isRecording ? stopRecording : startRecording}
                    disabled={status === 'connecting'}
                    className={cn(
                        "relative z-10 w-48 h-48 rounded-full flex flex-col items-center justify-center transition-all duration-500 border-8 shadow-2xl active:scale-95 disabled:opacity-50",
                        isRecording 
                            ? "bg-red-950/20 border-red-500 text-red-500 hover:bg-red-900/30" 
                            : "bg-gray-900 border-blue-600 text-blue-500 hover:border-blue-400 hover:scale-105"
                    )}
                >
                    {status === 'connecting' ? (
                        <Loader className="animate-spin" size={64} />
                    ) : isRecording ? (
                        <>
                            <Square size={64} fill="currentColor" className="mb-2" />
                            <span className="text-xl font-bold font-mono">{formatTime(timer)}</span>
                        </>
                    ) : (
                        <Mic size={64} className="group-hover:animate-bounce" />
                    )}
                </button>
            </div>

            <div className="w-full max-w-md bg-gray-900/50 backdrop-blur-md border border-gray-800 p-8 rounded-3xl text-center space-y-6">
                <div className="space-y-1">
                    <p className={cn(
                        "text-2xl font-bold tracking-tight",
                        status === 'recording' ? "text-red-500" : "text-white"
                    )}>
                        {status === 'idle' && '준비됨'}
                        {status === 'connecting' && '서버 연결 중...'}
                        {status === 'recording' && '녹음 중'}
                        {status === 'error' && <span className="text-red-500">오류 발생</span>}
                    </p>
                    <p className="text-gray-500 font-medium">
                        {status === 'recording' ? '데이터가 안전하게 로컬로 전송되고 있습니다.' : '버튼을 눌러 녹음을 시작하세요.'}
                    </p>
                </div>

                {isRecording && (
                    <div className="flex justify-center space-x-2">
                        {[1, 2, 3].map(i => (
                            <div 
                                key={i}
                                className="w-1.5 h-1.5 bg-red-500 rounded-full animate-bounce"
                                style={{ animationDelay: `${i * 0.15}s` }}
                            ></div>
                        ))}
                    </div>
                )}
            </div>
        </div>
    );
};

export default Record;
