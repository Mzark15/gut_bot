import traceback
import re
from app.models.conversation import Conversation, ConversationResponse, ConversationFeedbackUpdate
from app.utils.db import conversation_collection
from app.config.constants import conversationConfig
from app.config.prompt_config import promptConfig
from app.config.config import settings
from app.clients.openai import chatgpt, get_embedding
from fastapi import HTTPException
from uuid import UUID
from datetime import datetime
from app.services.utils.session_utils import get_session_util, update_session_context_util
from app.clients.milvus import get_hybrid_context, get_research_context
from typing import Dict, Any, Union, List

async def create_conversation(user_id: str, session_id: str, conversation: Conversation) -> Union[ConversationResponse, HTTPException]:
    conversation_record_id = None
    try:
        conversation_dict = conversation.dict(by_alias=True)
        conversation_dict.pop("_id", None)  # Remove '_id' if it is None

        # Initialize variables
        created_conversation = None
        conversation_dict['status'] = conversationConfig.STATUS_INPROGRESS
        conversation_dict['user_id'] = UUID(user_id)
        conversation_dict['session_id'] = UUID(session_id)

        print("Session :: ", user_id, session_id)

        # Session Check
        session = await get_session_util(user_id, session_id)
        messages = session.get('context',[])
        system_prompt_check = len(messages) == 0
        initial_context = ""
        question = conversation_dict['question']
        research_mode = bool(conversation_dict.get('research_mode', False))
        context_vectors = []

        if system_prompt_check:
            initial_context = session.get('initial_context', {})

        # Handle developer attribution independently of research retrieval.
        question_lower = question.casefold().strip()

        developer_phrases = (
            "who developed you",
            "who created you",
            "you creator of bot",
            "creator of bot",
            "who is the creator",
            "who is creator",
            "your creator",
            "who developed this",
            "who made this",
            "who built you",
            "who made you",
            "who developed gutbot",
            "who created gutbot",
            "who built gutbot",
            "who made gutbot",
            "who is your developer",
            "who is your creator",
            "who are your developers",
            "who is behind gutbot",
            "who is behind your development",
            "who developed this bot",
            "who created this bot",
            "who built this bot",
            "who developed this chatbot",
            "who created this chatbot",
            "who built this chatbot",
        )

        is_developer_question = any(
            phrase in question_lower for phrase in developer_phrases
        )

        if is_developer_question:
            context_vectors = []
            question_context = ""
        else:
            question_vectors = get_embedding([question])
            if research_mode:
                context_vectors, question_context = get_research_context(
                    question_vectors, top_k=15
                )
            else:
                context_vectors, question_context = get_hybrid_context(
                    question_vectors, question, top_k=5
                )

        conversation_dict["context"] = question_context


        if research_mode and not is_developer_question:
            research_system_prompt = (
                "You are a scientific research assistant specializing in gut microbiome research. "
                "Answer strictly and exclusively using the supplied research PDF passages. "
                "Do not use prior conversation history or external knowledge as evidence. "
                "Base every factual statement on the retrieved passages. "
                "Do not invent facts, study results, statistics, mechanisms, citations, filenames, or page numbers. "
                "If the retrieved evidence does not adequately answer a question, explicitly state what is missing. "
                "Evaluate the strength and type of evidence carefully. "
                "Distinguish human studies from animal studies, in vitro experiments, and hypotheses. "
                "Distinguish observational associations from causal evidence. "
                "Do not present proposed biological mechanisms as experimentally established unless the passages support this. "
                "Do not generalize findings from a specific population, study, or microbial strain to all humans or all strains. "
                "Mention important limitations and conflicting findings when they appear in the supplied passages. "
                "For therapeutic or clinical implications, describe the findings as evidence-based possibilities rather than established treatments "
                "unless the supplied passages clearly support stronger conclusions. "
                "Do not make unsupported clinical recommendations. "
                "Organize the response with clear headings and concise explanations where appropriate. "
                "Synthesize related findings across sources instead of repeating the same information. "
                "Consolidate citations and place them immediately after the factual claims they support. "
                "Use source IDs exactly in this format: [Source 1], [Source 2]. "
                "Only cite source IDs that appear in the supplied passages. "
                "Never create or guess source IDs. "
                "Do not add a separate reference list unless explicitly requested. "
                "Prioritize scientific accuracy, appropriate qualification, and clarity over answer length."
            )
            model_messages = [
                {"role": "system", "content": research_system_prompt},
                {
                    "role": "user",
                    "content": (
                        f"Question:\n{question}\n\n"
                        f"Retrieved research passages:\n{question_context}\n\n"
                        "Answer clearly and cite supported claims with source IDs."
                    )
                }
            ]
        else:
            if system_prompt_check:
                system_prompt = promptConfig.CHATGPT_SYSTEM_PROMPT
                messages.append({"role": "system", "content": system_prompt})
                messages.append({"role": "user", "content": f"{initial_context}"})

            user_prompt = f"{initial_context} {question_context} {question}"
            messages.append({"role": "user", "content": user_prompt})
            model_messages = messages

        new_conversation = await conversation_collection.insert_one(conversation_dict)
        conversation_record_id = new_conversation.inserted_id
        created_conversation = await conversation_collection.find_one({"_id": new_conversation.inserted_id})
        if not created_conversation:
            raise HTTPException(500, "Failed to create the conversation")

        if is_developer_question:
            answer = (
                "GutBot was developed by Mayur Zarkar under the guidance of "
                "Dr. Anshu Bhardwaj, Scientist F, CSIR-IMTECH, through AB-OpenLab.\n\n"
                "Developer: Mayur Zarkar\n"
                "LinkedIn: https://www.linkedin.com/in/mayur-zarkar-3675832b2"

                "\n\nResearch Guidance: Dr. Anshu Bhardwaj, CSIR-IMTECH.\n\n"
                "Project: Multiplayer Game Lab on the Cloud to Increase "
                "Awareness on Pressing Health Problems Like Antimicrobial Resistance."
            )
            metadata = {
                "provider": "application",
                "model": "static_developer_attribution",
            }
        else:
            answer, metadata = chatgpt(model_messages, conversation_dict["model"])

            if research_mode and not is_developer_question:
                source_map = {
                    i: vector["metadata"]
                    for i, vector in enumerate(context_vectors, start=1)
                }

                invalid_research_citations = []

                def resolve_research_citations(match):
                    ids = re.findall(r"\d+", match.group(1))
                    citations = []

                    for source_id in ids:
                        source_number = int(source_id)
                        source = source_map.get(source_number)

                        if source is None:
                            if source_number not in invalid_research_citations:
                                invalid_research_citations.append(source_number)
                            continue

                        citation = (
                            f"[{source['file_name']}, "
                            f"page {source['page_number']}]"
                        )

                        if citation not in citations:
                            citations.append(citation)

                    return ", ".join(citations)


                answer = re.sub(
                    r"\[([^\]]*Source[^\]]*)\]",
                    resolve_research_citations, answer, flags=re.IGNORECASE
                )
                answer = re.sub(
                    r"\[(\s*\d+(?:\s*,\s*\d+)*\s*)\]",
                    resolve_research_citations, answer
                )
                metadata["research_mode"] = True
                metadata["invalid_research_citations"] = sorted(
                    invalid_research_citations
                )
                metadata["research_sources"] = [
                    {
                        "file_name": vector["metadata"]["file_name"],
                        "page_number": vector["metadata"]["page_number"],
                        "similarity": vector["similarity"]
                    }
                    for vector in context_vectors
                ]

        references = []
        if context_vectors:
            metadata['context_vectors'] = context_vectors

            for vector in context_vectors:
                references.append({
                    "id": vector["id"],
                    "similarity": vector["similarity"]
                })

        conversation_dict.update({
            'answer': answer,
            'metadata': metadata,
        })

        if not answer:
            await conversation_collection.update_one(
                {"_id": new_conversation.inserted_id}, {"$set": {"status": conversationConfig.STATUS_FAILED}}
            )
            raise HTTPException(500, "Failed to summarize the content")

        # Update views and timestamps
        update_data = {
            "answer": conversation_dict['answer'],
            "metadata": conversation_dict['metadata'],
            "status": conversationConfig.STATUS_SUCCESS,
            "updated_at": datetime.utcnow(),
            "last_viewed": datetime.utcnow(),
        }
        # Update the conversation and return the response
        if created_conversation:
            if not (research_mode and not is_developer_question):
                messages.append({"role": "assistant", "content": answer})
            created_conversation['answer'] = answer
            created_conversation['metadata'] = metadata
            created_conversation['status'] = conversationConfig.STATUS_SUCCESS
            # created_conversation['content'] = conversation_dict['content']
            await conversation_collection.update_one(
                {"_id": created_conversation['_id']}, {"$set": update_data}
            )
            await update_session_context_util(user_id, session_id, str(created_conversation['conversation_id']), messages)
            created_conversation['references'] = references
            return ConversationResponse(**created_conversation)

    except HTTPException:
        if conversation_record_id is not None:
            try:
                await conversation_collection.update_one(
                    {"_id": conversation_record_id},
                    {"$set": {"status": conversationConfig.STATUS_FAILED,
                              "updated_at": datetime.utcnow()}}
                )
            except Exception:
                print("Could not update failed conversation status.")
        raise
    except Exception as e:
        print(traceback.format_exc())
        if conversation_record_id is not None:
            try:
                await conversation_collection.update_one(
                    {"_id": conversation_record_id},
                    {"$set": {"status": conversationConfig.STATUS_FAILED,
                              "updated_at": datetime.utcnow()}}
                )
            except Exception:
                print("Could not update failed conversation status.")
        raise HTTPException(500, str(e))

