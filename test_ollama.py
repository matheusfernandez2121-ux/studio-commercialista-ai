import ollama

# Teste simples do modelo
response = ollama.chat(model='qwen2.5:7b', messages=[
  {
    'role': 'user',
    'content': 'Rispondi in una frase: cos\'è una fattura elettronica?',
  },
])

print(response['message']['content'])
