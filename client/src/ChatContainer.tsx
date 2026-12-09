import { useEffect, useRef, useState } from "react";
import Chat from "./components/Chat";
import Sidebar from "./components/Sidebar";
import type { ChatSession, Message } from "./types/chat";

import {
  askQuestion,
  createNewChat,
  getChatSessions,
  getChatHistory,
  deleteChatSession,
} from "./service/api";

const ChatContainer = () => {
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [activeSessionId, setActiveSessionId] = useState("");
  const [isSidebarOpen, setIsSidebarOpen] = useState(true);
  const [isInitializing, setIsInitializing] = useState(true);

  const initialized = useRef(false);

  const activeSession = sessions.find(
    (session) => session.id === activeSessionId,
  );

  // Load conversations from MongoDB
  useEffect(() => {
    if (initialized.current) return;
    initialized.current = true;

    const initialize = async () => {
      try {
        const data = await getChatSessions();

        const loadedSessions: ChatSession[] = data.chats.map((chat) => ({
          id: chat.session_id,
          title: chat.title,
          messages: [],
          updatedAt: chat.updated_at || "Recently",
        }));

        if (loadedSessions.length > 0) {
          setSessions(loadedSessions);
          setActiveSessionId(loadedSessions[0].id);
        } else {
          const data = await createNewChat();

          const newSession: ChatSession = {
            id: data.session_id,
            title: "New chat",
            messages: [],
            updatedAt: "Just now",
          };

          setSessions([newSession]);
          setActiveSessionId(newSession.id);
        }
      } catch (error) {
        console.error("Failed to load chats:", error);
      } finally {
        setIsInitializing(false);
      }
    };

    initialize();
  }, []);

  // Create a new backend conversation
  const handleNewChat = async () => {
    try {
      const data = await createNewChat();

      const newSession: ChatSession = {
        id: data.session_id,
        title: "New chat",
        messages: [],
        updatedAt: "Just now",
      };

      setSessions((prev) => [newSession, ...prev]);
      setActiveSessionId(newSession.id);
    } catch (error) {
      console.error("Failed to create chat:", error);
    }
  };

  // Send message to the active backend conversation
  const handleSend = async (message: string): Promise<string> => {
    if (!activeSessionId) {
      throw new Error("No active conversation");
    }

    const data = await askQuestion(message, activeSessionId, 5);

    return data.answer;
  };

  // Load conversation history when selecting a chat
  const handleSelectSession = async (sessionId: string) => {
    setActiveSessionId(sessionId);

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
      console.error("Failed to load chat history:", error);
    }
  };

  // Update frontend messages
  const handleMessagesChange = (updatedMessages: Message[]) => {
    if (!activeSessionId) return;

    setSessions((prev) =>
      prev.map((session) => {
        if (session.id !== activeSessionId) return session;

        const firstUserMessage = updatedMessages.find(
          (message) => message.role === "user",
        );

        const title =
          session.title === "New chat" && firstUserMessage
            ? firstUserMessage.content.slice(0, 32)
            : session.title;

        return {
          ...session,
          title,
          messages: updatedMessages,
          updatedAt: "Just now",
        };
      }),
    );
  };

  // Delete conversation from MongoDB
  const handleDeleteSession = async (id: string) => {
    try {
      await deleteChatSession(id);

      const remaining = sessions.filter((session) => session.id !== id);

      setSessions(remaining);

      if (activeSessionId === id) {
        if (remaining.length > 0) {
          await handleSelectSession(remaining[0].id);
        } else {
          setActiveSessionId("");
          await handleNewChat();
        }
      }
    } catch (error) {
      console.error("Failed to delete chat:", error);
    }
  };

  if (isInitializing) {
    return (
      <div className="h-screen flex items-center justify-center">
        Loading conversations...
      </div>
    );
  }

  if (!activeSession) {
    return (
      <div className="h-screen flex items-center justify-center">
        <button onClick={handleNewChat}>Start a new conversation</button>
      </div>
    );
  }

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-white dark:bg-zinc-950">
      <Sidebar
        sessions={sessions}
        activeSessionId={activeSession.id}
        isOpen={isSidebarOpen}
        onCloseMobile={() => setIsSidebarOpen(false)}
        onSelectSession={handleSelectSession}
        onNewChat={handleNewChat}
        onDeleteSession={handleDeleteSession}
      />

      <main className="flex-1 h-full min-w-0">
        <Chat
          title={activeSession.title}
          messages={activeSession.messages}
          onMessagesChange={handleMessagesChange}
          onSendMessage={handleSend}
          onNewChat={handleNewChat}
          onToggleSidebar={() => setIsSidebarOpen((prev) => !prev)}
        />
      </main>
    </div>
  );
};

export default ChatContainer;
