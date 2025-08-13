import os
import threading
import tkinter as tk
from tkinter import scrolledtext, simpledialog
from cerebras.cloud.sdk import Cerebras
import json
import markdown
from tkhtmlview import HTMLScrolledText

APP_NAME = "Chaterebras"
APP_SUPPORT_DIR = os.path.join(os.path.expanduser('~/Library/Application Support'), APP_NAME)
CONFIG_FILE = os.path.join(APP_SUPPORT_DIR, "config.json")


class ChatApplication(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Chaterebras")
        self.geometry("500x600")

        os.makedirs(APP_SUPPORT_DIR, exist_ok=True)

        self.api_key = self.load_api_key()
        if not self.api_key:
            self.api_key = self.prompt_for_api_key()
            if not self.api_key:
                self.destroy()
                return
            self.save_api_key(self.api_key)

        self.client = Cerebras(api_key=self.api_key)
        self.conversation_history = []

        self.create_menu()

        self.chat_history = scrolledtext.ScrolledText(self, state='disabled', wrap=tk.WORD)
        self.chat_history.pack(padx=10, pady=10, expand=True, fill='both')

        self.input_frame = tk.Frame(self)
        self.input_frame.pack(padx=10, pady=10, fill='x')

        self.input_entry = tk.Entry(self.input_frame)
        self.input_entry.pack(side='left', expand=True, fill='x')
        self.input_entry.bind("<Return>", self.send_message)

        self.send_button = tk.Button(self.input_frame, text="Send", command=self.send_message)
        self.send_button.pack(side='right')

        self.loading_label = tk.Label(self, text="")
        self.loading_label.pack(pady=5)

    def create_menu(self):
        self.menu_bar = tk.Menu(self)
        self.config(menu=self.menu_bar)

        settings_menu = tk.Menu(self.menu_bar, tearoff=0)
        self.menu_bar.add_cascade(label="Settings", menu=settings_menu)
        settings_menu.add_command(label="Change API Key", command=self.change_api_key)

    def change_api_key(self):
        new_key = self.prompt_for_api_key()
        if new_key:
            self.api_key = new_key
            self.save_api_key(new_key)
            self.client = Cerebras(api_key=self.api_key)
            # Optionally, you can clear the conversation history
            self.conversation_history = []
            self.chat_history.config(state='normal')
            self.chat_history.delete(1.0, tk.END)
            self.chat_history.config(state='disabled')
            self.display_message("API Key changed. Conversation history cleared.")

    def load_api_key(self):
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, 'r') as f:
                config = json.load(f)
                return config.get("api_key")
        return None

    def save_api_key(self, api_key):
        with open(CONFIG_FILE, 'w') as f:
            json.dump({"api_key": api_key}, f)

    def prompt_for_api_key(self):
        return simpledialog.askstring("API Key", "Please enter your Cerebras API key:", show='*')

    def send_message(self, event=None):
        message = self.input_entry.get()
        if not message.strip():
            return

        self.display_message(f"You: {message}")
        self.input_entry.delete(0, tk.END)

        self.conversation_history.append({"role": "user", "content": message})
        threading.Thread(target=self.get_ai_response).start()

    def display_message(self, message):
        self.chat_history.config(state='normal')
        self.chat_history.insert(tk.END, message + "\n\n")
        self.chat_history.config(state='disabled')
        self.chat_history.see(tk.END)

    def get_ai_response(self):
        self.show_loading(True)
        try:
            stream = self.client.chat.completions.create(
                messages=self.conversation_history,
                model="gpt-oss-120b",
                stream=True,
                max_completion_tokens=65536,
                temperature=1,
                top_p=1,
                reasoning_effort="medium"
            )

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

            self.conversation_history.append({"role": "assistant", "content": full_response})
            self.append_to_last_message("\n\n")

        except Exception as e:
            self.show_loading(False)
            self.display_message(f"Error: {e}\n\n")
        finally:
            self.show_loading(False)

    def append_to_last_message(self, text):
        self.chat_history.config(state='normal')
        self.chat_history.insert(tk.END, text)
        self.chat_history.config(state='disabled')
        self.chat_history.see(tk.END)


    def show_loading(self, show):
        if show:
            self.loading_label.config(text="Loading...")
        else:
            self.loading_label.config(text="")


if __name__ == "__main__":
    app = ChatApplication()
    app.mainloop()