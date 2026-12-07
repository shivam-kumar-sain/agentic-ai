import { createAsyncThunk, createSlice } from '@reduxjs/toolkit'
import { api } from '@/lib/api'
import { toMessage } from '@/lib/utils'
import type {
  DocumentItem,
  KnowledgeBase,
  RequestStatus,
} from '@/types'

interface KnowledgeState {
  bases: KnowledgeBase[]
  basesStatus: RequestStatus
  basesError: string | null
  documents: DocumentItem[]
  documentsKbId: string | null
  documentsStatus: RequestStatus
  documentsError: string | null
  uploading: boolean
}

const initialState: KnowledgeState = {
  bases: [],
  basesStatus: 'idle',
  basesError: null,
  documents: [],
  documentsKbId: null,
  documentsStatus: 'idle',
  documentsError: null,
  uploading: false,
}

export const fetchKnowledgeBases = createAsyncThunk<
  KnowledgeBase[],
  void,
  { rejectValue: string }
>('knowledge/fetchBases', async (_, { rejectWithValue }) => {
  try {
    const envelope = await api.getEnvelope<KnowledgeBase[]>(
      '/knowledge-bases?page=1&page_size=100',
    )
    return envelope.data ?? []
  } catch (error) {
    return rejectWithValue(toMessage(error))
  }
})

export const createKnowledgeBase = createAsyncThunk<
  KnowledgeBase,
  { name: string; description: string },
  { rejectValue: string }
>('knowledge/createBase', async (payload, { rejectWithValue }) => {
  try {
    return await api.post<KnowledgeBase>('/knowledge-bases', payload)
  } catch (error) {
    return rejectWithValue(toMessage(error))
  }
})

export const updateKnowledgeBase = createAsyncThunk<
  KnowledgeBase,
  { id: string; patch: { name?: string; description?: string } },
  { rejectValue: string }
>('knowledge/updateBase', async ({ id, patch }, { rejectWithValue }) => {
  try {
    return await api.patch<KnowledgeBase>(`/knowledge-bases/${id}`, patch)
  } catch (error) {
    return rejectWithValue(toMessage(error))
  }
})

export const deleteKnowledgeBase = createAsyncThunk<string, string, { rejectValue: string }>(
  'knowledge/deleteBase',
  async (id, { rejectWithValue }) => {
    try {
      await api.delete(`/knowledge-bases/${id}`)
      return id
    } catch (error) {
      return rejectWithValue(toMessage(error))
    }
  },
)

export const fetchDocuments = createAsyncThunk<
  { knowledgeBaseId: string; documents: DocumentItem[] },
  string,
  { rejectValue: string }
>('knowledge/fetchDocuments', async (knowledgeBaseId, { rejectWithValue }) => {
  try {
    const envelope = await api.getEnvelope<DocumentItem[]>(
      `/knowledge-bases/${knowledgeBaseId}/documents?page=1&page_size=100`,
    )
    return { knowledgeBaseId, documents: envelope.data ?? [] }
  } catch (error) {
    return rejectWithValue(toMessage(error))
  }
})

export const uploadDocument = createAsyncThunk<
  DocumentItem,
  { knowledgeBaseId: string; file: File },
  { rejectValue: string }
>('knowledge/uploadDocument', async ({ knowledgeBaseId, file }, { rejectWithValue }) => {
  try {
    const form = new FormData()
    form.append('file', file)
    const result = await api.postForm<{ document: DocumentItem; processing: string }>(
      `/knowledge-bases/${knowledgeBaseId}/documents`,
      form,
    )
    return result.document
  } catch (error) {
    return rejectWithValue(toMessage(error))
  }
})

export const reindexDocument = createAsyncThunk<
  DocumentItem,
  { documentId: string; knowledgeBaseId: string },
  { rejectValue: string }
>('knowledge/reindexDocument', async ({ documentId }, { rejectWithValue }) => {
  try {
    const result = await api.post<{ document: DocumentItem; processing: string }>(
      `/documents/${documentId}/reindex`,
    )
    return result.document
  } catch (error) {
    return rejectWithValue(toMessage(error))
  }
})

export const deleteDocument = createAsyncThunk<
  { documentId: string; knowledgeBaseId: string },
  { documentId: string; knowledgeBaseId: string },
  { rejectValue: string }
>('knowledge/deleteDocument', async ({ documentId, knowledgeBaseId }, { rejectWithValue }) => {
  try {
    await api.delete(`/documents/${documentId}`)
    return { documentId, knowledgeBaseId }
  } catch (error) {
    return rejectWithValue(toMessage(error))
  }
})

const knowledgeSlice = createSlice({
  name: 'knowledge',
  initialState,
  reducers: {},
  extraReducers: (builder) => {
    builder
      .addCase(fetchKnowledgeBases.pending, (state) => {
        state.basesStatus = 'loading'
        state.basesError = null
      })
      .addCase(fetchKnowledgeBases.fulfilled, (state, action) => {
        state.bases = action.payload
        state.basesStatus = 'succeeded'
      })
      .addCase(fetchKnowledgeBases.rejected, (state, action) => {
        state.basesStatus = 'failed'
        state.basesError = action.payload ?? 'Unable to load knowledge bases'
      })
      .addCase(createKnowledgeBase.fulfilled, (state, action) => {
        state.bases.unshift(action.payload)
      })
      .addCase(updateKnowledgeBase.fulfilled, (state, action) => {
        const index = state.bases.findIndex((base) => base.id === action.payload.id)
        if (index >= 0) state.bases[index] = action.payload
      })
      .addCase(deleteKnowledgeBase.fulfilled, (state, action) => {
        state.bases = state.bases.filter((base) => base.id !== action.payload)
        if (state.documentsKbId === action.payload) {
          state.documents = []
          state.documentsKbId = null
        }
      })
      .addCase(fetchDocuments.pending, (state) => {
        state.documentsStatus = 'loading'
        state.documentsError = null
      })
      .addCase(fetchDocuments.fulfilled, (state, action) => {
        state.documentsKbId = action.payload.knowledgeBaseId
        state.documents = action.payload.documents
        state.documentsStatus = 'succeeded'
      })
      .addCase(fetchDocuments.rejected, (state, action) => {
        state.documentsStatus = 'failed'
        state.documentsError = action.payload ?? 'Unable to load documents'
      })
      .addCase(uploadDocument.pending, (state) => {
        state.uploading = true
      })
      .addCase(uploadDocument.fulfilled, (state, action) => {
        state.uploading = false
        if (state.documentsKbId === action.payload.knowledge_base_id) {
          state.documents.unshift(action.payload)
        }
      })
      .addCase(uploadDocument.rejected, (state) => {
        state.uploading = false
      })
      .addCase(reindexDocument.fulfilled, (state, action) => {
        const index = state.documents.findIndex((doc) => doc.id === action.payload.id)
        if (index >= 0) state.documents[index] = action.payload
      })
      .addCase(deleteDocument.fulfilled, (state, action) => {
        state.documents = state.documents.filter(
          (doc) => doc.id !== action.payload.documentId,
        )
      })
  },
})

export default knowledgeSlice.reducer
