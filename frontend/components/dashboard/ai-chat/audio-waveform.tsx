"use client";

import React, { useRef, useEffect } from "react";

interface AudioWaveformProps {
  analyserRef: React.RefObject<AnalyserNode | null>;
}

const CANVAS_HEIGHT = 36;

export function AudioWaveform({ analyserRef }: AudioWaveformProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const animationFrameRef = useRef<number | null>(null);
  const phaseRef = useRef(0);
  const samplesRef = useRef<number[]>([]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    let dataArray: Uint8Array<ArrayBuffer> | null = null;

    const draw = () => {
      const analyser = analyserRef.current;
      const { width, height } = canvas.getBoundingClientRect();
      const dpr = window.devicePixelRatio || 1;

      // Resize canvas for sharp rendering and reset transform
      if (canvas.width !== width * dpr || canvas.height !== height * dpr) {
        canvas.width = width * dpr;
        canvas.height = height * dpr;
      }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

      ctx.clearRect(0, 0, width, height);

      // Sample current RMS from analyser
      let rms = 0;
      if (analyser) {
        if (!dataArray || dataArray.length !== analyser.fftSize) {
          dataArray = new Uint8Array(analyser.fftSize);
        }
        analyser.getByteTimeDomainData(dataArray);
        let sumSquares = 0;
        for (let i = 0; i < dataArray.length; i++) {
          const normalized = (dataArray[i] - 128) / 128;
          sumSquares += normalized * normalized;
        }
        rms = Math.sqrt(sumSquares / dataArray.length);
      }

      // Push new sample; keep buffer at most `width` samples (scroll effect)
      const maxSamples = Math.max(1, Math.floor(width));
      samplesRef.current.push(rms);
      if (samplesRef.current.length > maxSamples) {
        samplesRef.current.shift();
      }

      const samples = samplesRef.current;
      const N = samples.length;

      // Advance phase for subtle movement on silent sections
      phaseRef.current = (phaseRef.current + 0.04) % (Math.PI * 2);
      const phase = phaseRef.current;

      const midY = height / 2;

      // Edge-fade gradient
      const gradient = ctx.createLinearGradient(0, 0, width, 0);
      gradient.addColorStop(0, "rgba(55, 65, 81, 0)");
      gradient.addColorStop(0.15, "rgba(55, 65, 81, 0.85)");
      gradient.addColorStop(0.85, "rgba(55, 65, 81, 0.85)");
      gradient.addColorStop(1, "rgba(55, 65, 81, 0)");

      // Draw primary wave — amplitude varies per-sample based on history
      ctx.beginPath();
      ctx.strokeStyle = gradient;
      ctx.lineWidth = 2.5;
      ctx.lineCap = "round";

      for (let i = 0; i < N; i++) {
        const x = (i / maxSamples) * width;
        const amplitude = Math.max(2, Math.min(2 + (samples[i] / 0.5) * 20, 22));
        const y = midY + Math.sin((i / maxSamples) * Math.PI * 8 + phase) * amplitude;
        i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
      }
      ctx.stroke();

      // Draw shadow wave (offset phase)
      const shadowGradient = ctx.createLinearGradient(0, 0, width, 0);
      shadowGradient.addColorStop(0, "rgba(55, 65, 81, 0)");
      shadowGradient.addColorStop(0.15, "rgba(55, 65, 81, 0.2)");
      shadowGradient.addColorStop(0.85, "rgba(55, 65, 81, 0.2)");
      shadowGradient.addColorStop(1, "rgba(55, 65, 81, 0)");

      ctx.beginPath();
      ctx.strokeStyle = shadowGradient;
      ctx.lineWidth = 1.5;

      for (let i = 0; i < N; i++) {
        const x = (i / maxSamples) * width;
        const amplitude = Math.max(2, Math.min(2 + (samples[i] / 0.5) * 20, 22));
        const y =
          midY +
          Math.sin((i / maxSamples) * Math.PI * 8 + phase + 1.2) * amplitude * 0.7;
        i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
      }
      ctx.stroke();

      animationFrameRef.current = requestAnimationFrame(draw);
    };

    draw();

    return () => {
      if (animationFrameRef.current) {
        cancelAnimationFrame(animationFrameRef.current);
      }
      samplesRef.current = [];
    };
  }, [analyserRef]);

  return (
    <canvas
      ref={canvasRef}
      className="w-full"
      style={{ height: CANVAS_HEIGHT }}
    />
  );
}