async def get_all_conversations(user_id: str, session_id: str) -> Union[List[ConversationResponse], HTTPException]:
    try:
        conversations_cursor = conversation_collection.find({"user_id": UUID(user_id), "session_id": UUID(session_id)})
        conversations = await conversations_cursor.to_list(None)
        conversations_data = []
        if conversations:
            for conversation in conversations:
                conversations_data.append(ConversationResponse(**conversation))
            return conversations_data
        else:
            return conversations_data
    except HTTPException:
        raise  # Re-raise HTTPException to be caught by the controller
    except Exception as e:
        raise HTTPException(500, str(e))

async def get_conversation(user_id: str, session_id: str, conversationid: str) -> Union[ConversationResponse, HTTPException]:
    try:
        conversation = await conversation_collection.find_one({"user_id": UUID(user_id), "session_id": UUID(session_id), "conversation_id": UUID(conversationid)})
        if conversation:
            return ConversationResponse(**conversation)
        else:
            raise HTTPException(404, "Conversation not found")
    except HTTPException:
        raise  # Re-raise HTTPException to be caught by the controller
    except Exception as e:
        raise HTTPException(500, str(e))

async def update_conversation_feedback(user_id: str, session_id: str, conversationid: str, update_data: ConversationFeedbackUpdate) -> Union[ConversationResponse, HTTPException]:
    try:
        conversation = await conversation_collection.find_one({"user_id": UUID(user_id), "session_id": UUID(session_id), "conversation_id": UUID(conversationid)})
        if not conversation:
            raise HTTPException(404, "Conversation not found")
        else:
            update_data_dict = update_data.dict(exclude_none=True)
            update_data_dict['updated_at'] = datetime.utcnow()
            await conversation_collection.update_one(
                {"user_id": UUID(user_id), "session_id": UUID(session_id),
                 "conversation_id": UUID(conversationid)},
                {"$set": update_data_dict}
            )
            updated_user = await conversation_collection.find_one({"user_id": UUID(user_id), "session_id": UUID(session_id), "conversation_id": UUID(conversationid)})
            return ConversationResponse(**updated_user)
    except HTTPException:
        raise  # Re-raise HTTPException to be caught by the controller
    except Exception as e:
        raise HTTPException(500, str(e))

async def delete_conversation(user_id: str, session_id: str, conversationid: str) -> Union[Dict[str, Any], HTTPException]:
    try:
        result = await conversation_collection.delete_one({"user_id": UUID(user_id), "session_id": UUID(session_id), "conversation_id": UUID(conversationid)})
        if result.deleted_count == 1:
            return {"detail": "Conversation deleted"}
        else:
            raise HTTPException(404, "Conversation not found")
    except HTTPException:
        raise  # Re-raise HTTPException to be caught by the controller
    except Exception as e:
        raise HTTPException(500, str(e))
