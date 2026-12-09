
import React, { useState, useRef, useEffect } from "react";
import type { Message } from "../types/chat";
import { uploadPDF } from "../service/api";
import { BsPaperclip } from "react-icons/bs";

interface ChatProps {
  messages: Message[];
  onMessagesChange: (messages: Message[]) => void;
  onSendMessage?: (text: string) => Promise<string> | string;
  onNewChat?: () => void;
  onToggleSidebar?: () => void;
  placeholder?: string;
  title?: string;
}

type Toast = {
  message: string;
  type: "success" | "error";
} | null;

export const Chat: React.FC<ChatProps> = ({
  messages,
  onMessagesChange,
  onSendMessage,
  onNewChat,
  onToggleSidebar,
  placeholder = "Ask anything...",
  title = "Assistant",
}) => {
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [toast, setToast] = useState<Toast>(null);

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const nextIdRef = useRef(0);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isLoading]);

  useEffect(() => {
    if (!textareaRef.current) return;

    textareaRef.current.style.height = "auto";
    textareaRef.current.style.height =
      `${Math.min(textareaRef.current.scrollHeight, 160)}px`;
  }, [input]);

  const showToast = (message: string, type: "success" | "error") => {
    setToast({ message, type });
  };

  const getNextId = () => `msg-${++nextIdRef.current}`;

  const handlePDFUpload = async (
    e: React.ChangeEvent<HTMLInputElement>
  ) => {
    const file = e.target.files?.[0];

    if (!file) return;

    if (file.type !== "application/pdf") {
      showToast("Please select a PDF file.", "error");
      e.target.value = "";
      return;
    }

    try {
      setUploading(true);

      const result = await uploadPDF(file);

      showToast(
        result.message || "PDF uploaded successfully!",
        "success"
      );
    } catch (error) {
      showToast(
        error instanceof Error ? error.message : "PDF upload failed.",
        "error"
      );
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  };

  const handleSend = async (customText?: string) => {
    const trimmed = (customText ?? input).trim();

    if (!trimmed || isLoading) return;

    const userMessage: Message = {
      id: getNextId(),
      role: "user",
      content: trimmed,
    };

    const updatedMessages = [...messages, userMessage];

    onMessagesChange(updatedMessages);
    setInput("");

    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
    }

    if (!onSendMessage) return;

    setIsLoading(true);

    try {
      const reply = await onSendMessage(trimmed);

      onMessagesChange([
        ...updatedMessages,
        {
          id: getNextId(),
          role: "assistant",
          content: reply,
        },
      ]);
    } catch {
      onMessagesChange([
        ...updatedMessages,
        {
          id: getNextId(),
          role: "assistant",
          content: "Something went wrong. Please try again.",
        },
      ]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleKeyDown = (
    e: React.KeyboardEvent<HTMLTextAreaElement>
  ) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const suggestions = [
    "Explain a complex concept simply",
    "Help me debug a piece of code",
    "Summarize the uploaded PDF",
  ];

  return (
    <div className="relative flex flex-col h-full w-full bg-white dark:bg-zinc-950 text-zinc-900 dark:text-zinc-100">

      {/* Toast Notification */}
      {toast && (
        <div
          className={`fixed bottom-20 left-1/2 -translate-x-1/2 z-[100] flex items-center gap-2 px-4 py-3 rounded-xl shadow-lg border text-sm font-medium ${
            toast.type === "success"
              ? "bg-white dark:bg-zinc-900 border-emerald-200 dark:border-emerald-900 text-emerald-600"
              : "bg-white dark:bg-zinc-900 border-red-200 dark:border-red-900 text-red-500"
          }`}
          role="status"
        >
          <span>{toast.type === "success" ? "✓" : "✕"}</span>
          {toast.message}

          <button
            onClick={() => setToast(null)}
            className="ml-3 text-zinc-400 hover:text-zinc-700"
            aria-label="Close notification"
          >
            ✕
          </button>
        </div>
      )}

      {/* Header */}
      <header className="flex items-center justify-between px-4 h-14 shrink-0 border-b border-zinc-100 dark:border-zinc-900">
        <div className="flex items-center gap-2.5">
          {onToggleSidebar && (
            <button
              onClick={onToggleSidebar}
              aria-label="Toggle sidebar"
              className="p-2 rounded-lg text-zinc-500 hover:bg-zinc-100 dark:hover:bg-zinc-900"
            >
              ☰
            </button>
          )}

          <span className="font-semibold text-sm">
            {title}
          </span>
        </div>

        {onNewChat && messages.length > 0 && (
          <button
            onClick={onNewChat}
            className="text-xs px-3 py-1.5 rounded-lg text-zinc-500 hover:bg-zinc-100 dark:hover:bg-zinc-900"
          >
            New chat
          </button>
        )}
      </header>

      {/* Messages */}
      <div className="flex-1 min-h-0 overflow-y-auto">
        {messages.length === 0 ? (
          <div className="h-full max-w-2xl mx-auto px-4 flex flex-col items-center justify-center text-center">
            <div className="w-10 h-10 rounded-2xl bg-zinc-900 dark:bg-zinc-100 text-white dark:text-zinc-900 flex items-center justify-center mb-5">
              AI
            </div>

            <h1 className="text-2xl sm:text-3xl font-semibold mb-2">
              How can I help you today?
            </h1>

            <p className="text-sm text-zinc-500 mb-8">
              Upload a PDF or ask a question.
            </p>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5 w-full">
              {suggestions.map((item) => (
                <button
                  key={item}
                  onClick={() => handleSend(item)}
                  className="text-left p-3.5 rounded-xl border border-zinc-200 dark:border-zinc-800 hover:bg-zinc-50 dark:hover:bg-zinc-900 text-xs text-zinc-600 dark:text-zinc-300"
                >
                  {item}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="max-w-3xl mx-auto px-4 py-8 space-y-6">
            {messages.map((msg) => {
              const isUser = msg.role === "user";

              return (
                <div
                  key={msg.id}
                  className={`flex gap-3.5 ${
                    isUser ? "justify-end" : "justify-start"
                  }`}
                >
                  {!isUser && (
                    <div className="w-7 h-7 rounded-full bg-zinc-900 dark:bg-zinc-100 text-white dark:text-zinc-900 flex items-center justify-center shrink-0 text-xs">
                      AI
                    </div>
                  )}

                  <div
                    className={`text-[15px] leading-relaxed whitespace-pre-wrap break-words ${
                      isUser
                        ? "max-w-[80%] bg-zinc-100 dark:bg-zinc-800 px-4 py-2.5 rounded-2xl rounded-br-sm"
                        : "flex-1 pt-0.5"
                    }`}
                  >
                    {msg.content}
                  </div>
                </div>
              );
            })}

            {isLoading && (
              <div className="flex gap-3.5 items-center">
                <div className="w-7 h-7 rounded-full bg-zinc-900 dark:bg-zinc-100 text-white dark:text-zinc-900 flex items-center justify-center text-xs">
                  AI
                </div>

                <div className="flex gap-1">
                  {[0, 1, 2].map((i) => (
                    <span
                      key={i}
                      className="w-1.5 h-1.5 bg-zinc-400 rounded-full animate-bounce"
                    />
                  ))}
                </div>
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>
        )}
      </div>

      {/* Input Area */}
      <div className="shrink-0 px-4 pb-5 pt-3 bg-white dark:bg-zinc-950">
        <div className="max-w-3xl mx-auto">

          <div className="flex items-center gap-2 bg-zinc-100 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-2xl px-3 py-2.5 focus-within:border-zinc-400 dark:focus-within:border-zinc-600">

            {/* PDF Upload */}
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              disabled={uploading}
              className="p-2 rounded-lg cursor-pointer text-zinc-500 hover:bg-zinc-200 dark:hover:bg-zinc-800 disabled:opacity-40 shrink-0"
              aria-label="Upload PDF"
            >
              <BsPaperclip className="w-5 h-5" />
            </button>

            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,application/pdf"
              onChange={handlePDFUpload}
              className="hidden"
              disabled={uploading}
            />

            <textarea
              ref={textareaRef}
              rows={1}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder={uploading ? "Uploading PDF..." : placeholder}
              disabled={uploading}
              className="flex-1 items-center min-w-0 bg-transparent text-[15px] resize-none focus:outline-none max-h-40 leading-relaxed placeholder-zinc-400 disabled:opacity-50"
            />

            <button
              onClick={() => handleSend()}
              disabled={!input.trim() || isLoading || uploading}
              aria-label="Send message"
              className="p-2 rounded-xl bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-900 disabled:opacity-25 hover:opacity-85 shrink-0"
            >
              <svg
                className="w-4 h-4"
                fill="none"
                stroke="currentColor"
                strokeWidth={2.2}
                viewBox="0 0 24 24"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  d="M4.5 10.5L12 3m0 0l7.5 7.5M12 3v18"
                />
              </svg>
            </button>
          </div>

          <p className="text-[11px] text-center text-zinc-400 mt-2">
            {uploading
              ? "Uploading your PDF..."
              : "Press Enter to send, Shift + Enter for a new line"}
          </p>
        </div>
      </div>
    </div>
  );
};

export default Chat;
