import './App.css'
import ImageUploader from './components/ImageUploader'

function App() {
  return (
    <div className="App">
      <header className="hero">
        <div className="hero-copy">
          <h1>VisualCompare</h1>
          <p className="hero-subtitle">
            Compare images using AI and classic visual diff engines for QA, visual regression, and
            UI validation.
          </p>
        </div>
      </header>
      <ImageUploader />
    </div>
  )
}

export default App
