from google import genai

client = genai.Client()

response = client.models.generate_content(
    model="gemini-3.6-flash",
    contents="Translate this into English: കേരളം ഇന്ത്യയിലെ ഒരു സംസ്ഥാനമാണ്."
)

print(response.text)