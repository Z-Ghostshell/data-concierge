import { Navigate, Route, Routes } from "react-router-dom";
import AppLayout from "./components/AppLayout";
import DocsLayout from "./components/DocsLayout";
import OpsLayout from "./components/OpsLayout";
import DocsNodesPage from "./pages/DocsNodesPage";
import OpsCleanupTab from "./pages/ops/OpsCleanupTab";
import NodeEnvDetail from "./pages/NodeEnvDetail";
import NodeEnvList from "./pages/NodeEnvList";
import PipelineDetail from "./pages/PipelineDetail";
import PipelineList from "./pages/PipelineList";
import RunDetail from "./pages/RunDetail";
import NodeStepDetail from "./pages/NodeStepDetail";
import RunList from "./pages/RunList";
import FeatureEntityDetail from "./pages/FeatureEntityDetail";
import FeatureEntityList from "./pages/FeatureEntityList";
import SignalEntityDetail from "./pages/SignalEntityDetail";
import SignalEntityList from "./pages/SignalEntityList";
import { pipelineListHref } from "./lib/pipelineListFilters";

export default function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route
          path="/"
          element={<Navigate to={pipelineListHref()} replace />}
        />
        <Route path="/pipelines" element={<PipelineList />} />
        <Route path="/pipelines/:id" element={<PipelineDetail />} />
        <Route path="/runs" element={<RunList />} />
        <Route path="/runs/:id" element={<RunDetail />} />
        <Route path="/runs/:id/steps/:nodeId" element={<NodeStepDetail />} />
        <Route path="/node-envs" element={<NodeEnvList />} />
        <Route path="/node-envs/:id" element={<NodeEnvDetail />} />
        <Route path="/signals" element={<SignalEntityList />} />
        <Route path="/signals/:slug" element={<SignalEntityDetail />} />
        <Route path="/features" element={<FeatureEntityList />} />
        <Route path="/features/:slug" element={<FeatureEntityDetail />} />
        <Route path="/ops" element={<OpsLayout />}>
          <Route index element={<Navigate to="cleanup" replace />} />
          <Route path="cleanup" element={<OpsCleanupTab />} />
        </Route>
        <Route path="/docs" element={<DocsLayout />}>
          <Route index element={<Navigate to="nodes" replace />} />
          <Route path="nodes" element={<DocsNodesPage />} />
        </Route>
      </Route>
    </Routes>
  );
}
