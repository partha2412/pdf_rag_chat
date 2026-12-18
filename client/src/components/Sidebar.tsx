import React from "react";
import type { ChatSession } from "../types/chat";

interface SidebarProps {
  sessions: ChatSession[];
  activeSessionId: string;
  isOpen: boolean;
  onCloseMobile: () => void;
  onSelectSession: (id: string) => void;
  onNewChat: () => void;
  onDeleteSession: (id: string) => void;
}

export const Sidebar: React.FC<SidebarProps> = ({
  sessions,
  activeSessionId,
  isOpen,
  onCloseMobile,
  onSelectSession,
  onNewChat,
  onDeleteSession,
}) => {
  return (
    <>
      {/* Mobile overlay */}
      {isOpen && (
        <div
          onClick={onCloseMobile}
          className="fixed inset-0 z-40 bg-black/30 backdrop-blur-[2px] md:hidden"
        />
      )}

      <aside
        className={`fixed inset-y-0 h-screen left-0 z-50 flex w-[280px] shrink-0 flex-col overflow-hidden border-r border-zinc-200/70 bg-[#fcfcfc] transition-transform duration-300 ease-out dark:border-zinc-800 dark:bg-[#0c0c0e] md:relative md:z-10 md:translate-x-0 ${
          isOpen ? "translate-x-0" : "-translate-x-full md:hidden"
        }`}
      >
        {/* Brand */}
        <div className="flex h-[62px] shrink-0 items-center justify-between border-b border-zinc-200/70 px-5 dark:border-zinc-800">
          <div className="flex items-center gap-3">
            <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-zinc-900 text-[11px] font-bold tracking-tight text-white dark:bg-white dark:text-zinc-900">
              P
            </div>
            <div>
              <p className="text-sm font-semibold tracking-tight text-zinc-900 dark:text-zinc-100">
                PDF RAG
              </p>
              <p className="text-[10px] text-zinc-400">Document intelligence</p>
            </div>
          </div>

          <button
            onClick={onCloseMobile}
            aria-label="Close sidebar"
            className="rounded-lg p-2 text-zinc-400 transition hover:bg-zinc-100 hover:text-zinc-900 dark:hover:bg-zinc-800 md:hidden"
          >
            <svg
              viewBox="0 0 24 24"
              fill="none"
              className="h-4 w-4"
              stroke="currentColor"
              strokeWidth="1.8"
            >
              <path d="m18 6-12 12M6 6l12 12" strokeLinecap="round" />
            </svg>
          </button>
        </div>

        {/* New chat */}
        <div className="px-4 pb-5 pt-5">
          <button
            onClick={() => {
              onNewChat();
              onCloseMobile();
            }}
            className="group flex w-full items-center justify-between rounded-xl bg-zinc-900 px-3.5 py-3 text-sm font-medium text-white shadow-sm transition hover:bg-zinc-700 dark:bg-zinc-100 dark:text-zinc-900 dark:hover:bg-white"
          >
            <span className="flex items-center gap-2.5">
              <svg
                viewBox="0 0 24 24"
                fill="none"
                className="h-4 w-4"
                stroke="currentColor"
                strokeWidth="1.8"
              >
                <path d="M12 5v14m-7-7h14" strokeLinecap="round" />
              </svg>
              New conversation
            </span>
            <span className="text-[10px] text-white/50 dark:text-zinc-500">
              ⌘ K
            </span>
          </button>
        </div>

        {/* Conversation list */}
        <div className="flex-1 overflow-y-auto px-3">
          <div className="mb-3 flex items-center justify-between px-2">
            <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-zinc-400">
              Conversations
            </p>
            <span className="text-[10px] text-zinc-400">{sessions.length}</span>
          </div>

          {sessions.length === 0 ? (
            <div className="mx-2 rounded-xl border border-dashed border-zinc-200 px-3 py-6 text-center dark:border-zinc-800">
              <p className="text-xs font-medium text-zinc-500">
                No conversations yet
              </p>
              <p className="mt-1 text-[11px] text-zinc-400">
                Start a new conversation.
              </p>
            </div>
          ) : (
            <div className="space-y-1">
              {[...sessions]
                .sort(
                  (a, b) =>
                    new Date(b.updatedAt).getTime() -
                    new Date(a.updatedAt).getTime(),
                )
                .map((session) => {
                  const isActive = session.id === activeSessionId;

                  return (
                    <div
                      key={session.id}
                      className={`group flex items-center gap-2 rounded-xl px-3 py-2.5 transition ${
                        isActive
                          ? "bg-zinc-100 dark:bg-zinc-800/80"
                          : "hover:bg-zinc-100/70 dark:hover:bg-zinc-900"
                      }`}
                    >
                      <button
                        onClick={() => {
                          onSelectSession(session.id);
                          onCloseMobile();
                        }}
                        className="flex min-w-0 flex-1 items-center gap-2.5 text-left"
                      >
                        <svg
                          viewBox="0 0 24 24"
                          fill="none"
                          className={`h-4 w-4 shrink-0 ${
                            isActive
                              ? "text-zinc-700 dark:text-zinc-200"
                              : "text-zinc-400"
                          }`}
                          stroke="currentColor"
                          strokeWidth="1.6"
                        >
                          <path
                            d="M7 3.75h7l5 5v11.5H7a2 2 0 0 1-2-2v-12.5a2 2 0 0 1 2-2Z"
                            strokeLinejoin="round"
                          />
                          <path
                            d="M14 3.75v5h5M9 13h6M9 16h6"
                            strokeLinecap="round"
                          />
                        </svg>

                        <span
                          className={`truncate text-xs ${
                            isActive
                              ? "font-semibold text-zinc-900 dark:text-zinc-100"
                              : "font-medium text-zinc-600 dark:text-zinc-400"
                          }`}
                        >
                          {session.title || "New conversation"}
                        </span>
                      </button>

                      <button
                        onClick={() => onDeleteSession(session.id)}
                        aria-label={`Delete ${session.title}`}
                        title="Delete conversation"
                        className="shrink-0 rounded-md p-1.5 text-zinc-400 opacity-100 transition cursor-pointer hover:bg-red-50 hover:text-red-500 dark:hover:bg-red-950/40 sm:opacity-0 sm:group-hover:opacity-100 sm:focus:opacity-100"
                      >
                        <svg
                          viewBox="0 0 24 24"
                          fill="none"
                          className="h-3.5 w-3.5"
                          stroke="currentColor"
                          strokeWidth="1.7"
                        >
                          <path
                            d="M4 7h16M10 11v6m4-6v6M5.5 7l1 13h11l1-13M9 7V4h6v3"
                            strokeLinecap="round"
                            strokeLinejoin="round"
                          />
                        </svg>
                      </button>
                    </div>
                  );
                })}
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="mt-auto shrink-0 border-t border-zinc-200/70 p-4 dark:border-zinc-800">
          <div className="flex items-center gap-3 rounded-xl px-2 py-2">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-zinc-200 bg-white text-xs font-semibold text-zinc-700 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200">
              AI
            </div>

            <div className="min-w-0">
              <p className="truncate text-xs font-semibold text-zinc-800 dark:text-zinc-200">
                Workspace
              </p>
              <p className="mt-0.5 truncate text-[10px] text-zinc-400">
                PDF RAG · AI Assistant
              </p>
            </div>

            <span className="ml-auto h-1.5 w-1.5 rounded-full bg-emerald-500" />
          </div>
        </div>
      </aside>
    </>
  );
};

export default Sidebar;
