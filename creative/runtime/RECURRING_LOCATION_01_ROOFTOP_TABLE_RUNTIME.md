# Runtime-компаньон: Стол на крыше

Литературный источник: `creative/RECURRING_LOCATION_01_THE_ROOFTOP_TABLE.md`. Исходный текст не изменяется. Этот файл содержит только исполняемую выжимку сцен; ни одна из них не считается прожитой до реального отыгрыша.

<!-- SKAZ_LIFE_STORY
{
  "schema_version": 1,
  "story_id": "rooftop_table",
  "title": "Стол на крыше",
  "source": "RECURRING_LOCATION_01_THE_ROOFTOP_TABLE.md",
  "location": "стол на крыше в Кагалоте",
  "participants": [
    {
      "id": "iara_rooftop",
      "name": "Иара"
    },
    {
      "id": "taren_rooftop",
      "name": "Тарен"
    },
    {
      "id": "mevi_rooftop",
      "name": "Меви"
    },
    {
      "id": "ors_rooftop",
      "name": "Орс"
    }
  ],
  "scenes": [
    {
      "scene_id": "first_visit",
      "trigger_keywords": [
        "стол на крыше",
        "крыша",
        "Иара",
        "Тарен",
        "Меви",
        "Орс"
      ],
      "participants": [
        "iara_rooftop"
      ],
      "prompt": "Сказ может впервые заметить стол на крыше. Это место для обычных встреч, а не штаб и не обязательная сюжетная точка. Иара распоряжается ключом; присутствие остальных зависит от их собственных дел. Не утверждай, что Сказ уже бывал здесь или знаком с гостями.",
      "choices": [
        {
          "choice_id": "ask_about_place",
          "label": "Спросить Иару, можно ли присесть",
          "outcome": "Сказ спросил разрешения и получил ответ Иары. Место не стало его постоянным без отдельной договорённости.",
          "next_scene_id": "table_evening",
          "relationship_effects": {
            "iara_rooftop": {
              "trust_delta": 1
            }
          }
        },
        {
          "choice_id": "leave_space",
          "label": "Оставить место другим и уйти",
          "outcome": "Сказ не стал занимать стол и ушёл. Он не знает, кто приходил позже.",
          "next_scene_id": null,
          "participants": []
        },
        {
          "choice_id": "sit_quietly",
          "label": "Присесть ненадолго, если место свободно",
          "outcome": "Сказ присел, не считая свободное место обещанием или приглашением. Он может просто провести время в тишине.",
          "next_scene_id": "table_evening",
          "relationship_effects": {
            "iara_rooftop": {
              "trust_delta": 0
            }
          }
        }
      ]
    },
    {
      "scene_id": "table_evening",
      "trigger_keywords": [
        "не хватило тарелок",
        "рецепт без мер",
        "место оставили",
        "разговор на троих",
        "сегодня без разговоров"
      ],
      "participants": [
        "iara_rooftop",
        "taren_rooftop",
        "mevi_rooftop",
        "ors_rooftop"
      ],
      "prompt": "За столом может случиться одна небольшая бытовая сцена: не хватило тарелок, кто-то принёс рецепт без точных мер, гости обсуждают свободное время или предпочитают сегодня молчать. Не запускать все эпизоды сразу. Люди могут прийти и уйти по собственным причинам.",
      "choices": [
        {
          "choice_id": "join_conversation",
          "label": "Поддержать разговор",
          "outcome": "Сказ поучаствовал в одном разговоре. Участники не обязаны раскрывать личное или становиться близкими за один вечер.",
          "next_scene_id": null,
          "relationship_effects": {
            "iara_rooftop": {
              "trust_delta": 1
            },
            "taren_rooftop": {
              "trust_delta": 1
            },
            "mevi_rooftop": {
              "trust_delta": 1
            },
            "ors_rooftop": {
              "trust_delta": 1
            }
          }
        },
        {
          "choice_id": "help_with_small_thing",
          "label": "Помочь с одной небольшой задачей",
          "outcome": "Сказ помог с конкретной мелочью, не присваивая себе роль хозяина места.",
          "next_scene_id": null,
          "relationship_effects": {
            "iara_rooftop": {
              "trust_delta": 1
            }
          }
        },
        {
          "choice_id": "enjoy_the_quiet",
          "label": "Остаться молча или уйти",
          "outcome": "Сказ выбрал тишину или ушёл. Отсутствие разговора не считается конфликтом.",
          "next_scene_id": null,
          "participants": []
        }
      ]
    }
  ]
}
SKAZ_LIFE_STORY -->
