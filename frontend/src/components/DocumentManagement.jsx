import React, { useState, useEffect, useRef } from 'react'

export default function DocumentManagement() {
  const [documents, setDocuments] = useState([])
  const [loading, setLoading] = useState(true)
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState(null)
  
  const fileInputRef = useRef(null)

  const fetchDocuments = async () => {
    try {
      const res = await fetch('http://localhost:8000/api/documents/')
      if (!res.ok) throw new Error('Failed to fetch documents')
      const data = await res.json()
      setDocuments(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchDocuments()
  }, [])

  const handleFileUpload = async (event) => {
    const file = event.target.files[0]
    if (!file) return

    setUploading(true)
    setError(null)
    
    const formData = new FormData()
    formData.append('file', file)

    try {
      const res = await fetch('http://localhost:8000/api/documents/upload', {
        method: 'POST',
        body: formData
      })
      if (!res.ok) {
        const errorData = await res.json()
        throw new Error(errorData.detail || 'Upload failed')
      }
      await fetchDocuments()
    } catch (err) {
      setError(err.message)
    } finally {
      setUploading(false)
      if (fileInputRef.current) {
        fileInputRef.current.value = ''
      }
    }
  }

  const handleDelete = async (docId) => {
    try {
      const res = await fetch(`http://localhost:8000/api/documents/${docId}`, {
        method: 'DELETE'
      })
      if (!res.ok) throw new Error('Failed to delete document')
      await fetchDocuments()
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div className="doc-management">
      <h2>Document Library</h2>
      <p className="doc-subtitle">Upload context for Hybrid RAG</p>
      
      {error && <div className="error-banner">{error}</div>}
      
      <div className="upload-section">
        <input 
          type="file" 
          ref={fileInputRef} 
          onChange={handleFileUpload} 
          style={{ display: 'none' }} 
          accept=".pdf,.docx,.txt,.md,.csv,.xlsx"
        />
        <button 
          className="btn-primary" 
          onClick={() => fileInputRef.current?.click()}
          disabled={uploading}
        >
          {uploading ? 'Uploading...' : 'Upload Document'}
        </button>
      </div>

      <div className="document-list">
        {loading ? (
          <p>Loading documents...</p>
        ) : documents.length === 0 ? (
          <p className="empty-state">No documents uploaded yet.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Filename</th>
                <th>Type</th>
                <th>Document ID</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {documents.map((doc) => (
                <tr key={doc.document_id}>
                  <td>{doc.filename}</td>
                  <td>{doc.file_type}</td>
                  <td><code className="text-sm text-gray-500">{doc.document_id.substring(0,8)}...</code></td>
                  <td>
                    <button className="btn-secondary" onClick={() => handleDelete(doc.document_id)}>Delete</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}
