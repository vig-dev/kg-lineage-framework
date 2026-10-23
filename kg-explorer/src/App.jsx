import { useEffect, useState } from 'react'
import CompleteGraphExplorer from './CompleteGraphExplorer.jsx'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

export default function App() {
  const [interfaces, setInterfaces] = useState([])
  const [error, setError] = useState('')
  useEffect(() => {
    fetch(`${API_BASE_URL}/metadata/interfaces`)
      .then(async (response) => {
        if (!response.ok) throw new Error('The backend could not provide interface metadata.')
        return response.json()
      })
      .then(setInterfaces)
      .catch((reason) => setError(reason.message))
  }, [])
  if (error) return <main className="app-shell"><div className="notice error">{error}</div></main>
  return <CompleteGraphExplorer interfaces={interfaces} />
}
