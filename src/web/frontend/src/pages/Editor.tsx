import React, { useState, useEffect, useRef, useCallback } from 'react';
import { useParams, Link, useNavigate } from 'react-router-dom';
import axios from 'axios';
import { 
    ArrowLeft, Save, Share2, FileText, LayoutList, 
    User, Edit2, Check, X, Search, Quote, RefreshCw,
    ChevronLeft
} from 'lucide-react';
import { cn } from '@/lib/utils';

interface TranscriptSegment {
    speaker: string;
    text: string;
    start?: number;
    end?: number;
}

const Editor = () => {
    const { filename } = useParams();
    
    // 1. All State and Refs declarations first
    const [audioFilename, setAudioFilename] = useState<string>("");
    const [transcript, setTranscript] = useState<TranscriptSegment[]>([]);
    const [summary, setSummary] = useState('');
    const [loading, setLoading] = useState(true);
    const [editingSpeaker, setEditingSpeaker] = useState<{index: number, name: string} | null>(null);
    const [highlightedSegment, setHighlightedSegment] = useState<number | null>(null);
    const [showShareModal, setShowShareModal] = useState(false);
    const [copySuccess, setCopySuccess] = useState<'notion' | 'kakao' | 'mattermost' | null>(null);
    const [saveStatus, setSaveStatus] = useState<'idle' | 'saving' | 'saved' | 'error'>('idle');
    const [searchQuery, setSearchQuery] = useState('');
    const [reSummarizing, setReSummarizing] = useState(false);
    const [showExportMenu, setShowExportMenu] = useState(false);
    
    // Resizable Layout State
    const [summaryWidth, setSummaryWidth] = useState(400);
    const [isResizing, setIsResizing] = useState(false);
    
    // Audio & Waveform State
    const [isPlaying, setIsPlaying] = useState(false);
    const [currentTime, setCurrentTime] = useState(0);
    const [duration, setDuration] = useState(0);
    const [waveformData, setWaveformData] = useState<number[]>([]);
    // const [hoverX, setHoverX] = useState<number | null>(null); // REMOVED
    const [isDragging, setIsDragging] = useState(false);
    
    const [isSidebarOpen, setIsSidebarOpen] = useState(true);
    const [isRenaming, setIsRenaming] = useState(false);
    const [newMeetingName, setNewMeetingName] = useState("");
    const navigate = useNavigate();

    // Refs
    const transcriptRefs = useRef<(HTMLDivElement | null)[]>([]);
    const audioRef = useRef<HTMLAudioElement>(null);
    const canvasRef = useRef<HTMLCanvasElement>(null);
    const summaryRef = useRef<HTMLDivElement>(null);

    const isSummaryError = summary.startsWith('Error') || /model.*not found/i.test(summary);

// Helper: Speaker Colors (Moved outside component for stability)
const SPEAKER_COLORS = [
    '#60a5fa', // blue-400 (DEFAULT)
    '#f87171', // red-400
    '#34d399', // emerald-400
    '#fbbf24', // amber-400
    '#a78bfa', // violet-400
    '#f472b6', // pink-400
    '#22d3ee', // cyan-400
    '#fb923c', // orange-400
];

const getSpeakerColor = (speakerName: string) => {
    if (!speakerName) return SPEAKER_COLORS[0];
    // unknown_N pattern
    const match = speakerName.match(/unknown_(\d+)/i);
    if (match) {
        const n = parseInt(match[1]);
        return SPEAKER_COLORS[(n - 1) % SPEAKER_COLORS.length];
    }
    // Hash for others
    let hash = 0;
    for (let i = 0; i < speakerName.length; i++) {
        hash = speakerName.charCodeAt(i) + ((hash << 5) - hash);
    }
    return SPEAKER_COLORS[Math.abs(hash) % SPEAKER_COLORS.length];
};

const TranscriptItem = React.memo(({ 
    segment, 
    highlightedSegment, 
    editingSpeaker, 
    onRename, 
    onSetEditingSpeaker, 
    onRef 
}: {
    segment: TranscriptSegment & { index: number };
    highlightedSegment: number | null;
    editingSpeaker: {index: number, name: string} | null;
    onRename: (old: string, newName: string) => void;
    onSetEditingSpeaker: (val: {index: number, name: string} | null) => void;
    onRef: (el: HTMLDivElement | null, index: number) => void;
}) => {
    const { speaker, text, index: i } = segment;
    const [localName, setLocalName] = useState(speaker || "Unknown");

    // Sync local state when editing starts
    useEffect(() => {
        if (editingSpeaker?.index === i) {
            setLocalName(editingSpeaker.name);
        }
    }, [editingSpeaker, i]);

    const handleSave = () => {
        onRename(speaker || "Unknown", localName);
    };

    return (
        <div 
            ref={(el) => onRef(el, i)}
            className={cn(
                "flex flex-col space-y-1 transition-all duration-300 px-3 py-1 rounded-xl border border-transparent",
                highlightedSegment === i ? (
                    "bg-blue-600/30 border-blue-500/50 scale-[1.01] shadow-[0_0_20px_rgba(37,99,235,0.4)] z-10 transition-all duration-300"
                ) : (
                    "hover:bg-[rgba(17,24,39,0.3)] border-transparent"
                )
            )}
        >
            <div className="flex items-center justify-between">
                <div className="flex items-center group">
                    <div className="w-8 h-8 rounded-lg bg-gray-800 flex items-center justify-center mr-3 text-blue-400 border border-gray-700">
                        <User size={14} />
                    </div>
                    {editingSpeaker?.index === i ? (
                        <div className="flex items-center space-x-1 animate-in fade-in zoom-in duration-200">
                            <input 
                                type="text" 
                                value={localName}
                                onChange={(e) => setLocalName(e.target.value)}
                                onKeyDown={(e) => {
                                    if (e.key === 'Enter') handleSave();
                                    if (e.key === 'Escape') onSetEditingSpeaker(null);
                                }}
                                className="bg-gray-800 border border-blue-500 rounded px-2 py-0.5 text-xs text-white focus:outline-none"
                                autoFocus
                            />
                            <button 
                                onClick={handleSave}
                                className="p-1 text-green-500 hover:bg-green-500/10 rounded"
                            >
                                <Check size={14} />
                            </button>
                            <button 
                                onClick={() => onSetEditingSpeaker(null)}
                                className="p-1 text-red-500 hover:bg-red-500/10 rounded"
                            >
                                <X size={14} />
                            </button>
                        </div>
                    ) : (
                        <div className="flex items-center">
                            <span className="text-xs font-bold font-mono uppercase tracking-widest" style={{ color: getSpeakerColor(speaker || "Unknown") }}>{speaker || "Unknown"}</span>
                            <span className="ml-2 text-[10px] font-mono text-gray-500 opacity-60">[{formatTime(segment.start || 0)}]</span>
                            <button 
                                onClick={() => onSetEditingSpeaker({index: i, name: speaker || "Unknown"})}
                                className="ml-2 opacity-0 group-hover:opacity-100 transition-opacity p-1 text-gray-500 hover:text-gray-300"
                            >
                                <Edit2 size={10} />
                            </button>
                        </div>
                    )}
                </div>
                <span className="text-[10px] font-mono text-gray-600">#{i}</span>
            </div>
            <p className="text-sm text-gray-300 leading-relaxed font-light pl-11">
                {text}
            </p>
        </div>
    );
});

    // 1. Fetch Data
    useEffect(() => {
        const fetchData = async () => {
            if (!filename) return;
            setLoading(true);
            try {
                // Fetch Transcript & Metadata
                const transcriptRes = await axios.get(`/api/meetings/${filename}/transcript`);
                setTranscript(transcriptRes.data.transcript || []);
                setSummary(transcriptRes.data.summary || "");
                setAudioFilename(transcriptRes.data.audio_filename || "");
                
                // Fetch Waveform
                try {
                    const waveRes = await axios.get(`/api/meetings/${filename}/waveform`);
                    setWaveformData(waveRes.data.data || []);
                    setDuration(waveRes.data.duration || 0);
                } catch (wErr) {
                    console.error("Waveform unavailable or processing", wErr);
                    // Non-critical, just empty waveform
                }
                
            } catch (err) {
                console.error("Failed to fetch meeting data", err);
                setSummary("Error loading meeting data. Please try again.");
            } finally {
                setLoading(false);
            }
        };

        fetchData();
    }, [filename]);

    // Draw Waveform
    useEffect(() => {
        const canvas = canvasRef.current;
        if (!canvas || waveformData.length === 0) return;

        const ctx = canvas.getContext('2d');
        if (!ctx) return;

        // Resize canvas
        const dpr = window.devicePixelRatio || 1;
        const rect = canvas.getBoundingClientRect();
        
        canvas.width = rect.width * dpr;
        canvas.height = rect.height * dpr;
        
        ctx.scale(dpr, dpr);
        ctx.clearRect(0, 0, rect.width, rect.height);
        
        const barWidth = rect.width / waveformData.length;
        const gap = 1;
        const actualBarWidth = Math.max(1, barWidth - gap);
        const centerY = rect.height / 2;
        const totalDuration = duration || 1; // avoid divide by zero

        // 1. Draw Bars
        waveformData.forEach((val, i) => {
            const x = i * barWidth;
            const barHeight = Math.max(2, val * rect.height * 0.8); 
            
            // Determine time for this bar
            const barTime = (i / waveformData.length) * totalDuration;
            
            // Find speaker at this time
            // Simple linear search is okay for small transcript size (avg < 500 segments)
            // For larger, we could optimize, but keep it simple for now.
            const segment = transcript.find(s => 
                (s.start !== undefined && s.end !== undefined) && 
                (barTime >= s.start && barTime <= s.end)
            );
            
            const baseColor = segment ? getSpeakerColor(segment.speaker) : SPEAKER_COLORS[0];

            // Opacity based on loudness
            ctx.globalAlpha = 0.5 + (val * 0.5);
            ctx.fillStyle = baseColor;
            
            ctx.beginPath();
            ctx.roundRect(x, centerY - barHeight / 2, actualBarWidth, barHeight, 2);
            ctx.fill();
        });
        
        ctx.globalAlpha = 1.0;

        // 2. Draw Time Labels (Grid)
        ctx.fillStyle = "rgba(255, 255, 255, 0.3)";
        ctx.font = "10px monospace";
        ctx.textAlign = "center";
        
        // Draw every 1 minute or 30s depending on duration
        const interval = totalDuration > 300 ? 60 : 30; // 60s or 30s
        for (let t = 0; t < totalDuration; t += interval) {
            if (t === 0) continue; // skip 0
            const x = (t / totalDuration) * rect.width;
            // Draw tick line
            ctx.fillRect(x, rect.height - 10, 1, 10);
            // Draw text
            ctx.fillText(formatTime(t), x, rect.height - 12);
        }

    }, [waveformData, isSidebarOpen, transcript, duration]); 

    // 3. Handlers
    // const [tooltip, setTooltip] = useState<{x: number, time: number, speaker: string} | null>(null); // REMOVED for performance
    // const [hoverX, setHoverX] = useState<number | null>(null); // REMOVED for performance

    // Refs for direct DOM manipulation (Performance optimization)
    const hoverLineRef = useRef<HTMLDivElement>(null);
    const tooltipRef = useRef<HTMLDivElement>(null);
    const tooltipTextRef = useRef<HTMLSpanElement>(null);
    const tooltipSpeakerColorRef = useRef<HTMLDivElement>(null);
    const tooltipSpeakerTextRef = useRef<HTMLSpanElement>(null);
    const playheadLineRef = useRef<HTMLDivElement>(null); // Ref for playhead

    // Memoize Speaker Ribbon to prevent re-renders
    const speakerRibbon = React.useMemo(() => {
        return (
            <div className="absolute bottom-0 left-0 right-0 h-1.5 flex opacity-80 pointer-events-none">
                {transcript.map((seg, i) => {
                    if (seg.start === undefined || seg.end === undefined || !duration) return null;
                    const left = (seg.start / duration) * 100;
                    const width = ((seg.end - seg.start) / duration) * 100;
                    return (
                        <div 
                            key={i}
                            className="h-full absolute"
                            style={{
                                left: `${left}%`,
                                width: `${width}%`,
                                backgroundColor: getSpeakerColor(seg.speaker),
                                opacity: 0.8
                            }}
                        />
                    );
                })}
            </div>
        );
    }, [transcript, duration]);

    // 3. Handlers
    const seekToMouse = (e: MouseEvent | React.MouseEvent<HTMLDivElement>) => {
        if (!audioRef.current || !duration || !canvasRef.current) return;
        const rect = canvasRef.current.getBoundingClientRect();
        const x = Math.max(0, Math.min(e.clientX - rect.left, rect.width));
        const percent = x / rect.width;
        
        const newTime = percent * duration;
        
        // Only update audio time if dragging or clicking (not just hovering)
        if (e.buttons === 1) { 
            audioRef.current.currentTime = newTime;
            // setCurrentTime(newTime); // REMOVED: Triggers re-render. Rely on handleTimeUpdate or direct DOM.
            
            // Update playhead immediately for responsiveness
            if (playheadLineRef.current) {
                playheadLineRef.current.style.left = `${percent * 100}%`;
            }
        }
    };

    const getInfoAtMouse = (e: React.MouseEvent<HTMLDivElement>) => {
         if (!canvasRef.current || !duration) return null;
         const rect = canvasRef.current.getBoundingClientRect();
         const x = e.clientX - rect.left;
         if (x < 0 || x > rect.width) return null;
         
         const time = (x / rect.width) * duration;
         const segment = transcript.find(s => 
             (s.start !== undefined && s.end !== undefined) && 
             (time >= s.start && time <= s.end)
         );
         return {
             x,
             time,
             speaker: segment?.speaker || "Unknown" // or "No Speaker" if really missing
         };
    };

    const handleWaveformMouseDown = (e: React.MouseEvent<HTMLDivElement>) => {
        e.preventDefault(); // Prevent text selection
        setIsDragging(true);
        seekToMouse(e);
        
        // Add global listeners for drag
        document.addEventListener('mousemove', handleGlobalMouseMove);
        document.addEventListener('mouseup', handleGlobalMouseUp);
    };

    const handleGlobalMouseMove = (e: MouseEvent) => {
        if (!canvasRef.current) return;
        seekToMouse(e);
    };

    const handleGlobalMouseUp = () => {
        setIsDragging(false);
        document.removeEventListener('mousemove', handleGlobalMouseMove);
        document.removeEventListener('mouseup', handleGlobalMouseUp);
    };

    const handleWaveformMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
        if (!canvasRef.current || !duration) return;
        
        const rect = canvasRef.current.getBoundingClientRect();
        const x = e.clientX - rect.left;
        
        // Update Hover Line directly
        if (hoverLineRef.current) {
            if (x >= 0 && x <= rect.width) {
                hoverLineRef.current.style.display = 'block';
                hoverLineRef.current.style.left = `${x}px`;
            } else {
                hoverLineRef.current.style.display = 'none';
            }
        }

        // Update Tooltip directly
        if (tooltipRef.current) {
             if (x >= 0 && x <= rect.width) {
                 const time = (x / rect.width) * duration;
                 const info = getInfoAtMouse(e);
                 
                 tooltipRef.current.style.display = 'flex';
                 tooltipRef.current.style.left = `${x}px`;
                 // Prevent tooltip from going off-screen
                 const isRightSide = x > rect.width / 2;
                 tooltipRef.current.style.transform = `translateX(${isRightSide ? '-100%' : '0%'})`;

                 if (tooltipTextRef.current) tooltipTextRef.current.innerText = formatTime(time);
                 
                 if (info && tooltipSpeakerTextRef.current && tooltipSpeakerColorRef.current) {
                     tooltipSpeakerTextRef.current.innerText = info.speaker === "Unknown" ? "화자 미상" : info.speaker;
                     tooltipSpeakerColorRef.current.style.backgroundColor = getSpeakerColor(info.speaker);
                 }
             } else {
                 tooltipRef.current.style.display = 'none';
             }
        }
    };

    const handleWaveformMouseLeave = () => {
        if (hoverLineRef.current) hoverLineRef.current.style.display = 'none';
        if (tooltipRef.current) tooltipRef.current.style.display = 'none';
    };

    const handleRenameSpeaker = React.useCallback(async (oldName: string, newName: string) => {
        if (!newName.trim() || oldName === newName) {
            setEditingSpeaker(null);
            return;
        }
        try {
            console.log(`Renaming speaker from "${oldName}" to "${newName}" in meeting "${filename}"`);
            await axios.post(`/api/meetings/${filename}/rename-speaker`, {
                old_name: oldName,
                new_name: newName
            });
            // Detailed update: replace all occurrences in transcript
            setTranscript(prev => 
                prev.map(s => s.speaker === oldName ? { ...s, speaker: newName } : s)
            );
            setEditingSpeaker(null);
        } catch (err) {
            console.error("Rename failed", err);
            alert("화자 이름 변경에 실패했습니다.");
        }
    }, [filename]);

    const handleTranscriptRef = React.useCallback((el: HTMLDivElement | null, index: number) => {
        transcriptRefs.current[index] = el;
    }, []);

    const handleSave = async () => {
        if (!filename) return;
        setSaveStatus('saving');
        try {
            await axios.patch(`/api/meetings/${filename}/transcript`, {
                transcript,
                summary,
            });
            setSaveStatus('saved');
            setTimeout(() => setSaveStatus('idle'), 2000);
        } catch (err) {
            console.error('Save failed', err);
            setSaveStatus('error');
            setTimeout(() => setSaveStatus('idle'), 3000);
        }
    };

    const handleReSummarize = async () => {
        if (!filename) return;
        setReSummarizing(true);
        try {
            const response = await axios.post(`/api/meetings/${filename}/re-summarize`);
            setSummary(response.data.summary);
        } catch (err) {
            console.error('Re-summarize failed', err);
        } finally {
            setReSummarizing(false);
        }
    };

    const handleRenameMeeting = async () => {
        if (!filename || !newMeetingName.trim()) {
            setIsRenaming(false);
            return;
        }
        
        // Remove extension from input name if user added it, as backend adds it based on current file
        const cleanName = newMeetingName.trim().replace(/\.(wav|webm)$/i, '');
        
        try {
            const response = await axios.post(`/api/meetings/${filename}/rename`, {
                new_name: cleanName
            });
            
            if (response.data.status === 'success') {
                const newFullFilename = response.data.new_name;
                // Redirect to the new URL
                navigate(`/editor/${newFullFilename}`);
                setIsRenaming(false);
            }
        } catch (err: any) {
            console.error('Rename failed', err);
            alert(err.response?.data?.detail || "파일명 변경에 실패했습니다.");
        }
    };

    const getNotionStyleText = () =>
        `# ${filename} - 회의 요약\n\n${summary}\n\n---\n*Generated by Local Meeting AI*`.trim();

    const getKakaoStyleText = () => {
        const lines = summary.split('\n').filter((l) => l.trim());
        return `[회의 요약] ${filename}\n\n${lines.slice(0, 10).join('\n')}${lines.length > 10 ? '\n...' : ''}`.trim();
    };

    const getMattermostStyleText = () =>
        `## 회의 요약: ${filename}\n\n${summary}\n\n---\n*Local Meeting AI*`.trim();

    const handleCopyForApp = async (format: 'notion' | 'kakao' | 'mattermost') => {
        const text =
            format === 'notion' ? getNotionStyleText() : format === 'kakao' ? getKakaoStyleText() : getMattermostStyleText();
        try {
            await navigator.clipboard.writeText(text);
            setCopySuccess(format);
            setTimeout(() => setCopySuccess(null), 2500);
        } catch (err) {
            console.error('Copy failed', err);
        }
    };

    const handlePrint = () => {
        window.print();
    };

    const handleDownloadTXT = () => {
        const lines = [
            `Meeting: ${filename}`,
            `Date: ${new Date().toLocaleString()}`,
            `\n------------------ SUMMARY ------------------\n`,
            summary,
            `\n---------------- TRANSCRIPT -----------------\n`,
            ...transcript.map(s => `[${s.speaker}]: ${s.text}`)
        ];
        const blob = new Blob([lines.join('\n')], { type: 'text/plain' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `${filename}.txt`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
    };

    const handleDownloadJSON = () => {
        const data = {
            filename,
            created_at: new Date().toISOString(),
            summary,
            transcript
        };
        const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `${filename}.json`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
    };



    const scrollToSegment = (index: number) => {
        const element = transcriptRefs.current[index];
        if (element) {
            element.scrollIntoView({ behavior: 'smooth', block: 'center' });
            setHighlightedSegment(index);
            // Highlight for 3s
            setTimeout(() => setHighlightedSegment(null), 3000);
        }
    };

    // Resizing Handlers
    const startResizing = useCallback((e: React.MouseEvent) => {
        e.preventDefault();
        setIsResizing(true);
        // Disable pointer events on the rest of the UI during resize
        document.body.style.cursor = 'col-resize';
        document.body.style.userSelect = 'none';
    }, []);

    const stopResizing = useCallback(() => {
        setIsResizing(false);
        document.body.style.cursor = '';
        document.body.style.userSelect = '';
        // Sync final width to state if needed for persistent layouts
        if (summaryRef.current) {
            setSummaryWidth(summaryRef.current.offsetWidth);
        }
    }, []);

    const resize = useCallback((e: MouseEvent) => {
        if (isResizing && summaryRef.current) {
            const newWidth = window.innerWidth - e.clientX - 32;
            if (newWidth > 300 && newWidth < 800) {
                // Direct DOM manipulation for high-performance resizing
                summaryRef.current.style.width = `${newWidth}px`;
            }
        }
    }, [isResizing]);

    useEffect(() => {
        if (isResizing) {
            window.addEventListener('mousemove', resize, { passive: true });
            window.addEventListener('mouseup', stopResizing);
        } else {
            window.removeEventListener('mousemove', resize);
            window.removeEventListener('mouseup', stopResizing);
        }
        return () => {
            window.removeEventListener('mousemove', resize);
            window.removeEventListener('mouseup', stopResizing);
        };
    }, [isResizing, resize, stopResizing]);

    // Audio Controls
    const togglePlay = async () => {
        if (!audioRef.current) return;

        try {
            if (isPlaying) {
                audioRef.current.pause();
                setIsPlaying(false);
            } else {
                // Determine if we need to load first? Usually handled by src
                const playPromise = audioRef.current.play();
                if (playPromise !== undefined) {
                    playPromise
                        .then(() => {
                            setIsPlaying(true);
                        })
                        .catch((error) => {
                            if (error.name === 'AbortError') {
                                console.log('Playback aborted (fast toggling)');
                                // Do not update state here, as it might be intentional
                            } else {
                                console.error("Playback failed:", error);
                                setIsPlaying(false);
                            }
                        });
                }
            }
        } catch (err) {
            console.error("Audio Switch Error:", err);
            setIsPlaying(false);
        }
    };

    const handleTimeUpdate = () => {
        if (audioRef.current) {
            const time = audioRef.current.currentTime;
            setCurrentTime(time);
            
            // Sync playhead position
            if (playheadLineRef.current && duration) {
                playheadLineRef.current.style.left = `${(time / duration) * 100}%`;
            }
        }
    };

    const handleLoadedMetadata = () => {
        if (audioRef.current) {
            setDuration(audioRef.current.duration);
        }
    };

    // Old handleSeek removed in favor of handleWaveformClick


    const formatTime = (time: number) => {
        const min = Math.floor(time / 60);
        const sec = Math.floor(time % 60);
        return `${min}:${sec.toString().padStart(2, '0')}`;
    };

    // Parse filename to get audio URL
    const audioUrl = audioFilename ? `http://localhost:8000/static/recordings/${encodeURIComponent(audioFilename)}` : "";

    useEffect(() => {
        if (audioFilename) console.log("Audio URL:", audioUrl);
    }, [audioUrl, audioFilename]);

    // ... (rest of search logic) ...

    const filteredTranscript = React.useMemo(() => transcript
        .map((msg, i) => ({ ...msg, index: i }))
        .filter(({ text, speaker }) => {
            const query = (searchQuery || "").trim().toLowerCase();
            if (!query) return true;
            return (text || "").toLowerCase().includes(query) || (speaker || "").toLowerCase().includes(query);
        }), [transcript, searchQuery]);

    const parseSummaryWithCitations = (text: string) => {
        // Flexible regex to find [Segment #], [Segment: #], [Segment #], (#), [#], [Segment #12], #12, # 12 etc.
        // Capturing group 1 is the full match split
        const parts = text.split(/(\[?\(?\bSegment\s*:?\s*#?\s*\d+\)?\]?|\[\d+\]|#\s*\d+)/gi);
        
        // Debug Log
        if (text && text.length > 0 && parts.length === 1) {
             console.log("Summary Debug: No citations found in text:", text.substring(0, 100) + "...");
        }

        return parts.map((part, i) => {
            // Check if this part is a citation
            const match = part.match(/Segment\s*:?\s*#?\s*(\d+)|\[(\d+)\]|#\s*(\d+)/i);
            if (match) {
                const segmentIndex = parseInt(match[1] || match[2] || match[3]);
                return (
                    <button 
                        key={i}
                        onClick={() => {
                            console.log(`Clicking segment ${segmentIndex}`);
                            scrollToSegment(segmentIndex);
                        }}
                        onMouseEnter={() => setHighlightedSegment(segmentIndex)}
                        onMouseLeave={() => setHighlightedSegment(null)}
                        className="inline-flex items-center px-1.5 py-0.5 mx-1 bg-[rgba(30,58,138,0.4)] text-[#93c5fd] rounded text-xs font-mono hover:bg-[#2563eb] hover:text-white transition-colors cursor-pointer select-none"
                    >
                        <Quote size={10} className="mr-1" />
                        #{segmentIndex}
                    </button>
                );
            }
            return part;
        });
    };

    if (loading) return (
        <div className="flex items-center justify-center h-[80vh]">
            <div className="flex flex-col items-center space-y-4">
                <div className="w-12 h-12 border-4 border-blue-500 border-t-transparent rounded-full animate-spin"></div>
                <div className="text-gray-400 font-medium tracking-widest animate-pulse">ANALYZING DATA...</div>
            </div>
        </div>
    );

    return (
        <div className="h-[calc(100vh-120px)] flex flex-col space-y-4 overflow-hidden relative">
            {/* Audio Element (Hidden) */}
            <audio 
                ref={audioRef}
                src={audioUrl}
                onTimeUpdate={handleTimeUpdate}
                onLoadedMetadata={handleLoadedMetadata}
                onEnded={() => setIsPlaying(false)}
                onError={(e) => {
                    console.error("Audio playback error", e);
                    alert(`음성 파일을 재생할 수 없습니다. \nURL: ${audioUrl}`);
                    setIsPlaying(false);
                }}
            />

            {/* Share Modal */}
            {showShareModal && (
                <div className="absolute inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4 animate-in fade-in duration-200">
                    <div className="bg-gray-900 border border-gray-800 rounded-2xl w-full max-w-2xl shadow-2xl p-6 space-y-4">
                        <div className="flex items-center justify-between">
                            <h3 className="text-xl font-bold text-white flex items-center">
                                <Share2 className="mr-2 text-blue-500" />
                                다른 앱으로 공유
                            </h3>
                            <button onClick={() => setShowShareModal(false)} className="text-gray-500 hover:text-white">
                                <X size={24} />
                            </button>
                        </div>
                        <p className="text-sm text-gray-400">원하는 앱에 맞는 형식으로 복사한 뒤 해당 앱에 붙여넣기 하세요.</p>
                        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                            <button
                                onClick={() => handleCopyForApp('notion')}
                                className={cn(
                                    "flex flex-col items-center p-4 rounded-xl border transition-all text-sm",
                                    copySuccess === 'notion'
                                        ? "bg-green-600/20 border-green-500 text-green-400"
                                        : "bg-gray-800/50 border-gray-700 text-gray-300 hover:border-gray-600"
                                )}
                            >
                                <LayoutList size={24} className="mb-2 text-gray-400" />
                                <span className="font-semibold">노션</span>
                                <span className="text-xs mt-1 opacity-80">노션에 정리하기</span>
                                {copySuccess === 'notion' && <Check size={16} className="mt-2 text-green-400" />}
                            </button>
                            <button
                                onClick={() => handleCopyForApp('kakao')}
                                className={cn(
                                    "flex flex-col items-center p-4 rounded-xl border transition-all text-sm",
                                    copySuccess === 'kakao'
                                        ? "bg-green-600/20 border-green-500 text-green-400"
                                        : "bg-gray-800/50 border-gray-700 text-gray-300 hover:border-gray-600"
                                )}
                            >
                                <span className="mb-2 text-lg">💬</span>
                                <span className="font-semibold">카카오톡</span>
                                <span className="text-xs mt-1 opacity-80">카톡에 붙여넣기</span>
                                {copySuccess === 'kakao' && <Check size={16} className="mt-2 text-green-400" />}
                            </button>
                            <button
                                onClick={() => handleCopyForApp('mattermost')}
                                className={cn(
                                    "flex flex-col items-center p-4 rounded-xl border transition-all text-sm",
                                    copySuccess === 'mattermost'
                                        ? "bg-green-600/20 border-green-500 text-green-400"
                                        : "bg-gray-800/50 border-gray-700 text-gray-300 hover:border-gray-600"
                                )}
                            >
                                <span className="mb-2 text-lg">💼</span>
                                <span className="font-semibold">메터모스트</span>
                                <span className="text-xs mt-1 opacity-80">채널에 붙여넣기</span>
                                {copySuccess === 'mattermost' && <Check size={16} className="mt-2 text-green-400" />}
                            </button>
                        </div>
                        <div className="bg-gray-950 p-4 rounded-xl border border-gray-800 max-h-[40vh] overflow-y-auto custom-scrollbar font-mono text-xs text-gray-400 whitespace-pre-wrap">
                            {getNotionStyleText().slice(0, 300)}...
                        </div>
                    </div>
                </div>
            )}

            {/* Header with Audio Player */}
            <div className="flex flex-col space-y-4 px-2 flex-shrink-0">
                <div className="flex items-center justify-between">
                    <div className="flex items-center space-x-4">
                        <Link to="/" className="p-2 hover:bg-gray-800 rounded-full transition-colors text-gray-400">
                            <ArrowLeft size={20} />
                        </Link>
                        <div className="flex items-center space-x-2">
                            {isRenaming ? (
                                <div className="flex items-center space-x-2 animate-in fade-in slide-in-from-left-2 duration-300">
                                    <input 
                                        type="text"
                                        value={newMeetingName}
                                        onChange={(e) => setNewMeetingName(e.target.value)}
                                        className="bg-gray-900 border border-blue-500 rounded-lg px-3 py-1 text-sm text-white focus:outline-none w-64"
                                        autoFocus
                                        onKeyDown={(e) => {
                                            if (e.key === 'Enter') handleRenameMeeting();
                                            if (e.key === 'Escape') setIsRenaming(false);
                                        }}
                                    />
                                    <button 
                                        onClick={handleRenameMeeting}
                                        className="p-1.5 bg-blue-600 hover:bg-blue-500 rounded-lg text-white"
                                    >
                                        <Check size={16} />
                                    </button>
                                    <button 
                                        onClick={() => setIsRenaming(false)}
                                        className="p-1.5 bg-gray-800 hover:bg-gray-700 rounded-lg text-gray-400"
                                    >
                                        <X size={16} />
                                    </button>
                                </div>
                            ) : (
                                <div className="group flex items-center">
                                    <h1 
                                        className="text-lg font-bold truncate max-w-[300px] cursor-pointer hover:text-blue-400 transition-colors"
                                        onClick={() => {
                                            setNewMeetingName(filename || "");
                                            setIsRenaming(true);
                                        }}
                                    >
                                        {filename}
                                    </h1>
                                    <button 
                                        onClick={() => {
                                            setNewMeetingName(filename || "");
                                            setIsRenaming(true);
                                        }}
                                        className="ml-2 p-1 opacity-0 group-hover:opacity-100 transition-opacity text-gray-500 hover:text-blue-400"
                                    >
                                        <Edit2 size={14} />
                                    </button>
                                    <div className="ml-4 flex items-center space-x-2">
                                        <span className="flex h-2 w-2 rounded-full bg-green-500 animate-pulse"></span>
                                        <span className="text-xs text-gray-500">분석 완료</span>
                                    </div>
                                </div>
                            )}
                        </div>
                    </div>
                    <div className="flex space-x-2">
                        <button
                            onClick={() => setIsSidebarOpen(!isSidebarOpen)}
                            className={cn(
                                "p-2 rounded-lg text-gray-400 border border-gray-800 transition-colors",
                                !isSidebarOpen ? "bg-blue-900/40 text-blue-400 border-blue-500/50" : "bg-gray-900 hover:bg-gray-800"
                            )}
                            title={isSidebarOpen ? "요약창 접기" : "요약창 펼치기"}
                        >
                            <LayoutList size={18} />
                        </button>
                        <button
                            onClick={() => setShowShareModal(true)}
                            className="p-2 bg-gray-900 hover:bg-gray-800 rounded-lg text-gray-400 border border-gray-800"
                            title="요약 공유"
                        >
                            <Share2 size={18} />
                        </button>
                        <button
                            onClick={handleSave}
                            disabled={saveStatus === 'saving'}
                            className={cn(
                                "flex items-center px-4 py-2 rounded-lg text-sm font-semibold transition-all",
                                saveStatus === 'saved' && "bg-green-600 text-white",
                                saveStatus === 'error' && "bg-red-600 text-white",
                                saveStatus === 'idle' || saveStatus === 'saving'
                                    ? "bg-blue-600 hover:bg-blue-500"
                                    : ""
                            )}
                        >
                            {saveStatus === 'saving' && <span className="animate-pulse">저장 중...</span>}
                            {saveStatus === 'saved' && <><Check size={16} className="mr-2" /> 저장됨</>}
                            {saveStatus === 'error' && <>저장 실패</>}
                            {(saveStatus === 'idle') && <><Save size={16} className="mr-2" /> 저장</>}
                        </button>
                    </div>
                </div>
                
                {/* Audio Waveform Bar */}
                <div className="bg-gray-900/50 border border-gray-800 rounded-xl p-3 flex items-center space-x-4">
                    <button 
                        onClick={togglePlay}
                        className="w-8 h-8 flex items-center justify-center rounded-full bg-blue-600 hover:bg-blue-500 text-white transition-colors flex-shrink-0"
                    >
                        {isPlaying ? (
                            <span className="font-bold text-xs">❚❚</span>
                        ) : (
                            <span className="font-bold text-xs pl-0.5">▶</span>
                        )}
                    </button>
                    <div className="text-xs font-mono text-gray-400 w-10 text-right">
                        {formatTime(currentTime)}
                    </div>
                    {/* Canvas Waveform */}
                     {/* Waveform Container */}
                    <div 
                        className={cn(
                            "flex-grow h-16 bg-gray-950 rounded-md cursor-pointer relative group overflow-hidden border border-gray-800 select-none",
                            isDragging ? "cursor-grabbing" : "cursor-crosshair"
                        )}
                        onMouseDown={handleWaveformMouseDown}
                        onMouseMove={handleWaveformMouseMove}
                        onMouseLeave={handleWaveformMouseLeave}
                    >
                         <canvas 
                            ref={canvasRef}
                            className="w-full h-full block"
                         />
                         
                         
                         {/* Speaker Ribbon (Overlay) */}
                         {speakerRibbon}

                         {/* Hover Line */}
                         <div 
                            ref={hoverLineRef}
                            className="absolute top-0 bottom-0 w-[1px] bg-white/50 pointer-events-none hidden"
                         />
                         
                         {/* Tooltip */}
                         <div 
                            ref={tooltipRef}
                            className="absolute bottom-full mb-2 bg-gray-900/90 backdrop-blur border border-gray-700 text-xs text-white px-3 py-2 rounded-lg shadow-xl pointer-events-none z-50 whitespace-nowrap flex-col items-center hidden"
                         >
                             <span ref={tooltipTextRef} className="font-mono font-bold text-lg mb-1"></span>
                             <div className="flex items-center space-x-2">
                                 <div ref={tooltipSpeakerColorRef} className="w-2 h-2 rounded-full" />
                                 <span ref={tooltipSpeakerTextRef} className="text-xs text-gray-300"></span>
                             </div>
                         </div>
                         {/* Playhead Line */}
                         <div 
                            ref={playheadLineRef}
                            className="absolute top-0 bottom-0 w-[2px] bg-blue-500 pointer-events-none shadow-[0_0_10px_rgba(59,130,246,0.5)]"
                            style={{ left: `${(currentTime / (duration || 1)) * 100}%` }}
                         />
                    </div>
                    <div className="text-xs font-mono text-gray-500 w-10">
                        {formatTime(duration)}
                    </div>
                </div>
            </div>

            {/* Split View Container */}
            <div className="flex-grow flex space-x-6 overflow-hidden pb-1">
                {/* Left: Transcript */}
                <div className={cn(
                    "flex flex-col bg-gray-950/50 border border-gray-900 rounded-3xl overflow-hidden shadow-2xl transition-all duration-300",
                    isSidebarOpen ? "flex-1" : "w-full"
                )}>
                    <div className="p-3 border-b border-gray-900 bg-gray-900/20 flex items-center justify-between">
                        <div className="flex items-center text-sm font-semibold text-gray-300">
                            <LayoutList size={16} className="mr-2 text-blue-500" />
                            전체 대화 기록 
                            <span className="ml-3 px-2 py-0.5 bg-gray-800 rounded-full text-[10px] text-gray-500 font-normal">
                                {formatTime(duration)}
                            </span>
                            <span className="ml-1.5 px-2 py-0.5 bg-gray-800 rounded-full text-[10px] text-gray-500 font-normal">
                                화자 {new Set(transcript.map(s => s.speaker || "Unknown")).size}명
                            </span>
                        </div>
                        <div className="relative">
                            <Search size={14} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-gray-500" />
                            <input 
                                type="text" 
                                placeholder="본문 검색..." 
                                value={searchQuery}
                                onChange={(e) => setSearchQuery(e.target.value)}
                                className="pl-8 pr-4 py-1.5 bg-gray-900/50 border border-gray-800 rounded-lg text-xs focus:outline-none focus:border-blue-500 w-48 transition-all"
                            />
                        </div>
                    </div>
                    <div className="flex-grow overflow-y-auto px-2 py-1 space-y-0.5 custom-scrollbar">
                        {filteredTranscript.length === 0 ? (
                            <div className="text-center py-12 text-gray-500 text-sm">
                                &quot;{searchQuery.trim()}&quot;에 맞는 대화가 없습니다.
                            </div>
                        ) : (
                            filteredTranscript.map((msg) => (
                                <TranscriptItem 
                                    key={msg.index}
                                    segment={msg}
                                    highlightedSegment={highlightedSegment}
                                    editingSpeaker={editingSpeaker}
                                    onRename={handleRenameSpeaker}
                                    onSetEditingSpeaker={setEditingSpeaker}
                                    onRef={handleTranscriptRef}
                                />
                            ))
                        )}
                    </div>
                </div>

                {/* Resizable Divider */}
                {isSidebarOpen && (
                    <div 
                        onMouseDown={startResizing}
                        className={cn(
                            "w-1 group relative cursor-col-resize flex items-center justify-center transition-all",
                            isResizing ? "bg-blue-500/50" : "hover:bg-blue-500/30"
                        )}
                    >
                        <div className={cn(
                            "w-[2px] h-10 rounded-full transition-all",
                            isResizing ? "bg-blue-400" : "bg-gray-800 group-hover:bg-blue-400/50"
                        )} />
                    </div>
                )}

                {/* Right: Summary */}
                {isSidebarOpen && (
                <div 
                    ref={summaryRef}
                    className={cn(
                        "flex flex-col bg-gray-950/50 border border-gray-900 rounded-3xl overflow-hidden shadow-2xl animate-in slide-in-from-right duration-300",
                        isResizing && "transition-none" // Disable transition during drag
                    )}
                    style={{ width: `${summaryWidth}px` }}
                >
                    <div className="p-4 border-b border-gray-900 bg-gray-900/20 flex items-center justify-between">
                        <div className="flex items-center text-sm font-semibold text-gray-300">
                            <FileText size={16} className="mr-2 text-purple-500" />
                            AI 스마트 요약
                        </div>
                        <button
                            onClick={handleReSummarize}
                            disabled={reSummarizing}
                            className={cn(
                                "flex items-center gap-1.5 px-3 py-1.5 disabled:opacity-50 text-white text-xs font-medium rounded-lg transition-colors",
                                isSummaryError ? "bg-red-600 hover:bg-red-500" : "bg-blue-600 hover:bg-blue-500"
                            )}
                            title="AI에게 다시 요약을 요청합니다."
                        >
                            <RefreshCw size={14} className={reSummarizing ? 'animate-spin' : ''} />
                            {reSummarizing ? '요약 중...' : isSummaryError ? '다시 요약' : '요약 업데이트'}
                        </button>
                    </div>
                    <div className="flex-grow overflow-y-auto p-6 space-y-6 custom-scrollbar pb-0">
                        <div className="max-w-none" id="summary-content">
                            <div className="bg-[rgba(17,24,39,0.4)] p-5 rounded-2xl border border-[rgba(31,41,55,0.5)] relative">
                                <Quote size={40} className="absolute top-4 right-4 text-[rgba(31,41,55,0.5)] -z-10" />
                                <div className="text-[#e5e7eb] whitespace-pre-wrap leading-loose text-sm font-sans">
                                    {parseSummaryWithCitations(summary)}
                                </div>
                            </div>
                        </div>
                    </div>

                    {/* Fixed Footer: Export & Share Consolidated */}
                    <div className="px-4 py-3 bg-gray-950/95 backdrop-blur-md border-t border-gray-900 z-20 shadow-lg">
                        <div className="relative">
                            <button 
                                onClick={() => setShowExportMenu(!showExportMenu)}
                                className={cn(
                                    "w-full py-3 px-4 rounded-2xl flex items-center justify-between transition-all group",
                                    showExportMenu 
                                        ? "bg-blue-600 text-white shadow-lg shadow-blue-900/40" 
                                        : "bg-gray-900/50 hover:bg-gray-800 border border-gray-800 text-gray-300"
                                )}
                            >
                                <div className="flex items-center">
                                    <div className={cn(
                                        "w-8 h-8 rounded-lg flex items-center justify-center mr-3 transition-colors",
                                        showExportMenu ? "bg-white/20" : "bg-blue-600/20 text-blue-400 group-hover:bg-blue-600 group-hover:text-white"
                                    )}>
                                        <Share2 size={16} />
                                    </div>
                                    <span className="font-bold text-sm">내보내기 및 공유</span>
                                </div>
                                <div className={cn("transition-transform duration-300", showExportMenu ? "rotate-180" : "")}>
                                    <ChevronLeft size={16} className="-rotate-90" />
                                </div>
                            </button>

                            {showExportMenu && (
                                <div className="absolute bottom-full left-0 right-0 mb-2 bg-gray-900 border border-gray-800 rounded-2xl shadow-2xl overflow-hidden animate-in slide-in-from-bottom-2 duration-200 z-30">
                                    <div className="p-2 grid grid-cols-1 gap-1">
                                        <button 
                                            onClick={() => { handlePrint(); setShowExportMenu(false); }}
                                            className="flex items-center px-4 py-3 hover:bg-gray-800 rounded-xl transition-colors text-sm text-gray-300 hover:text-white group"
                                        >
                                            <div className="w-8 h-8 rounded-lg bg-red-500/10 text-red-400 flex items-center justify-center mr-3 group-hover:bg-red-500 group-hover:text-white transition-colors">
                                                <FileText size={16} />
                                            </div>
                                            <div className="flex flex-col items-start leading-tight">
                                                <span className="font-semibold">PDF로 저장</span>
                                                <span className="text-[10px] text-gray-500">대화 내용 인쇄 및 저장</span>
                                            </div>
                                        </button>
                                        <button 
                                            onClick={() => { handleDownloadTXT(); setShowExportMenu(false); }}
                                            className="flex items-center px-4 py-3 hover:bg-gray-800 rounded-xl transition-colors text-sm text-gray-300 hover:text-white group"
                                        >
                                            <div className="w-8 h-8 rounded-lg bg-blue-500/10 text-blue-400 flex items-center justify-center mr-3 group-hover:bg-blue-500 group-hover:text-white transition-colors">
                                                <FileText size={16} />
                                            </div>
                                            <div className="flex flex-col items-start leading-tight">
                                                <span className="font-semibold">텍스트 파일 (TXT)</span>
                                                <span className="text-[10px] text-gray-500">순수 텍스트만 내보내기</span>
                                            </div>
                                        </button>
                                        <button 
                                            onClick={() => { handleDownloadJSON(); setShowExportMenu(false); }}
                                            className="flex items-center px-4 py-3 hover:bg-gray-800 rounded-xl transition-colors text-sm text-gray-300 hover:text-white group"
                                        >
                                            <div className="w-8 h-8 rounded-lg bg-yellow-500/10 text-yellow-400 flex items-center justify-center mr-3 group-hover:bg-yellow-500 group-hover:text-white transition-colors">
                                                <FileText size={16} />
                                            </div>
                                            <div className="flex flex-col items-start leading-tight">
                                                <span className="font-semibold">데이터 파일 (JSON)</span>
                                                <span className="text-[10px] text-gray-500">AI 분석 데이터 포함</span>
                                            </div>
                                        </button>
                                        <div className="h-px bg-gray-800 mx-4 my-1"></div>
                                        <button 
                                            onClick={() => { setShowShareModal(true); setShowExportMenu(false); }}
                                            className="flex items-center px-4 py-3 hover:bg-gray-800 rounded-xl transition-colors text-sm text-gray-300 hover:text-white group"
                                        >
                                            <div className="w-8 h-8 rounded-lg bg-purple-500/10 text-purple-400 flex items-center justify-center mr-3 group-hover:bg-purple-500 group-hover:text-white transition-colors">
                                                <Share2 size={16} />
                                            </div>
                                            <div className="flex flex-col items-start leading-tight">
                                                <span className="font-semibold">다른 앱으로 공유</span>
                                                <span className="text-[10px] text-gray-500">노션, 카카오톡, 메터모스트</span>
                                            </div>
                                        </button>
                                    </div>
                                </div>
                            )}
                        </div>
                    </div>
                </div>
                )}
            </div>
        </div>
    );
};

export default Editor;
