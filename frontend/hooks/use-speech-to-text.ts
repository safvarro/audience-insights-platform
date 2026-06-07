"use client";

import React, { useState, useRef, useCallback, useEffect } from "react";

interface UseSpeechToTextOptions {
  onTranscription: (text: string) => void;
}

interface UseSpeechToTextReturn {
  isRecording: boolean;
  isTranscribing: boolean;
  error: string | null;
  errorId: number;
  analyserRef: React.RefObject<AnalyserNode | null>;
  startRecording: () => void;
  stopRecording: () => void;
  cancelRecording: () => void;
}

const PREFERRED_MIME_TYPES = [
  "audio/webm;codecs=opus",
  "audio/webm",
  "audio/mp4",
  "audio/ogg;codecs=opus",
];

function getSupportedMimeType(): string | undefined {
  return PREFERRED_MIME_TYPES.find((type) => MediaRecorder.isTypeSupported(type));
}

export function useSpeechToText({
  onTranscription,
}: UseSpeechToTextOptions): UseSpeechToTextReturn {
  const [isRecording, setIsRecording] = useState(false);
  const [isTranscribing, setIsTranscribing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [errorId, setErrorId] = useState(0);

  const onTranscriptionRef = useRef(onTranscription);
  useEffect(() => {
    onTranscriptionRef.current = onTranscription;
  }, [onTranscription]);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const streamRef = useRef<MediaStream | null>(null);
  const audioContextRef = useRef<AudioContext | null>(null);
  const mimeTypeRef = useRef<string | undefined>(undefined);
  const analyserRef = useRef<AnalyserNode | null>(null);
  const cancelledRef = useRef(false);

  const cleanup = useCallback(() => {
    if (audioContextRef.current) {
      audioContextRef.current.close();
      audioContextRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
    analyserRef.current = null;
  }, []);

  const transcribe = useCallback(
    async (audioBlob: Blob) => {
      setIsTranscribing(true);
      setError(null);

      try {
        const formData = new FormData();
        formData.append("audio", audioBlob, "recording.webm");

        const response = await fetch("/api/speech-to-text", {
          method: "POST",
          body: formData,
        });

        if (!response.ok) {
          const data = await response.json().catch(() => null);
          throw new Error(data?.error || "Failed to transcribe audio");
        }

        const { text } = await response.json();

        if (!text || !text.trim()) {
          setError("No speech detected. Please try again.");
          setErrorId((id) => id + 1);
          return;
        }

        onTranscriptionRef.current(text);
      } catch (err) {
        if (err instanceof TypeError && err.message.includes("fetch")) {
          setError("Connection error. Please check your network and try again.");
        } else if (err instanceof Error) {
          setError(err.message);
        } else {
          setError("Failed to transcribe audio. Please try again.");
        }
        setErrorId((id) => id + 1);
      } finally {
        setIsTranscribing(false);
      }
    },
    [],
  );

  const stopRecording = useCallback(() => {
    const mediaRecorder = mediaRecorderRef.current;
    if (!mediaRecorder || mediaRecorder.state === "inactive") return;

    mediaRecorder.stop();
    setIsRecording(false);
    cleanup();
  }, [cleanup]);

  const cancelRecording = useCallback(() => {
    const mediaRecorder = mediaRecorderRef.current;
    if (!mediaRecorder || mediaRecorder.state === "inactive") return;

    cancelledRef.current = true;
    mediaRecorder.stop();
    setIsRecording(false);
    cleanup();
  }, [cleanup]);

  const startAudioAnalysis = useCallback((stream: MediaStream) => {
    const audioContext = new AudioContext();
    audioContextRef.current = audioContext;
    audioContext.resume();

    const source = audioContext.createMediaStreamSource(stream);
    const analyser = audioContext.createAnalyser();
    analyser.fftSize = 512;
    source.connect(analyser);
    analyserRef.current = analyser;
  }, []);

  const startRecording = useCallback(async () => {
    setError(null);
    cancelledRef.current = false;

    if (!navigator.mediaDevices?.getUserMedia) {
      setError("Voice input is not supported in your browser.");
      setErrorId((id) => id + 1);
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;

      const mimeType = getSupportedMimeType();
      mimeTypeRef.current = mimeType;

      const mediaRecorder = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
      mediaRecorderRef.current = mediaRecorder;
      audioChunksRef.current = [];

      mediaRecorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
          audioChunksRef.current.push(event.data);
        }
      };

      mediaRecorder.onstop = () => {
        if (cancelledRef.current) {
          cancelledRef.current = false;
          return;
        }
        const audioBlob = new Blob(audioChunksRef.current, {
          type: mimeTypeRef.current || "audio/webm",
        });

        if (audioBlob.size < 1000) {
          setError("No speech detected. Please try again.");
          return;
        }

        transcribe(audioBlob);
      };

      mediaRecorder.start();
      setIsRecording(true);

      startAudioAnalysis(stream);
    } catch (err) {
      if (err instanceof DOMException && err.name === "NotAllowedError") {
        setError(
          "Microphone access is required for voice input. Please allow it in your browser settings.",
        );
      } else {
        setError("Failed to start recording. Please try again.");
      }
      setErrorId((id) => id + 1);
    }
  }, [transcribe, startAudioAnalysis]);

  return {
    isRecording,
    isTranscribing,
    error,
    errorId,
    analyserRef,
    startRecording,
    stopRecording,
    cancelRecording,
  };
}
