import { Layout } from './componentes/layout/Layout';
import { ProveedorSimulacion } from './estado/ContextoSimulacion';

export function App() {
  return (
    <ProveedorSimulacion>
      <Layout />
    </ProveedorSimulacion>
  );
}

export default App;
