# 设计文档（UML）

> 用 VS Code `PlantUML` 插件或 `plantuml.jar` 渲染以下代码块即可得到类图/时序图/状态图。

## 1. 类图

```plantuml
@startuml InkQuest Class Diagram
skinparam classAttributeIconSize 0
skinparam packageStyle rectangle

package "domain (纯 Pydantic)" {
  class WorldBundle { title; profile; killer; solution }
  class CharacterCard { name; aliases; role; persona; secrets }
  class ClueCard { code; name; description; act_idx; is_key }
  class Beat { who; what; is_secret; is_key; act_idx }
  class Act { idx; title; goal }
  class Secret { content; act_idx; evidence_code; trust_threshold }
}

package "llm (Strategy + Adapter + Decorator)" {
  abstract class LLMClient {
    +provider: str
    +model: str
    +complete(prompt, system, json_schema, temperature, seed, keep_alive)
  }
  class OllamaClient
  class OpenAICompatClient
  class MockClient
  class CachedLLMClient {
    -inner: LLMClient
    -repo: LLMCacheRepo
    +complete(...)
  }
  class LLMFactory { +build_client(spec, role, repo) }
}

package "compiler" {
  class BookCompiler { +compile_text(session, book, progress) }
  class Chunker { +split_chapters(); +chunk_text() }
  abstract class BaseExtractor { #parse(raw); +extract(client, chunk) }
  class CharacterExtractor
  class ClueExtractor
  class BeatExtractor
  class Heuristics { +extract_characters(); +extract_clues(); +extract_beats() }
  class StagePlanner { +detect_profile(); +plan_acts(); +assign_clue_acts() }
  class WorldMerger
}

package "game" {
  class GameService {
    +create_session(book_id)
    +get_state(session_id)
    +chat(session_id, character, text)
    +search(session_id)
    +show_evidence(session_id, character, code)
    +advance(session_id)
    +guess(session_id, name)
  }
  class MemoryRetriever { +visible(book_id, character, act_idx, trust, evidence) }
  class Guardrail <<module>> { +check_input(); +check_output(); +deflection() }
  class NpcAgent { +reply(...) }
}

package "db (Repository)" {
  class Book
  class Character
  class Clue
  class Memory
  class GameSession
  class NpcState
  class DialogueTurn
  class LLMCache
  class CompileJob
}

LLMClient <|-- OllamaClient
LLMClient <|-- OpenAICompatClient
LLMClient <|-- MockClient
LLMClient <|-- CachedLLMClient
CachedLLMClient o-- LLMClient
LLMFactory ..> LLMClient : creates

BookCompiler --> Chunker
BookCompiler --> BaseExtractor
BookCompiler --> Heuristics
BookCompiler --> StagePlanner
BookCompiler --> WorldMerger
BookCompiler ..> WorldBundle : produces
BaseExtractor <|-- CharacterExtractor
BaseExtractor <|-- ClueExtractor
BaseExtractor <|-- BeatExtractor

GameService --> MemoryRetriever
GameService --> NpcAgent
GameService ..> Guardrail
NpcAgent --> LLMClient
GameService --> LLMCache
GameService --> CompileJob
GameService ..> GameSession
@enduml
```

## 2. 时序图：一次审问

```plantuml
@startuml
actor 玩家
participant "FastAPI" as API
participant GameService
participant Guardrail
participant MemoryRetriever
participant NpcAgent
database "DB (memories / turns)" as DB

玩家 -> API : POST /sessions/{id}/chat {character,text}
API -> GameService : chat()
GameService -> Guardrail : check_input(text)
alt 命中剧透/元问题
  Guardrail --> GameService : blocked
  GameService -> DB : 记录 turns(trace)
  GameService --> API : {reply: 挡回话术, blocked:true}
else 正常提问
  GameService -> MemoryRetriever : visible(act_idx, trust, evidence)
  MemoryRetriever -> DB : SELECT memories WHERE act_idx<=current
  MemoryRetriever --> GameService : 可见记忆 + 锁定条数
  GameService -> NpcAgent : reply(persona, memories, trust, panic)
  NpcAgent --> GameService : reply + trace
  GameService -> Guardrail : check_output(未解锁名词)
  GameService -> DB : 更新 trust/panic, 写入 turns
  GameService --> API : {reply, trace, trust, panic}
end
API --> 玩家 : JSON
@enduml
```

## 3. 状态图：分幕推进

```plantuml
@startuml
[*] --> 第一幕 : create_session
第一幕 --> 第二幕 : advance() / 解锁 act_idx=2 的记忆与物证
第二幕 --> 第三幕 : advance()
第三幕 --> 结局 : guess(name) 正确
第三幕 --> 第三幕 : 继续审问 / 出示证据
结局 --> [*]
note right of 第一幕
  玩家只能检索 act_idx <= 1 的记忆
  输出守卫拦截未来物证名
end note
@enduml
```

## 4. 设计模式对照

| 模式 | 位置 | 解决的问题 |
|---|---|---|
| Strategy | `LLMClient` 实现、`StagePlanner` 的三种 profile | 换模型/换作家风格不改调用方 |
| Adapter | `OpenAICompatClient` | 兼容 OpenAI/DeepSeek/Qwen 等 |
| Decorator | `CachedLLMClient` | 零侵入加缓存与命中统计 |
| Template Method | `BaseExtractor.extract()` 固定“提示→调用→校验→重试”骨架 | 复用抽取流程 |
| Facade | `BookCompiler`、`GameService` | 对 API 层隐藏流水线细节 |
| State | 会话 `act_idx` 推进 | 分幕状态与解锁规则 |
| Repository | `db/` + `cache_repo` | 隔离存储，便于换库 |
