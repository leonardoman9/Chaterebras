import os
import threading
import tkinter as tk
from tkinter import simpledialog, ttk, scrolledtext
from cerebras.cloud.sdk import Cerebras
import json
import logging

# Setup detailed logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')


APP_NAME = "Chaterebras"
APP_SUPPORT_DIR = os.path.join(os.path.expanduser('~/Library/Application Support'), APP_NAME)
CONFIG_FILE = os.path.join(APP_SUPPORT_DIR, "config.json")


class ChatApplication(tk.Tk):
    def __init__(self):
        super().__init__()
        logging.info("Initializing Chaterebras application")
        self.title("Chaterebras")
        self.geometry("1000x750")

        # Configure dark theme first
        self.style = ttk.Style(self)
        self.style.theme_use("clam")
        self.configure_dark_theme()

        self.main_frame = ttk.Frame(self)
        self.main_frame.pack(fill="both", expand=True)

        self.chat_frame = ttk.Frame(self.main_frame)
        self.chat_frame.pack(side="left", fill="both", expand=True, padx=10, pady=10)
        
        self.settings_outer_frame = ttk.Frame(self.main_frame)

        os.makedirs(APP_SUPPORT_DIR, exist_ok=True)
        logging.info(f"Ensured Application Support directory exists: {APP_SUPPORT_DIR}")

        # Load config and initialize variables
        self.config_data = self.load_config()
        self.initialize_variables()

        if not self.config_data.get("api_key"):
            logging.warning("API key not found. Prompting user.")
            api_key = self.prompt_for_api_key()
            if not api_key:
                logging.error("No API key provided. Exiting application.")
                self.destroy()
                return
            self.config_data["api_key"] = api_key
            self.save_config()

        self.client = Cerebras(api_key=self.config_data["api_key"])
        self.conversation_history = []

        self.create_menu()
        self.create_settings_panel()

        self.settings_toggle_button = ttk.Button(self.chat_frame, text="Show Settings", command=self.toggle_settings)
        self.settings_toggle_button.pack(pady=5)
        
        self.chat_history = scrolledtext.ScrolledText(self.chat_frame, wrap=tk.WORD, bg=self.light_bg, fg=self.text_color, insertbackground=self.text_color)
        self.chat_history.pack(padx=10, pady=10, expand=True, fill='both')
        self.chat_history.config(state='disabled')

        self.input_frame = ttk.Frame(self.chat_frame)
        self.input_frame.pack(padx=10, pady=10, fill='x')

        self.input_entry = ttk.Entry(self.input_frame)
        self.input_entry.pack(side='left', expand=True, fill='x')
        self.input_entry.bind("<Return>", self.send_message)
        
        self.web_search_var = tk.BooleanVar()
        self.web_search_check = ttk.Checkbutton(self.input_frame, text="Search the web", variable=self.web_search_var)
        self.web_search_check.pack(side='left', padx=5)

        self.send_button = ttk.Button(self.input_frame, text="Send", command=self.send_message)
        self.send_button.pack(side='right')

        self.loading_label = ttk.Label(self.chat_frame, text="")
        self.loading_label.pack(pady=5)
        
        self.protocol("WM_DELETE_WINDOW", self.on_closing)
        logging.info("Application initialization complete.")

    def on_closing(self):
        logging.info("Application window is closing. Saving final configuration.")
        self.save_config()
        self.destroy()

    def initialize_variables(self):
        logging.info("Initializing variables from configuration.")
        """Initialize all variables early to improve startup speed"""
        self.temperature_var = tk.DoubleVar(value=self.config_data.get("temperature", 1.0))
        self.top_p_var = tk.DoubleVar(value=self.config_data.get("top_p", 1.0))
        self.max_tokens_var = tk.IntVar(value=self.config_data.get("max_tokens", 65536))
        self.model_var = tk.StringVar(value=self.config_data.get("model", "gpt-oss-120b"))
        self.seed_var = tk.IntVar(value=self.config_data.get("seed", -1))

    def configure_dark_theme(self):
        logging.info("Configuring dark theme.")
        self.dark_bg = "#2E2E2E"
        self.light_bg = "#3C3C3C"
        self.text_color = "white"

        self.config(background=self.dark_bg)

        self.style.configure("TFrame", background=self.dark_bg)
        self.style.configure("TLabel", background=self.dark_bg, foreground=self.text_color)
        self.style.configure("TButton", background=self.light_bg, foreground="black")
        self.style.map("TButton", background=[('active', '#555555')])
        self.style.configure("TEntry", fieldbackground=self.light_bg, foreground=self.text_color, borderwidth=1)

        self.style.configure("Horizontal.TScale", background=self.dark_bg, troughcolor=self.light_bg)

        self.style.configure("TCombobox", fieldbackground=self.light_bg, background=self.light_bg, foreground=self.text_color, arrowcolor=self.text_color)
        self.option_add("*TCombobox*Listbox*background", self.light_bg)
        self.option_add("*TCombobox*Listbox*foreground", self.text_color)
        self.option_add("*TCombobox*Listbox*selectBackground", "#555555")
        self.option_add("*TCombobox*Listbox*selectForeground", self.text_color)

    def create_settings_panel(self):
        self.settings_frame = ttk.Frame(self.settings_outer_frame)
        self.settings_visible = False
        self.settings_frame.pack(fill="both", expand=True, padx=10, pady=10)

        # Temperature with value display
        temp_frame = ttk.Frame(self.settings_frame)
        temp_frame.grid(row=0, column=0, columnspan=2, padx=5, pady=5, sticky="ew")
        ttk.Label(temp_frame, text="Temperature:").pack(side='left')
        self.temp_value_label = ttk.Label(temp_frame, text=f"{self.temperature_var.get():.2f}")
        self.temp_value_label.pack(side='right')
        self.temperature_scale = ttk.Scale(self.settings_frame, from_=0, to=1.5, orient="horizontal", variable=self.temperature_var, command=self.update_temp_label)
        self.temperature_scale.grid(row=1, column=0, columnspan=2, padx=5, pady=5, sticky="ew")

        # Top P with value display
        top_p_frame = ttk.Frame(self.settings_frame)
        top_p_frame.grid(row=2, column=0, columnspan=2, padx=5, pady=5, sticky="ew")
        ttk.Label(top_p_frame, text="Top P:").pack(side='left')
        self.top_p_value_label = ttk.Label(top_p_frame, text=f"{self.top_p_var.get():.2f}")
        self.top_p_value_label.pack(side='right')
        self.top_p_scale = ttk.Scale(self.settings_frame, from_=0, to=1, orient="horizontal", variable=self.top_p_var, command=self.update_top_p_label)
        self.top_p_scale.grid(row=3, column=0, columnspan=2, padx=5, pady=5, sticky="ew")

        # Max Tokens
        ttk.Label(self.settings_frame, text="Max Tokens:").grid(row=4, column=0, padx=5, pady=5, sticky="w")
        self.max_tokens_entry = ttk.Entry(self.settings_frame, textvariable=self.max_tokens_var, width=10)
        self.max_tokens_entry.grid(row=4, column=1, padx=5, pady=5, sticky="ew")

        # Model (Updated with available Cerebras models)
        ttk.Label(self.settings_frame, text="Model:").grid(row=5, column=0, padx=5, pady=5, sticky="w")
        
        production_models = ["gpt-oss-120b", "llama-4-scout-17b-16e-instruct", "llama3.1-8b", "llama-3.3-70b", "qwen-3-32b"]
        preview_models = ["llama-4-maverick-17b-128e-instruct", "qwen-3-235b-a22b-instruct-2507", "qwen-3-235b-a22b-thinking-2507", "qwen-3-coder-480b"]
        
        self.model_combo = ttk.Combobox(self.settings_frame, textvariable=self.model_var, state="readonly")
        
        self.model_combo['values'] = ["-- Production Models --"] + production_models + ["-- Preview Models --"] + preview_models
        self.model_combo.grid(row=5, column=1, padx=5, pady=5, sticky="ew")

        # Seed
        ttk.Label(self.settings_frame, text="Seed (-1 for random):").grid(row=6, column=0, padx=5, pady=5, sticky="w")
        self.seed_entry = ttk.Entry(self.settings_frame, textvariable=self.seed_var, width=10)
        self.seed_entry.grid(row=6, column=1, padx=5, pady=5, sticky="ew")
        
        self.settings_frame.grid_columnconfigure(1, weight=1)

    def update_temp_label(self, value):
        self.temp_value_label.config(text=f"{float(value):.2f}")
        logging.info(f"Temperature slider changed to: {float(value):.2f}")

    def update_top_p_label(self, value):
        self.top_p_value_label.config(text=f"{float(value):.2f}")
        logging.info(f"Top P slider changed to: {float(value):.2f}")

    def toggle_settings(self):
        logging.info(f"Toggling settings visibility to: {not self.settings_visible}")
        if self.settings_visible:
            self.settings_outer_frame.pack_forget()
            self.settings_toggle_button.config(text="Show Settings")
        else:
            self.settings_outer_frame.pack(side="right", fill="both", padx=10, pady=10)
            self.settings_toggle_button.config(text="Hide Settings")
        self.settings_visible = not self.settings_visible

    def create_menu(self):
        logging.info("Creating application menu.")
        self.menu_bar = tk.Menu(self)
        self.config(menu=self.menu_bar)

        settings_menu = tk.Menu(self.menu_bar, tearoff=0)
        self.menu_bar.add_cascade(label="Settings", menu=settings_menu)
        settings_menu.add_command(label="Change API Key", command=self.change_api_key)

    def change_api_key(self):
        logging.info("Change API Key menu item selected.")
        new_key = self.prompt_for_api_key()
        if new_key:
            logging.info("New API key provided by user.")
            self.config_data["api_key"] = new_key
            self.save_config()
            self.client = Cerebras(api_key=self.config_data["api_key"])
            # Optionally, you can clear the conversation history
            self.conversation_history = []
            self.chat_history.config(state='normal')
            self.chat_history.delete(1.0, tk.END)
            self.chat_history.config(state='disabled')
            self.display_message("API Key changed. Conversation history cleared.")
            logging.info("API Key changed and conversation cleared.")
        else:
            logging.warning("User cancelled API key change.")

    def load_config(self):
        logging.info(f"Attempting to load configuration from: {CONFIG_FILE}")
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, 'r') as f:
                config = json.load(f)
                logging.info("Configuration loaded successfully.")
                return config
        logging.warning("No configuration file found. Returning empty config.")
        return {}

    def save_config(self):
        logging.info(f"Saving configuration to: {CONFIG_FILE}")
        self.config_data["temperature"] = self.temperature_var.get()
        self.config_data["top_p"] = self.top_p_var.get()
        self.config_data["max_tokens"] = self.max_tokens_var.get()
        self.config_data["model"] = self.model_var.get()
        self.config_data["seed"] = self.seed_var.get()
        with open(CONFIG_FILE, 'w') as f:
            json.dump(self.config_data, f)
        logging.info("Configuration saved successfully.")

    def prompt_for_api_key(self):
        logging.info("Displaying API key prompt dialog.")
        return simpledialog.askstring("API Key", "Please enter your Cerebras API key:", show='*')

    def send_message(self, event=None):
        message = self.input_entry.get()
        if not message.strip():
            logging.warning("Empty message submitted. Doing nothing.")
            return
            
        logging.info(f"Sending message: {message}")
        self.display_message(f"You: {message}\n\n")
        self.input_entry.delete(0, tk.END)

        web_search_enabled = self.web_search_var.get()
        
        thread = threading.Thread(target=self.get_ai_response, args=(message, web_search_enabled))
        thread.daemon = True
        thread.start()
        logging.info("Started AI response thread.")

    def display_message(self, message):
        self.chat_history.config(state='normal')
        self.chat_history.insert(tk.END, message)
        self.chat_history.config(state='disabled')
        self.chat_history.see(tk.END)

    def get_ai_response(self, message, web_search_enabled):
        logging.info("Fetching AI response.")
        
        if web_search_enabled:
            logging.info("Web search is enabled. Performing search.")
            search_results = self.perform_web_search(message)
            if search_results:
                context = "Based on the following web search results, please answer the user's question.\n\n"
                for result in search_results:
                    context += f"Title: {result.get('title', 'N/A')}\n"
                    context += f"URL: {result.get('url', 'N/A')}\n"
                    context += f"Snippet: {result.get('snippet', 'N/A')}\n\n"
                
                self.conversation_history.append({"role": "system", "content": context})
            else:
                logging.warning("Web search did not return any results.")

        self.conversation_history.append({"role": "user", "content": message})
        
        self.save_config()  # Save current settings
        self.show_loading(True)
        
        # Prepare API call parameters
        api_params = {
            "messages": self.conversation_history,
            "model": self.model_var.get(),
            "stream": True,
            "max_completion_tokens": self.max_tokens_var.get(),
            "temperature": self.temperature_var.get(),
            "top_p": self.top_p_var.get(),
        }
        
        if self.seed_var.get() != -1:
            api_params["seed"] = self.seed_var.get()
            
        logging.info(f"API call parameters: {api_params}")

        try:
            stream = self.client.chat.completions.create(**api_params)
            logging.info("Stream opened successfully.")

            response_started = False
            full_response = ""
            for chunk in stream:
                if not response_started:
                    self.show_loading(False)
                    self.display_message("AI: ")
                    response_started = True

                content = chunk.choices[0].delta.content or ""
                full_response += content
                self.append_to_last_message(content)
            
            logging.info("AI response received completely.")
            self.conversation_history.append({"role": "assistant", "content": full_response})
            self.append_to_last_message("\n\n")

        except Exception as e:
            logging.error(f"An error occurred during API call: {e}", exc_info=True)
            self.show_loading(False)
            self.display_message(f"Error: {e}\n\n")
        finally:
            self.show_loading(False)
            logging.info("Finished fetching AI response.")

    def append_to_last_message(self, text):
        self.chat_history.config(state='normal')
        self.chat_history.insert(tk.END, text)
        self.chat_history.config(state='disabled')
        self.chat_history.see(tk.END)

    def show_loading(self, show):
        if show:
            logging.info("Showing loading indicator.")
            self.loading_label.config(text="Loading...")
        else:
            logging.info("Hiding loading indicator.")
            self.loading_label.config(text="")

    def perform_web_search(self, query):
        logging.info(f"Performing web search for: {query}")
        try:
            from googlesearch import search
            results = []
            # Get search results using the simplest API
            count = 0
            for url in search(query):
                if count >= 5:  # Limit to 5 results
                    break
                results.append({
                    "title": f"Search result for: {query}",
                    "url": url,
                    "snippet": f"Web result: {url}"
                })
                count += 1
            logging.info(f"Found {len(results)} search results")
            return results
        except Exception as e:
            logging.error(f"An error occurred during web search: {e}", exc_info=True)
            return []


if __name__ == "__main__":
    logging.info("Starting Chaterebras application.")
    app = ChatApplication()
    app.mainloop()
    logging.info("Chaterebras application has been closed.")