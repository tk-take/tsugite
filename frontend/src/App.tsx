/**
 * ルートレイアウトコンポーネント。
 * Sidebar + MainArea の2カラム構成で、currentView に応じてメインエリアの表示を切り替える。
 */
import { useState } from "react";
import { CreateView } from "./components/create-view/CreateView.tsx";
import { FilesView } from "./components/files-view/FilesView.tsx";
import { ListView } from "./components/list-view/ListView.tsx";
import { Sidebar } from "./components/sidebar/Sidebar.tsx";
import { TaskView } from "./components/task-view/TaskView.tsx";
import { useTaskEvents } from "./hooks/useTaskEvents.ts";

/** メインエリアのビュー種別 */
type CurrentView = "task" | "list" | "create" | "files";

/** WebSocketイベントの購読とビュー状態管理を担うアプリ本体 */
function AppContent() {
  useTaskEvents();

  const [currentView, setCurrentView] = useState<CurrentView>("task");
  const [selectedTaskId, setSelectedTaskId] = useState<string | null>(null);
  const [sidebarTab, setSidebarTab] = useState<"tasks" | "list" | "files">(
    "tasks",
  );

  function handleTaskSelect(taskId: string) {
    setSelectedTaskId(taskId);
    setCurrentView("task");
  }

  function handleTabChange(tab: "tasks" | "list" | "files") {
    setSidebarTab(tab);
    if (tab === "list") {
      setCurrentView("list");
    } else if (tab === "files") {
      setCurrentView("files");
    } else {
      setCurrentView("task");
    }
  }

  function handleCreateClick() {
    setCurrentView("create");
  }

  function handleTaskCreated(taskId: string) {
    setSelectedTaskId(taskId);
    setCurrentView("task");
  }

  return (
    <div className="flex h-screen bg-bg">
      <Sidebar
        sidebarTab={sidebarTab}
        selectedTaskId={selectedTaskId}
        onTabChange={handleTabChange}
        onTaskSelect={handleTaskSelect}
        onCreateClick={handleCreateClick}
      />
      <main className="flex-1 overflow-hidden">
        {currentView === "task" && selectedTaskId && (
          <TaskView taskId={selectedTaskId} />
        )}
        {currentView === "task" && !selectedTaskId && (
          <div className="flex items-center justify-center h-full text-text2">
            タスクを選択してください
          </div>
        )}
        {currentView === "list" && <ListView onTaskSelect={handleTaskSelect} />}
        {currentView === "files" && <FilesView />}
        {currentView === "create" && (
          <CreateView
            onTaskCreated={handleTaskCreated}
            onCancel={() => {
              setCurrentView(selectedTaskId ? "task" : "list");
            }}
          />
        )}
      </main>
    </div>
  );
}

export default function App() {
  return <AppContent />;
}
