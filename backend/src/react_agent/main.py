
import os
import sys
import uuid
from pathlib import Path

# Add the project root to sys.path to ensure imports work correctly
# Current file is at project_root/src/react_agent/main.py
project_root = str(Path(__file__).parents[2])
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# Load environment variables from .env if it exists
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import MemorySaver
from src.react_agent.graph import builder

def main():
    print("\n" + "="*50)
    print("   AI Chat")
    print("="*50)
    print("Type 'exit', 'quit', or 'q' to end the session.")
    print("Tools available: Search Leads, Category Analytics, ICP Info.")
    print("="*50 + "\n")

    # Initialize memory checkpointer for stateful conversation
    memory = MemorySaver()
    # Re-compile the graph with the memory checkpointer
    graph = builder.compile(checkpointer=memory)
    
    # Unique thread ID for this local session
    thread_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}
    
    while True:
        try:
            user_input = input("You: ").strip()
            
            if user_input.lower() in ['exit', 'quit', 'q']:
                print("\nAssistant: Goodbye! Have a great day.\n")
                break
            
            if not user_input:
                continue
            
            print("\nThinking...", end="", flush=True)
            
            # Use stream to show updates or just wait for the final response
            # Here we accumulate the response to handle tool-calling turns
            final_response = ""
            
            for update in graph.stream(
                {"messages": [HumanMessage(content=user_input)]},
                config=config,
                stream_mode="updates"
            ):
                # 'update' usually contains node names as keys
                for node_name, content in update.items():
                    if node_name == "call_model":
                        # This node yields the AI response
                        messages = content.get("messages", [])
                        if messages:
                            last_msg = messages[-1]
                            if last_msg.content:
                                final_response = last_msg.content
                    elif node_name == "tools":
                        # Tool node finished
                        print(".", end="", flush=True)
            
            if final_response:
                print(f"\rAgent: {final_response}\n")
            else:
                # Fallback if content is empty (e.g. only tool calls were made in that step)
                # The loop continues until a final AI message with content is produced
                pass
                
        except KeyboardInterrupt:
            print("\n\nAssistant: Chat interrupted. Goodbye!\n")
            break
        except Exception as e:
            print(f"\n\nError: {e}")
            print("Please check your environment variables (OPENAI_API_KEY) and database connection.\n")

if __name__ == "__main__":
    main()
