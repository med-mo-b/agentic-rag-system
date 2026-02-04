"""
RAG Agent - Implements RAG using LangChain
"""
import logging
from typing import Optional, Dict, Any, List

from langchain.agents import AgentExecutor, create_react_agent
from langchain.prompts import PromptTemplate
from langchain.tools import Tool
from tenacity import retry, stop_after_attempt, wait_exponential

from ..schemas import QueryResponse, RetrievedDocument
from ..services.retrieval_service import RetrievalService
from ..services.llm_service import LLMService

logger = logging.getLogger(__name__)


class RAGAgent:
    """RAG Agent using LangChain for retrieval-augmented generation"""
    
    def __init__(
        self,
        retrieval_service: RetrievalService,
        llm_service: LLMService
    ):
        """
        Initialize the RAG Agent
        
        Args:
            retrieval_service: Service for document retrieval
            llm_service: Service for LLM interactions
        """
        self.retrieval_service = retrieval_service
        self.llm_service = llm_service
        self.agent_executor = self._create_agent()
        
        logger.info("RAG Agent initialized")
    
    def _create_agent(self) -> AgentExecutor:
        """Create the LangChain agent with RAG tools"""
        
        # Define RAG tool
        rag_tool = Tool(
            name="DocumentRetrieval",
            func=self._retrieve_documents_sync,
            description=(
                "Retrieves relevant documents from the knowledge base. "
                "Use this tool when you need to find information from ingested documents. "
                "Input should be a search query."
            )
        )
        
        # Define analysis tool
        analysis_tool = Tool(
            name="DocumentAnalysis",
            func=self._analyze_document_sync,
            description=(
                "Analyzes the content of a document in depth. "
                "Use this when you need detailed insights about a specific document. "
                "Input should be the document path or identifier."
            )
        )
        
        tools = [rag_tool, analysis_tool]
        
        # Create prompt template
        prompt = PromptTemplate.from_template("""
You are a helpful AI assistant with access to a document knowledge base.
Your goal is to answer user questions accurately using the available tools.

You have access to the following tools:
{tools}

Tool Names: {tool_names}

Use the following format:

Question: the input question you must answer
Thought: you should always think about what to do
Action: the action to take, should be one of [{tool_names}]
Action Input: the input to the action
Observation: the result of the action
... (this Thought/Action/Action Input/Observation can repeat N times)
Thought: I now know the final answer
Final Answer: the final answer to the original input question

Begin!

Question: {input}
Thought: {agent_scratchpad}
""")
        
        # Create the agent
        llm = self.llm_service.get_langchain_llm()
        agent = create_react_agent(llm, tools, prompt)
        
        # Create executor
        agent_executor = AgentExecutor(
            agent=agent,
            tools=tools,
            verbose=True,
            max_iterations=5,
            handle_parsing_errors=True
        )
        
        return agent_executor
    
    def _retrieve_documents_sync(self, query: str) -> str:
        """Synchronous wrapper for document retrieval"""
        import asyncio
        
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        
        results = loop.run_until_complete(
            self.retrieval_service.retrieve(query, top_k=5)
        )
        
        # Format results
        formatted = []
        for i, doc in enumerate(results, 1):
            formatted.append(
                f"Document {i} (score: {doc['score']:.2f}):\n"
                f"Source: {doc['metadata'].get('source', 'unknown')}\n"
                f"Content: {doc['text'][:500]}...\n"
            )
        
        return "\n\n".join(formatted) if formatted else "No relevant documents found."
    
    def _analyze_document_sync(self, document_id: str) -> str:
        """Synchronous wrapper for document analysis"""
        import asyncio
        
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        
        analysis = loop.run_until_complete(
            self._analyze_document(document_id)
        )
        
        return analysis
    
    async def _analyze_document(self, document_id: str) -> str:
        """Analyze a specific document"""
        try:
            # Retrieve the document
            results = await self.retrieval_service.retrieve(document_id, top_k=1)
            
            if not results:
                return f"Document '{document_id}' not found."
            
            doc = results[0]
            
            # Generate analysis using LLM
            analysis_prompt = f"""
Analyze the following document and provide key insights:

Document Source: {doc['metadata'].get('source', 'unknown')}
Content:
{doc['text']}

Provide a concise analysis covering:
1. Main topics
2. Key information
3. Relevance and context
"""
            
            analysis = await self.llm_service.generate(analysis_prompt)
            return analysis
            
        except Exception as e:
            logger.error(f"Error analyzing document: {e}")
            return f"Error analyzing document: {str(e)}"
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True
    )
    async def query(
        self,
        query: str,
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None
    ) -> QueryResponse:
        """
        Query the RAG system
        
        Args:
            query: The query string
            top_k: Number of documents to retrieve
            filters: Optional filters for retrieval
            
        Returns:
            QueryResponse with answer and retrieved documents
        """
        try:
            logger.info(f"Processing RAG query: {query[:50]}...")
            
            # Retrieve relevant documents
            retrieved_docs = await self.retrieval_service.retrieve(
                query=query,
                top_k=top_k,
                filters=filters
            )
            
            # Build context from retrieved documents
            context = self._build_context(retrieved_docs)
            
            # Generate answer using LLM
            answer = await self._generate_answer(query, context)
            
            # Calculate confidence (simple heuristic based on retrieval scores)
            confidence = self._calculate_confidence(retrieved_docs)
            
            # Format retrieved documents
            formatted_docs = [
                RetrievedDocument(
                    text=doc['text'],
                    score=doc['score'],
                    metadata=doc['metadata'],
                    source=doc['metadata'].get('source', 'unknown')
                )
                for doc in retrieved_docs
            ]
            
            return QueryResponse(
                query=query,
                answer=answer,
                retrieved_documents=formatted_docs,
                confidence=confidence
            )
            
        except Exception as e:
            logger.error(f"Error in RAG query: {e}", exc_info=True)
            raise
    
    def _build_context(self, documents: List[Dict[str, Any]]) -> str:
        """Build context string from retrieved documents"""
        context_parts = []
        
        for i, doc in enumerate(documents, 1):
            source = doc['metadata'].get('source', 'unknown')
            context_parts.append(
                f"[Document {i} - Source: {source}]\n{doc['text']}\n"
            )
        
        return "\n".join(context_parts)
    
    async def _generate_answer(self, query: str, context: str) -> str:
        """Generate answer using LLM with retrieved context"""
        
        prompt = f"""Based on the following context, answer the question accurately and concisely.
If the context doesn't contain relevant information, say so.

Context:
{context}

Question: {query}

Answer:"""
        
        answer = await self.llm_service.generate(prompt)
        return answer
    
    def _calculate_confidence(self, documents: List[Dict[str, Any]]) -> float:
        """Calculate confidence score based on retrieval results"""
        if not documents:
            return 0.0
        
        # Simple heuristic: average of top 3 scores
        top_scores = [doc['score'] for doc in documents[:3]]
        return sum(top_scores) / len(top_scores) if top_scores else 0.0