import { useState, useRef } from 'react';

export const useRecorder = () => {
  const [isRecording, setIsRecording] = useState(false);
  const [audioBlob, setAudioBlob] = useState(null);
  const mediaRecorder = useRef(null);
  const audioChunks = useRef([]);

  const startRecording = async () => {
    // Fix: clear the previous part's recording so it can never be uploaded again
    setAudioBlob(null);
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    mediaRecorder.current = new MediaRecorder(stream);
    audioChunks.current = [];

    mediaRecorder.current.ondataavailable = (event) => {
      audioChunks.current.push(event.data);
    };

    mediaRecorder.current.onstop = () => {
      // Label the blob with the format the browser actually recorded (usually webm or mp4)
      const type = mediaRecorder.current.mimeType || 'audio/webm';
      const blob = new Blob(audioChunks.current, { type });
      setAudioBlob(blob);
      stream.getTracks().forEach(track => track.stop()); // Close mic
    };

    mediaRecorder.current.start();
    setIsRecording(true);
  };

  const stopRecording = () => {
    if (mediaRecorder.current && mediaRecorder.current.state !== 'inactive') {
      mediaRecorder.current.stop();
    }
    setIsRecording(false);
  };

  return { isRecording, audioBlob, startRecording, stopRecording, setAudioBlob };
};
