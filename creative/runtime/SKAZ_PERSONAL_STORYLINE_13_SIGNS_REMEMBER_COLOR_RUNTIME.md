# Runtime-компаньон: Вывески, которые ещё помнят цвет

Литературный источник: `creative/SKAZ_PERSONAL_STORYLINE_13_THE_SIGNS_THAT_STILL_REMEMBER_COLOR.md`. Исходный текст не изменяется. Этот файл содержит только исполняемую выжимку сцен; ни одна из них не считается прожитой до реального отыгрыша.

<!-- SKAZ_LIFE_STORY
{
  "schema_version": 1,
  "story_id": "signs_remember_color",
  "title": "Вывески, которые ещё помнят цвет",
  "source": "SKAZ_PERSONAL_STORYLINE_13_THE_SIGNS_THAT_STILL_REMEMBER_COLOR.md",
  "location": "мастерская Эрмы в Кагалоте",
  "participants": [
    {
      "id": "erma_signs",
      "name": "Эрма"
    },
    {
      "id": "nim_signs",
      "name": "Ним"
    },
    {
      "id": "doren_signs",
      "name": "Дорен"
    },
    {
      "id": "sava_signs",
      "name": "Сава"
    }
  ],
  "scenes": [
    {
      "scene_id": "first_visit",
      "trigger_keywords": [
        "вывеска",
        "вывески",
        "краска",
        "Эрма",
        "мастерская вывесок",
        "Ним"
      ],
      "participants": [
        "erma_signs",
        "nim_signs"
      ],
      "prompt": "Сказ замечает небольшую мастерскую Эрмы: доски с облупившейся краской, банки с оттенками и трафареты. Эрма занята несколькими заказами и может предложить только простое безопасное дело. Ним рядом придумывает названия цветов. Сказ не обязан помогать или становиться мастером; он может посмотреть, спросить, попробовать или уйти.",
      "choices": [
        {
          "choice_id": "ask_for_small_task",
          "label": "Спросить, чем можно помочь",
          "outcome": "Сказ сам попросил небольшое поручение. Эрма объяснила простую задачу и не стала поручать ему сложную роспись без обучения.",
          "next_scene_id": "old_sign",
          "relationship_effects": {
            "erma_signs": {
              "trust_delta": 1
            },
            "nim_signs": {
              "trust_delta": 0
            }
          }
        },
        {
          "choice_id": "watch_and_talk",
          "label": "Понаблюдать и поговорить с Нимом",
          "outcome": "Сказ немного понаблюдал за работой и поговорил с Нимом о его названиях оттенков. Знакомство осталось лёгким и без обязательств.",
          "next_scene_id": "old_sign",
          "relationship_effects": {
            "erma_signs": {
              "trust_delta": 0
            },
            "nim_signs": {
              "trust_delta": 1
            }
          }
        },
        {
          "choice_id": "leave_workshop",
          "label": "Пройти мимо",
          "outcome": "Сказ не стал вмешиваться и ушёл. Он не приобрёл знакомство и не обещал возвращаться.",
          "next_scene_id": null,
          "participants": []
        }
      ]
    },
    {
      "scene_id": "old_sign",
      "trigger_keywords": [
        "Дорен",
        "старая вывеска",
        "потёртости",
        "оттенок",
        "восстановить вывеску"
      ],
      "participants": [
        "erma_signs",
        "nim_signs",
        "doren_signs",
        "sava_signs"
      ],
      "prompt": "Дорен принёс вывеску своей лавки и хочет сохранить её прежний вид, но первоначальные цвета выцвели. Сава помнит, что вывеска была светлее; Ним предлагает тёмную окантовку; Эрма предлагает сначала очистить маленький участок. Решение о виде вывески остаётся за Дореном.",
      "choices": [
        {
          "choice_id": "restore_only_known_details",
          "label": "Восстановить только различимые детали",
          "outcome": "Сказ поддержал осторожное восстановление только тех деталей, которые можно различить. Неизвестные цвета не были выдуманы.",
          "next_scene_id": "nim_mistake",
          "relationship_effects": {
            "erma_signs": {
              "trust_delta": 1
            },
            "doren_signs": {
              "trust_delta": 1
            }
          }
        },
        {
          "choice_id": "preserve_wear",
          "label": "Сохранить часть потёртостей",
          "outcome": "Сказ предложил оставить часть следов времени. Дорену дали возможность решить, какие потёртости ему дороги.",
          "next_scene_id": "nim_mistake",
          "relationship_effects": {
            "doren_signs": {
              "trust_delta": 1
            },
            "sava_signs": {
              "trust_delta": 1
            }
          }
        },
        {
          "choice_id": "let_owner_choose",
          "label": "Показать Дорену пробные оттенки",
          "outcome": "Сказ предложил сравнить несколько пробных оттенков и оставить окончательный выбор владельцу вывески.",
          "next_scene_id": "nim_mistake",
          "relationship_effects": {
            "doren_signs": {
              "trust_delta": 2
            },
            "erma_signs": {
              "trust_delta": 1
            }
          }
        }
      ]
    },
    {
      "scene_id": "nim_mistake",
      "trigger_keywords": [
        "Ним",
        "ошибка",
        "расплылась краска",
        "смешались цвета",
        "табличка"
      ],
      "participants": [
        "erma_signs",
        "nim_signs"
      ],
      "prompt": "Ним поторопился и нанёс новый слой до высыхания предыдущего. Цвета смешались. Он злится, потому что хотел показать самостоятельность; Эрма останавливает его, чтобы он не испортил работу ещё сильнее. Сказ не должен решать за них, как им мириться.",
      "choices": [
        {
          "choice_id": "let_nim_speak",
          "label": "Дать Ниму выговориться",
          "outcome": "Сказ выслушал Нима, не обесценивая его ошибку. Ним не обязан сразу успокоиться.",
          "next_scene_id": null,
          "relationship_effects": {
            "nim_signs": {
              "trust_delta": 1
            }
          }
        },
        {
          "choice_id": "offer_repair_together",
          "label": "Предложить вместе понять, что можно спасти",
          "outcome": "Сказ предложил спокойно оценить повреждение. Ним мог принять помощь или отказаться; результат ограничен тем, что реально удалось исправить.",
          "next_scene_id": null,
          "relationship_effects": {
            "nim_signs": {
              "trust_delta": 1
            },
            "erma_signs": {
              "trust_delta": 1
            }
          }
        },
        {
          "choice_id": "give_space",
          "label": "Не вмешиваться и дать им время",
          "outcome": "Сказ не стал вмешиваться. Эрма и Ним продолжили разбираться сами; Сказ не знает их дальнейшего разговора.",
          "next_scene_id": null,
          "participants": []
        }
      ]
    }
  ]
}
SKAZ_LIFE_STORY -->
