
import { useCallback, useEffect, useRef, useState } from "react";
import Chat, { type ResponseMode } from "./components/Chat";
import Sidebar from "./components/Sidebar";
import type { ChatSession, Message } from "./types/chat";
import type { AuthUser } from "./service/api";

import {
  askQuestion,
  createNewChat,
  getChatSessions,
  getChatHistory,
  deleteChatSession,
  type AnswerMethod,
} from "./service/api";

interface ChatContainerProps {
  user: AuthUser | null;
  isGuest: boolean;
  onLogout?: () => Promise<void>;
  onExitGuest: () => void;
}

const ChatContainer = ({
  user,
  isGuest,
  onLogout,
  onExitGuest,
}: ChatContainerProps) => {
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [activeSessionId, setActiveSessionId] = useState("");
  const [isSidebarOpen, setIsSidebarOpen] = useState(true);
  const [isInitializing, setIsInitializing] = useState(true);

  const initialized = useRef(false);
  const activeSessionIdRef = useRef("");

  const activeSession = sessions.find(
    (session) => session.id === activeSessionId,
  );

  const setActiveSession = (id: string) => {
    activeSessionIdRef.current = id;
    setActiveSessionId(id);
  };

  // Load conversation history
  const loadHistory = async (sessionId: string) => {
    try {
      const data = await getChatHistory(sessionId);

      const messages: Message[] = data.messages.map((message, index) => ({
        id: message.id || `${sessionId}-${index}`,
        role: message.role,
        content: message.content,
        sources: message.sources,
        timestamp: message.timestamp,
      }));

      setSessions((prev) =>
        prev.map((session) =>
          session.id === sessionId ? { ...session, messages } : session,
        ),
      );
    } catch (error) {
      console.error("Failed to load history:", error);
    }
  };

  // Create conversation
  const [isCreatingChat, setIsCreatingChat] = useState(false);

  const handleNewChat = useCallback(async () => {
    if (isGuest) {
      const newSession: ChatSession = {
        id: `guest-${crypto.randomUUID()}`,
        title: "Guest chat",
        messages: [],
        updatedAt: new Date().toISOString(),
      };
      setSessions((prev) => [newSession, ...prev]);
      setActiveSession(newSession.id);
      return;
    }

    if (isCreatingChat) return;

    try {
      setIsCreatingChat(true);

      const data = await createNewChat();

      if (!data?.session_id) {
        throw new Error("Invalid response: session_id missing");
      }

      const newSession: ChatSession = {
        id: data.session_id,
        title: "New chat",
        messages: [],
        updatedAt: new Date().toISOString(),
      };

      setSessions((prev) => [newSession, ...prev]);
      activeSessionIdRef.current = newSession.id;
      setActiveSessionId(newSession.id);
    } catch (error) {
      console.error("Failed to create chat:", error);
    } finally {
      setIsCreatingChat(false);
    }
  }, [isCreatingChat, isGuest]);

  // Initialize conversations
  useEffect(() => {
    if (initialized.current) return;
    initialized.current = true;

    const initialize = async () => {
      try {
        if (isGuest) {
          const guestSession: ChatSession = {
            id: `guest-${crypto.randomUUID()}`,
            title: "Guest chat",
            messages: [],
            updatedAt: new Date().toISOString(),
          };
          setSessions([guestSession]);
          setActiveSession(guestSession.id);
          return;
        }

        const data = await getChatSessions();

        const loadedSessions: ChatSession[] = data.chats.map((chat) => ({
          id: chat.session_id,
          title: chat.title,
          messages: [],
          updatedAt: chat.updated_at || "Recently",
        }));

        if (loadedSessions.length > 0) {
          setSessions(loadedSessions);
          setActiveSession(loadedSessions[0].id);

          await loadHistory(loadedSessions[0].id);
        } else {
          await handleNewChat();
        }
      } catch (error) {
        console.error("Failed to initialize:", error);
      } finally {
        setIsInitializing(false);
      }
    };

    initialize();
  }, [handleNewChat, isGuest]);

  // Select conversation
  const handleSelectSession = async (sessionId: string) => {
    setActiveSession(sessionId);
    if (!isGuest) await loadHistory(sessionId);
  };

  // Send message
  const handleSend = async (
    message: string,
    mode: ResponseMode,
  ): Promise<{ answer: string; sources: import("./types/chat").SourceChunk[] }> => {
    const sessionId = activeSessionIdRef.current;

    if (!sessionId) {
      throw new Error("No active conversation");
    }

    const method: AnswerMethod =
      isGuest || mode === "rule" ? "rule_based" : "llm";
    const topK = 5;
    const data = await askQuestion(
      message,
      isGuest ? undefined : sessionId,
      topK,
      method,
    );
    return {
      answer: data.answer,
      sources: (data.sources ?? []).slice(0, topK),
    };
  };

  // Update messages
  const handleMessagesChange = (updatedMessages: Message[]) => {
    const sessionId = activeSessionIdRef.current;
    if (!sessionId) return;

    setSessions((prev) =>
      prev.map((session) => {
        if (session.id !== sessionId) return session;

        const firstUserMessage = updatedMessages.find(
          (message) => message.role === "user",
        );

        return {
          ...session,
          title:
            session.title === "New chat" && firstUserMessage
              ? firstUserMessage.content.slice(0, 32)
              : session.title,
          messages: updatedMessages,
          updatedAt: "Just now",
        };
      }),
    );
  };

  // Delete conversation
  const handleDeleteSession = async (id: string) => {
    try {
      if (!isGuest) await deleteChatSession(id);

      const remaining = sessions.filter((session) => session.id !== id);
      setSessions(remaining);

      if (activeSessionIdRef.current === id) {
        if (remaining.length > 0) {
          if (isGuest) setActiveSession(remaining[0].id);
          else await handleSelectSession(remaining[0].id);
        } else {
          setActiveSession("");
          await handleNewChat();
        }
      }
    } catch (error) {
      console.error("Failed to delete chat:", error);
    }
  };

  // Keyboard shortcut: Ctrl/Cmd + B
  useEffect(() => {
    const handleShortcut = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "b") {
        event.preventDefault();
        setIsSidebarOpen((prev) => !prev);
      }
    };

    window.addEventListener("keydown", handleShortcut);
    return () => window.removeEventListener("keydown", handleShortcut);
  }, []);

  if (isInitializing) {
    return (
      <div className="flex h-dvh items-center justify-center bg-[#fafafa] dark:bg-[#09090b]">
        <div className="flex items-center gap-3 text-sm text-zinc-500">
          <span className="h-4 w-4 animate-spin rounded-full border-2 border-zinc-300 border-t-zinc-900 dark:border-zinc-700 dark:border-t-white" />
          Loading conversations...
        </div>
      </div>
    );
  }

  if (!activeSession) {
    return (
      <div className="flex h-dvh items-center justify-center bg-[#fafafa] dark:bg-[#09090b]">
        <button
          onClick={handleNewChat}
          className="rounded-xl bg-zinc-900 px-5 py-3 text-sm font-medium text-white dark:bg-white dark:text-zinc-900"
        >
          Start a new conversation
        </button>
      </div>
    );
  }

  return (
    <div className="flex h-dvh w-full overflow-hidden bg-[#fafafa] dark:bg-[#09090b]">
      {/* Desktop sidebar: participates in flex layout */}
      <div
        className={`hidden h-full shrink-0 overflow-hidden transition-[width] duration-300 ease-in-out md:block ${
          isSidebarOpen ? "w-[280px]" : "w-0"
        }`}
      >
        {isSidebarOpen && (
          <Sidebar
            sessions={sessions}
            activeSessionId={activeSession.id}
            isOpen={true}
            onCloseMobile={() => setIsSidebarOpen(false)}
            onSelectSession={handleSelectSession}
            onNewChat={handleNewChat}
            onDeleteSession={handleDeleteSession}
          />
        )}
      </div>

      {/* Mobile sidebar */}
      <div className="md:hidden">
        <Sidebar
          sessions={sessions}
          activeSessionId={activeSession.id}
          isOpen={isSidebarOpen}
          onCloseMobile={() => setIsSidebarOpen(false)}
          onSelectSession={handleSelectSession}
          onNewChat={handleNewChat}
          onDeleteSession={handleDeleteSession}
        />
      </div>

      {/* Main content */}
      <main className="flex min-w-0 flex-1 flex-col overflow-hidden">
        <Chat
          title={activeSession.title}
          messages={activeSession.messages}
          onMessagesChange={handleMessagesChange}
          onSendMessage={handleSend}
          onNewChat={handleNewChat}
          onToggleSidebar={() => setIsSidebarOpen((prev) => !prev)}
          isGuest={isGuest}
          onSignIn={isGuest ? onExitGuest : undefined}
          userEmail={user?.email}
          onLogout={onLogout}
        />
      </main>
    </div>
  );
};

export default ChatContainer;
