import { useQuery } from "@tanstack/react-query";
import { apiClient } from "./utils/apiClient";

function App() {
  const { data: files, isLoading } = useQuery({
    queryKey: ["files"],
    queryFn: () => apiClient.get<Array<{ id: string; name: string; path: string; size: number; ingested: boolean }>>("/api/files/"),
  });

  return (
    <div style={{ padding: "1rem", fontFamily: "system-ui" }}>
      <h1>RAG Frontend</h1>
      <p>Selective ingestion and chunk preview.</p>
      <h2>Files</h2>
      {isLoading && <p>Loading...</p>}
      {files && (
        <ul>
          {files.map((f) => (
            <li key={f.id}>
              {f.name} ({f.size} bytes) {f.ingested ? " [ingested]" : ""}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export default App;
