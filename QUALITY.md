# Estàndards de qualitat - Meteocat Community Edition

## Objectiu

La suite de proves i la integració contínua protegeixen el comportament de la
integració i exigeixen una cobertura agregada mínima del 95%. Aquesta xifra és
un llindar intern del projecte; no certifica per si sola el nivell Home
Assistant Silver ni l'acceptació a HACS. Cal validar aquests requisits amb les
eines i els criteris oficials corresponents abans de declarar-los assolits.

## Cobertura de proves

Executa la mateixa suite i el mateix llindar que la integració contínua:

```bash
./venv/bin/python -m pytest tests/component tests/unit -q \
  --cov=custom_components.meteocat_community_edition \
  --cov-report=term-missing \
  --cov-fail-under=95
```

Consulta la sortida per mòdul: una cobertura agregada superior al llindar no
significa que cada fitxer tingui el mateix nivell de cobertura.

Última execució local: **672 proves passades**, **96,78%** de cobertura
agregada (Python 3.13.5). Tots els mòduls de la integració tenen una cobertura
igual o superior al 95%; `station_rules_flow.py` arriba al 100%.

### Àrees cobertes

- **Sensors i entitats weather**: dades, unitats, prediccions i valors absents.
- **Sensors binaris i botons**: estat d'actualització, condicions i refresh.
- **Coordinator**: planificació, quota, errors, reintents i recuperació.
- **Client API**: autenticació, respostes HTTP i límits de peticions.
- **Config flow**: configuració, opcions, migració i reautenticació.
- **Lifecycle**: setup, unload, triggers i memòria cau persistent.

---

## Executar proves

Per executar una prova concreta o un fitxer:

```bash
./venv/bin/python -m pytest tests/component/test_sensor.py -q --no-cov
./venv/bin/python -m pytest tests/component/test_weather.py -q --no-cov
```

---

## 📋 Checklist per Noves Funcionalitats

Abans de fer un PR amb noves funcionalitats:

### 1. Codi
- [ ] Segueix PEP 8
- [ ] Té docstrings
- [ ] Gestiona errors correctament
- [ ] No hi ha imports no utilitzats
- [ ] Utilitza type hints quan sigui possible

### 2. Proves
- [ ] Afegides proves per als casos d'ús nous o corregits
- [ ] Coberts casos límit (dades buides, errors, recuperació)
- [ ] Suite completa i cobertura agregada >=95%
- [ ] Proves al fitxer de component o unitat corresponent

### 3. Documentació
- [ ] README.md actualitzat (català)
- [ ] README.en.md actualitzat (anglès)
- [ ] README.es.md actualitzat (castellà)
- [ ] CHANGELOG.md actualitzat
- [ ] info.md actualitzat si cal
- [ ] Exemples d'ús afegits si escau

### 4. Integració
- [ ] GitHub Actions passa (CI/CD)
- [ ] Validació Hassfest quan el canvi afecta manifest, plataformes o traduccions
- [ ] No hi ha warnings de deprecation
- [ ] Compatible amb les versions de Home Assistant declarades

---

## 🎨 Estàndards de Codi

### Python (PEP 8)
- Indentació: 4 espais
- Línia màxima: 100 caràcters (preferiblement 88 per compatibilitat Black)
- Imports ordenats: standard library → third-party → local

### Nomenclatura
- Classes: `PascalCase`
- Funcions/mètodes: `snake_case`
- Constants: `UPPER_SNAKE_CASE`
- Variables privades: `_leading_underscore`

### Docstrings
```python
def function_name(param1: str, param2: int) -> bool:
    """Brief description.
    
    Longer description if needed.
    
    Args:
        param1: Description of param1
        param2: Description of param2
        
    Returns:
        Description of return value
        
    Raises:
        ValueError: When param1 is empty
    """
```

---

## 🔄 Workflow de Desenvolupament

1. **Fork** del repositori
2. **Branch** per la funcionalitat (`feature/nom-funcionalitat`)
3. **Desenvolupament** amb tests
4. **Verificació local**:
   ```bash
   ./venv/bin/python -m pytest tests/component tests/unit -q \
     --cov=custom_components.meteocat_community_edition \
     --cov-report=term-missing \
     --cov-fail-under=95
   ```
5. **Commit** amb missatges clars
6. **Push** i **Pull Request**
7. **CI/CD** passa automàticament
8. **Review** i merge

---

## 📈 Millora Contínua

### Objectius futurs
- [ ] Mantenir >95% cobertura sempre
- [ ] Afegir tests d'integració amb HA real
- [ ] Documentar tots els edge cases
- [ ] Millorar tests de config_flow
- [ ] Afegir tests de performance

### Mètriques a monitoritzar
- Cobertura de tests (target: >95%)
- Temps d'execució de tests (target: <2 min)
- Complexitat ciclomàtica (target: <10 per funció)
- Duplicació de codi (target: <3%)

---

## Integració amb assistents de codi

En proposar canvis o funcionalitat:

1. **Sempre inclou tests** amb cobertura >95%
2. **Documenta** en els 3 idiomes (CA/EN/ES)
3. **Verifica** format, tipus i compatibilitat amb Home Assistant
4. **Comprova** que no trenquis tests existents
5. **Gestiona errors** adequadament
6. **Utilitza** les fixtures existents a `conftest.py`
7. **Correcció d'errors**: Tot bug fix ha d'incloure un test de regressió que reprodueixi l'error i verifiqui la solució.

### Context important
- Mode Estació Meteocat: Dades en temps real + prediccions
- Mode Municipal: Només prediccions (per complementar estacions locals)
- Sensors diagnòstic: `EntityCategory.DIAGNOSTIC`
- Device grouping: Totes les entitats sota un únic dispositiu
- Events: `meteocat_community_edition_data_updated`
- Actualitzacions: Fins a 3 cops al dia (configurable)

La cobertura agregada és una mètrica del projecte, no una certificació de
Home Assistant Silver ni de HACS.
