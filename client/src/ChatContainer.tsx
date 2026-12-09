import { useState } from "react";
import Chat from "./components/Chat";
import Sidebar from "./components/Sidebar";
import type { ChatSession, Message } from "./types/chat";
import { askQuestion } from "./service/api";

const createNewSession = (): ChatSession => ({
  id: Date.now().toString(),
  title: "New chat",
  messages: [],
  updatedAt: "Just now",
});

const ChatContainer = () => {
  const [sessions, setSessions] = useState<ChatSession[]>([createNewSession()]);
  const [activeSessionId, setActiveSessionId] = useState<string>(
    sessions[0].id,
  );
  const [isSidebarOpen, setIsSidebarOpen] = useState<boolean>(true);

  const activeSession =
    sessions.find((s) => s.id === activeSessionId) ?? sessions[0];

  const handleSend = async (message: string): Promise<string> => {
    try {
      const data = await askQuestion(message, 5);
      // Supports common FastAPI return keys
      return (
        data.answer ?? data.response ?? data.result ?? JSON.stringify(data)
      );
    } catch (error) {
      console.error("Ask API failed:", error);
      return error instanceof Error
        ? `Error: ${error.message}`
        : "Something went wrong while fetching the answer.";
    }
  };

  const handleNewChat = () => {
    // Reuse current session if it's already empty
    if (activeSession.messages.length === 0) return;

    const newSession = createNewSession();
    setSessions((prev) => [newSession, ...prev]);
    setActiveSessionId(newSession.id);
  };

  const handleMessagesChange = (updatedMessages: Message[]) => {
    setSessions((prev) =>
      prev.map((session) => {
        if (session.id !== activeSession.id) return session;

        // Auto-generate chat title from the first user message
        const firstUserMsg = updatedMessages.find((m) => m.role === "user");
        const autoTitle =
          session.title === "New chat" && firstUserMsg
            ? firstUserMsg.content.slice(0, 32) +
              (firstUserMsg.content.length > 32 ? "..." : "")
            : session.title;

        return {
          ...session,
          title: autoTitle,
          messages: updatedMessages,
        };
      }),
    );
  };

  const handleDeleteSession = (id: string) => {
    setSessions((prev) => {
      const filtered = prev.filter((s) => s.id !== id);
      if (filtered.length === 0) {
        const fresh = createNewSession();
        setActiveSessionId(fresh.id);
        return [fresh];
      }
      if (id === activeSessionId) {
        setActiveSessionId(filtered[0].id);
      }
      return filtered;
    });
  };

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-white dark:bg-zinc-950">
      <Sidebar
        sessions={sessions}
        activeSessionId={activeSession.id}
        isOpen={isSidebarOpen}
        onCloseMobile={() => setIsSidebarOpen(false)}
        onSelectSession={setActiveSessionId}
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
          onToggleSidebar={() => setIsSidebarOpen(prev => !prev)}
        />
      </main>
    </div>
  );
};

export default ChatContainer;
