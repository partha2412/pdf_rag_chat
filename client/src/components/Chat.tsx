import React, { useEffect, useRef, useState } from "react";
import type { Message } from "../types/chat";
import { uploadPDF, getFiles, deleteFile } from "../service/api";
import type { AvailableFile } from "../service/api";
import { BsPaperclip } from "react-icons/bs";

interface ChatProps {
  messages: Message[];
  onMessagesChange: (messages: Message[]) => void;
  onSendMessage?: (
    text: string,
    mode: ResponseMode,
  ) =>
    | Promise<{ answer: string; sources?: Message["sources"] }>
    | { answer: string; sources?: Message["sources"] };
  onNewChat?: () => void;
  onToggleSidebar?: () => void;
  isGuest?: boolean;
  onSignIn?: () => void;
  userEmail?: string;
  onLogout?: () => Promise<void>;
  placeholder?: string;
  title?: string;
}

type Toast = {
  message: string;
  type: "success" | "error";
} | null;

export type ResponseMode = "ai" | "rule";

export const Chat: React.FC<ChatProps> = ({
  messages,
  onMessagesChange,
  onSendMessage,
  onNewChat,
  onToggleSidebar,
  isGuest = false,
  onSignIn,
  userEmail,
  onLogout,
  placeholder = "Ask anything about your documents...",
  title = "PDF Assistant",
}) => {
  const [input, setInput] = useState("");
  const [responseMode, setResponseMode] = useState<ResponseMode>(
    isGuest ? "rule" : "ai",
  );
  const [isLoading, setIsLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [toast, setToast] = useState<Toast>(null);

  const [availableFiles, setAvailableFiles] = useState<AvailableFile[]>([]);
  const [filesLoading, setFilesLoading] = useState(false);

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const toastTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const idCounter = useRef(0);

  const getNextId = () => {
    idCounter.current += 1;
    return `message-${idCounter.current}`;
  };

  const showToast = (message: string, type: "success" | "error") => {
    setToast({ message, type });

    if (toastTimerRef.current) {
      clearTimeout(toastTimerRef.current);
    }

    toastTimerRef.current = setTimeout(() => {
      setToast(null);
    }, 3500);
  };

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isLoading]);

  useEffect(() => {
    const textarea = textareaRef.current;
    if (!textarea) return;

    textarea.style.height = "auto";
    textarea.style.height = `${Math.min(textarea.scrollHeight, 150)}px`;
  }, [input]);

  useEffect(() => {
    return () => {
      if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
    };
  }, []);

  const fetchFiles = async () => {
    try {
      setFilesLoading(true);
      const files = await getFiles();
      console.log("File metadata:", files);
      setAvailableFiles(files);
    } catch (error) {
      console.error(error);
    } finally {
      setFilesLoading(false);
    }
  };
  const handleDeleteFile = async (filename: string) => {
    try {
      await deleteFile(filename);
      await fetchFiles();
      showToast("PDF deleted successfully.", "success");
    } catch (error) {
      showToast(
        error instanceof Error ? error.message : "Failed to delete PDF.",
        "error",
      );
    }
  };

  useEffect(() => {
    if (isGuest) return;

    const timer = setTimeout(() => {
      fetchFiles();
    }, 0);

    return () => clearTimeout(timer);
  }, [isGuest]);

  const handlePDFUpload = async (
    event: React.ChangeEvent<HTMLInputElement>,
  ) => {
    const file = event.target.files?.[0];
    if (!file) return;

    if (file.type !== "application/pdf") {
      showToast("Please select a valid PDF file.", "error");
      event.target.value = "";
      return;
    }

    try {
      setUploading(true);
      const result = await uploadPDF(file);
      await fetchFiles();
      showToast(result.message || "PDF uploaded successfully.", "success");
    } catch (error) {
      showToast(
        error instanceof Error ? error.message : "PDF upload failed.",
        "error",
      );
    } finally {
      setUploading(false);
      event.target.value = "";
    }
  };

  const handleSend = async (customText?: string) => {
    const text = (customText ?? input).trim();

    if (!text || isLoading || uploading) return;

    if (!onSendMessage) {
      showToast("Chat service is not configured.", "error");
      return;
    }

    const userMessage: Message = {
      id: getNextId(),
      role: "user",
      content: text,
      timestamp: new Date().toISOString(),
    };

    const updatedMessages = [...messages, userMessage];

    onMessagesChange(updatedMessages);
    setInput("");
    setIsLoading(true);

    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
    }

    try {
      const reply = await onSendMessage(text, isGuest ? "rule" : responseMode);
      const response =
        typeof reply === "string"
          ? { answer: reply, sources: undefined }
          : reply;

      const assistantMessage: Message = {
        id: getNextId(),
        role: "assistant",
        content: response.answer,
        sources: response.sources,
        timestamp: new Date().toISOString(),
      };

      onMessagesChange([...updatedMessages, assistantMessage]);
    } catch (error) {
      const errorMessage =
        error instanceof Error
          ? error.message
          : "Something went wrong. Please try again.";

      onMessagesChange([
        ...updatedMessages,
        {
          id: getNextId(),
          role: "assistant",
          content: `Unable to generate a response: ${errorMessage}`,
          timestamp: new Date().toISOString(),
        },
      ]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleKeyDown = (event: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      handleSend();
    }
  };

  return (
    <main className="relative flex h-full min-h-0 w-full flex-col overflow-hidden bg-[#fafafa] text-zinc-900 dark:bg-[#09090b] dark:text-zinc-100">
      {/* Toast */}
      {toast && (
        <div
          role="status"
          className={`fixed bottom-24 left-1/2 z-50 -translate-x-1/2 rounded-xl border px-4 py-3 text-sm shadow-xl backdrop-blur-xl ${
            toast.type === "success"
              ? "border-emerald-200 bg-white text-emerald-700 dark:border-emerald-900 dark:bg-zinc-900 dark:text-emerald-400"
              : "border-red-200 bg-white text-red-600 dark:border-red-900 dark:bg-zinc-900 dark:text-red-400"
          }`}
        >
          {toast.message}
        </div>
      )}

      {/* Header */}
      <header className="flex h-[62px] shrink-0 items-center justify-between border-b border-zinc-200/70 bg-white/80 px-5 backdrop-blur-xl dark:border-zinc-800 dark:bg-zinc-950/80">
        <div className="flex items-center gap-3">
          {onToggleSidebar && (
            <button
              onClick={onToggleSidebar}
              aria-label="Toggle sidebar"
              className="rounded-lg p-2 text-zinc-500 transition hover:bg-zinc-100 hover:text-zinc-900 dark:hover:bg-zinc-800 dark:hover:text-white"
            >
              <svg
                viewBox="0 0 24 24"
                fill="none"
                className="h-5 w-5"
                stroke="currentColor"
                strokeWidth="1.7"
              >
                <path d="M4 6h16M4 12h16M4 18h16" strokeLinecap="round" />
              </svg>
            </button>
          )}

          <div>
            <h1 className="text-sm font-semibold tracking-tight">{title}</h1>
            <p className="mt-0.5 text-[11px] text-zinc-400">
              Your document intelligence workspace
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          {onNewChat && (
            <button
              onClick={onNewChat}
              className="rounded-lg border cursor-pointer border-zinc-200 px-3 py-2 text-xs font-medium text-zinc-600 transition hover:border-zinc-300 hover:bg-zinc-50 dark:border-zinc-800 dark:text-zinc-300 dark:hover:bg-zinc-900"
            >
              + New chat
            </button>
          )}
          {onLogout && (
            <button
              onClick={() => void onLogout()}
              title={userEmail}
              aria-label={`Sign out ${userEmail ?? ""}`}
              className="rounded-lg border cursor-pointer border-zinc-200 px-3 py-2 text-xs font-medium text-zinc-600 transition hover:border-zinc-300 hover:bg-zinc-50 dark:border-zinc-800 dark:text-zinc-300 dark:hover:bg-zinc-900"
            >
              Sign out
            </button>
          )}
          {onSignIn && (
            <button
              onClick={onSignIn}
              className="rounded-lg bg-zinc-900 cursor-pointer px-3 py-2 text-xs font-medium text-white transition hover:bg-zinc-700 dark:bg-white dark:text-zinc-900 dark:hover:bg-zinc-200"
            >
              Sign in
            </button>
          )}
        </div>
      </header>

      {/* Messages */}
      <section className="min-h-0 flex-1 overflow-y-auto">
        {messages.length === 0 ? (
          <div className="mx-auto flex min-h-full max-w-3xl flex-col justify-center px-5 py-16">
            <div className="mb-8">
              <div className="mb-6 flex h-12 w-12 items-center justify-center rounded-2xl bg-zinc-900 text-sm font-semibold text-white shadow-lg shadow-zinc-900/10 dark:bg-white dark:text-zinc-900">
                AI
              </div>

              <p className="mb-2 text-xs font-medium uppercase tracking-[0.2em] text-zinc-400">
                Document assistant
              </p>

              <h2 className="max-w-xl text-3xl font-semibold tracking-tight sm:text-4xl">
                What would you like
                <span className="text-zinc-400"> to explore?</span>
              </h2>

              <p className="mt-3 max-w-md text-sm leading-6 text-zinc-500">
                {isGuest
                  ? "Ask a question to get a fast, rule-based answer. Sign in to use the AI model or upload documents."
                  : "Upload a document and ask questions. Get focused answers based on your documents."}
              </p>
            </div>

            {/* Suggestions */}
            {/* <div className="grid gap-3 sm:grid-cols-3">
              {suggestions.map((item) => (
                <button
                  key={item.title}
                  onClick={() => handleSend(item.prompt)}
                  className="group rounded-2xl border border-zinc-200 bg-white p-4 text-left transition duration-200 hover:-translate-y-0.5 hover:border-zinc-400 hover:shadow-lg hover:shadow-zinc-200/40 dark:border-zinc-800 dark:bg-zinc-900/50 dark:hover:border-zinc-600 dark:hover:shadow-black/20"
                >
                  <h3 className="text-sm font-medium">{item.title}</h3>
                  <p className="mt-2 text-xs leading-5 text-zinc-500">
                    {item.description}
                  </p>
                  <span className="mt-4 block text-sm text-zinc-400 transition group-hover:translate-x-1 group-hover:text-zinc-900 dark:group-hover:text-white">
                    →
                  </span>
                </button>
              ))}
            </div> */}
          </div>
        ) : (
          <div className="mx-auto max-w-3xl space-y-8 px-5 py-8 sm:px-8">
            {messages.map((message) => {
              const isUser = message.role === "user";

              return (
                <article
                  key={message.id}
                  className={`flex gap-3 ${
                    isUser ? "justify-end" : "justify-start"
                  }`}
                >
                  {!isUser && (
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-zinc-900 text-[10px] font-semibold text-white dark:bg-white dark:text-zinc-900">
                      AI
                    </div>
                  )}

                  <div
                    className={`min-w-0 ${isUser ? "max-w-[85%]" : "flex-1"}`}
                  >
                    <div
                      className={`whitespace-pre-wrap break-words text-sm leading-7 ${
                        isUser
                          ? "rounded-2xl rounded-br-md bg-zinc-100 px-4 py-3 text-zinc-800 dark:bg-zinc-800 dark:text-zinc-100"
                          : "pt-0.5 text-zinc-700 dark:text-zinc-300"
                      }`}
                    >
                      {message.content}
                    </div>

                    {!isUser &&
                      (() => {
                        const topSource = (message.sources ?? [])
                          .filter(
                            (s) =>
                              typeof s.score === "number" && s.score >= 0.6,
                          )
                          .reduce<
                            NonNullable<Message["sources"]>[number] | null
                          >((best, curr) => (!best || (curr.score ?? 0) > (best.score ?? 0) ? curr : best), null);

                        if (!topSource) return null;

                        return (
                          <div className="mt-4 rounded-xl border border-zinc-200 bg-white p-3 dark:border-zinc-800 dark:bg-zinc-900/50">
                            <p className="mb-2 text-[11px] font-semibold tracking-wider text-zinc-600">
                              Source
                            </p>
                            <div className="flex items-center justify-between gap-3 text-xs">
                              <span className="min-w-0 truncate text-zinc-600 dark:text-zinc-300">
                                {topSource.source || "Document source"}
                                {topSource.page != null &&
                                  ` · Page ${topSource.page}`}
                              </span>
                              {typeof topSource.score === "number" && (
                                <span className="shrink-0 text-zinc-400">
                                  {(topSource.score * 100).toFixed(0)}%
                                </span>
                              )}
                            </div>
                          </div>
                        );
                      })()}
                  </div>
                </article>
              );
            })}

            {isLoading && (
              <div className="flex items-center gap-3">
                <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-zinc-900 text-[10px] font-semibold text-white dark:bg-white dark:text-zinc-900">
                  AI
                </div>
                <div className="flex items-center gap-1.5 rounded-xl bg-zinc-100 px-4 py-3 dark:bg-zinc-900">
                  {[0, 1, 2].map((item) => (
                    <span
                      key={item}
                      className="h-1.5 w-1.5 animate-bounce rounded-full bg-zinc-400"
                      style={{ animationDelay: `${item * 120}ms` }}
                    />
                  ))}
                </div>
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>
        )}
      </section>

      {/* Composer */}
      <footer className="shrink-0 border-zinc-200/70 bg-white/80 px-4 pb-5 pt-4 backdrop-blur-xl dark:border-zinc-800 dark:bg-zinc-950/80 sm:px-6">
        <div className="mx-auto max-w-3xl">
          <div className="rounded-2xl border border-zinc-200 bg-white p-2 shadow-sm transition focus-within:border-zinc-400 focus-within:shadow-md dark:border-zinc-800 dark:bg-zinc-900 dark:focus-within:border-zinc-600">
            <textarea
              ref={textareaRef}
              rows={1}
              value={input}
              onChange={(event) => setInput(event.target.value)}
              onKeyDown={handleKeyDown}
              placeholder={uploading ? "Uploading document..." : placeholder}
              disabled={uploading || isLoading}
              className="max-h-[150px] min-h-[42px] w-full resize-none bg-transparent px-3 py-2.5 text-sm leading-6 outline-none placeholder:text-zinc-400 disabled:opacity-50"
            />

            <div className="flex items-center justify-between px-1 pb-1">
              {isGuest ? (
                <p className="px-3 py-2 text-xs font-medium text-zinc-500">
                  Guest mode · Rule-based only
                </p>
              ) : (
                <div className="flex items-center gap-6">
                  <button
                    type="button"
                    onClick={() => fileInputRef.current?.click()}
                    disabled={uploading || isLoading}
                    aria-label="Upload PDF"
                    title="Upload PDF"
                    className="flex items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium text-zinc-500 transition hover:bg-zinc-100 hover:text-zinc-900 disabled:opacity-40 dark:hover:bg-zinc-800 dark:hover:text-white"
                  >
                    <div className="flex">
                      <BsPaperclip className="h-4 w-4" />
                      <span>{uploading ? "Uploading..." : "Attach PDF"}</span>
                    </div>
                  </button>
                  {/* Files */}
                  <div className="flex justify-center items-center max-h-24 flex-wrap gap-2 overflow-y-auto ">
                    {/* <span className="text-red-500 text-[12px]">PDFs: </span> */}
                    {!filesLoading ? (
                      <div className="flex ">
                        {availableFiles.length === 0 ? (
                          <p className="text-xs text-zinc-400">
                            No documents uploaded yet.
                          </p>
                        ) : (
                          availableFiles.map((file, index) => {
                            const filename = String(
                              file.file_name ?? file.name,
                            );

                            return (
                              <div
                                key={String(file.id ?? filename ?? index)}
                                className="flex items-center gap-2 rounded-lg border border-zinc-200 bg-zinc-50 px-3 py-2 text-xs dark:border-zinc-800 dark:bg-zinc-900"
                              >
                                <span className="max-w-[180px] truncate text-zinc-600 dark:text-zinc-300">
                                  {filename}
                                </span>

                                <button
                                  onClick={() => handleDeleteFile(filename)}
                                  title="Delete PDF"
                                  className="text-zinc-400 hover:text-red-500"
                                >
                                  ✕
                                </button>
                              </div>
                            );
                          })
                        )}
                      </div>
                    ) : (
                      <div className="flex items-center items-center">
                        <span className="text-gray-500 text-[14px]">
                          Loading...
                        </span>
                      </div>
                    )}
                  </div>
                  <input
                    ref={fileInputRef}
                    type="file"
                    accept=".pdf,application/pdf"
                    onChange={handlePDFUpload}
                    disabled={uploading || isLoading}
                    className="hidden"
                  />
                </div>
              )}

              <div className="flex shrink-0 items-center gap-2">
                {!isGuest && (
                  <div
                    aria-label="Response mode"
                    className="flex items-center rounded-xl border border-zinc-200 bg-zinc-50 p-0.5 dark:border-zinc-700 dark:bg-zinc-800/70"
                    role="group"
                  >
                    {(
                      [
                        ["ai", "AI model"],
                        ["rule", "Rule-based"],
                      ] as const
                    ).map(([mode, label]) => (
                      <button
                        key={mode}
                        type="button"
                        aria-pressed={responseMode === mode}
                        onClick={() => setResponseMode(mode)}
                        className={`rounded-[9px] px-2.5 py-1.5 text-[11px] cursor-pointer font-medium transition ${
                          responseMode === mode
                            ? "bg-white text-zinc-900 shadow-sm ring-1 ring-zinc-200/70 dark:bg-zinc-700 dark:text-white dark:ring-zinc-600"
                            : "text-zinc-500 hover:text-zinc-800 dark:text-zinc-400 dark:hover:text-zinc-100"
                        }`}
                      >
                        {label}
                      </button>
                    ))}
                  </div>
                )}

                <button
                  onClick={() => handleSend()}
                  disabled={!input.trim() || isLoading || uploading}
                  aria-label="Send message"
                  className="flex h-9 w-9 items-center cursor-pointer justify-center rounded-xl bg-zinc-900 text-white transition hover:bg-zinc-700 disabled:cursor-not-allowed disabled:opacity-30 dark:bg-white dark:text-zinc-900 dark:hover:bg-zinc-200"
                >
                  <svg
                    viewBox="0 0 24 24"
                    fill="none"
                    className="h-4 w-4"
                    stroke="currentColor"
                    strokeWidth="2"
                  >
                    <path
                      d="M12 19V5m-7 7 7-7 7 7"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    />
                  </svg>
                </button>
              </div>
            </div>
          </div>

          <p className="mt-3 text-center text-[10px] text-zinc-400">
            AI can make mistakes. Verify important information.
            <span className="mx-1.5">·</span>
            Enter to send, Shift + Enter for a new line
          </p>
        </div>
      </footer>
    </main>
  );
};

export default Chat;
