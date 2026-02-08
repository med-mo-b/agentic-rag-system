"""
RAG Agent - Implements RAG using LangChain
"""
import logging
from typing import Optional, Dict, Any, List

from langchain.agents import AgentExecutor, create_react_agent
from langchain.tools import Tool
from tenacity import retry, stop_after_attempt, wait_exponential

from ..schemas import QueryResponse, RetrievedDocument
from ..services.retrieval_service import RetrievalService
from ..services.llm_service import LLMService
from ..utils.prompt_loader import prompt_loader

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

        # Load ReAct prompt from src/prompts/agents/react.yaml (ChatPromptTemplate)
        prompt = prompt_loader.load("agents", "react")
        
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
            source = doc["metadata"].get("source", "unknown")
            content = doc["text"]

            prompt_template = prompt_loader.load(
                "agents", "document_analysis"
            )
            messages = prompt_template.format_messages(
                source=source, content=content
            )
            llm = self.llm_service.get_langchain_llm()
            response = await llm.ainvoke(messages)
            return (response.content or "").strip()
            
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

            # 1. Query rewriting: optimize user query for vector search
            llm = self.llm_service.get_langchain_llm()
            try:
                rewrite_prompt = prompt_loader.load(
                    "rag", "query_rewrite"
                )
                rewrite_msgs = rewrite_prompt.format_messages(query=query)
                rewrite_response = await llm.ainvoke(rewrite_msgs)
                optimized_query = (rewrite_response.content or "").strip()
                if not optimized_query:
                    optimized_query = query
            except Exception as e:
                logger.warning("Query rewrite failed, using original: %s", e)
                optimized_query = query

            # 2. Retrieve with optimized query
            retrieved_docs = await self.retrieval_service.retrieve(
                query=optimized_query,
                top_k=top_k,
                filters=filters
            )

            # 3. Build context and generate answer (answer refers to original query)
            context = self._build_context(retrieved_docs)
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
        """Generate answer using LLM with retrieved context."""
        prompt_template = prompt_loader.load("rag", "answer")
        messages = prompt_template.format_messages(
            context=context, query=query
        )
        llm = self.llm_service.get_langchain_llm()
        response = await llm.ainvoke(messages)
        return (response.content or "").strip()
    
    def _calculate_confidence(self, documents: List[Dict[str, Any]]) -> float:
        """Calculate confidence score based on retrieval results"""
        if not documents:
            return 0.0
        
        # Simple heuristic: average of top 3 scores
        top_scores = [doc['score'] for doc in documents[:3]]
        return sum(top_scores) / len(top_scores) if top_scores else 0.0