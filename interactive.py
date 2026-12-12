import ollama
import pdfplumber
import pandas as pd
import json
from pathlib import Path
from classifier import DocumentClassifier

def main():
    print("=" * 60)
    print("🤖 CLASSIFICATORE DOCUMENTI - Studio Commercialista")
    print("=" * 60)
    print()

    classifier = DocumentClassifier(model="qwen2.5:3b")

    while True:
        print("\nOpzioni:")
        print("1. Classificare un file specifico")
        print("2. Classificare tutti i file in una cartella")
        print("3. Testare con documenti di esempio")
        print("4. Esci")
        print()

        scelta = input("Scegli un'opzione (1-4): ").strip()

        if scelta == "1":
            # Classificar arquivo específico
            file_path = input("Inserisci il percorso del file: ").strip().strip('"')

            if not Path(file_path).exists():
                print(f"❌ Errore: Il file '{file_path}' non esiste.")
                continue

            print(f"\n⏳ Elaborazione in corso...")
            result = classifier.process_file(file_path)
            print("\n" + "=" * 60)
            print("RISULTATO:")
            print("=" * 60)
            print(json.dumps(result, indent=2, ensure_ascii=False))

        elif scelta == "2":
            # Classificar diretório
            dir_path = input("Inserisci il percorso della cartella: ").strip().strip('"')

            if not Path(dir_path).exists():
                print(f"❌ Errore: La cartella '{dir_path}' non esiste.")
                continue

            print(f"\n⏳ Elaborazione dei file in {dir_path}...")
            results = classifier.process_directory(dir_path)

            print("\n" + "=" * 60)
            print(f"RISULTATI ({len(results)} file elaborati):")
            print("=" * 60)

            for i, result in enumerate(results, 1):
                print(f"\n[{i}] {result.get('file', 'Sconosciuto')}")
                if 'errore' in result:
                    print(f"    ❌ Errore: {result['errore']}")
                else:
                    print(f"    📂 Categoria: {result.get('categoria', 'N/A')}")
                    print(f"    🎯 Confidenza: {result.get('confidenza', 0):.2f}")
                    rilevamenti = result.get('rilevamenti', {})
                    if rilevamenti.get('importo'):
                        print(f"    💰 Importo: {rilevamenti['importo']}")
                    if rilevamenti.get('data'):
                        print(f"    📅 Data: {rilevamenti['data']}")

            # Salvar resultados em JSON
            output_file = Path(dir_path) / "risultati_classificazione.json"
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(results, f, indent=2, ensure_ascii=False)
            print(f"\n💾 Risultati salvati in: {output_file}")

        elif scelta == "3":
            # Testar com documentos de exemplo
            test_dir = Path(__file__).parent / "test_docs"
            if not test_dir.exists():
                print("❌ Cartella test_docs non trovata.")
                continue

            print(f"\n⏳ Elaborazione dei documenti di esempio...")
            results = classifier.process_directory(str(test_dir))

            print("\n" + "=" * 60)
            print("RISULTATI DEI TEST:")
            print("=" * 60)

            for result in results:
                print(f"\n📄 {Path(result.get('file', '')).name}")
                if 'errore' in result:
                    print(f"    ❌ Errore: {result['errore']}")
                else:
                    print(f"    📂 Categoria: {result.get('categoria', 'N/A')}")
                    print(f"    🎯 Confidenza: {result.get('confidenza', 0):.2f}")
                    print(f"    💡 {result.get('motivazione', '')}")
                    rilevamenti = result.get('rilevamenti', {})
                    if rilevamenti.get('importo'):
                        print(f"    💰 Importo: {rilevamenti['importo']}")
                    if rilevamenti.get('data'):
                        print(f"    📅 Data: {rilevamenti['data']}")
                    if rilevamenti.get('partita_iva'):
                        print(f"    🆔 P.IVA: {rilevamenti['partita_iva']}")
                    if rilevamenti.get('ragione_sociale'):
                        print(f"    🏢 Ragione Sociale: {rilevamenti['ragione_sociale']}")

        elif scelta == "4":
            print("\n👋 Arrivederci!")
            break

        else:
            print("❌ Opzione non valida. Riprova.")

if __name__ == "__main__":
    main()
