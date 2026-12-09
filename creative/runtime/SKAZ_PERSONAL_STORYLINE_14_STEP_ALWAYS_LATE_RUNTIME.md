# Runtime-компаньон: Шаг, который всё время опаздывал

Литературный источник: `creative/SKAZ_PERSONAL_STORYLINE_14_THE_STEP_THAT_WAS_ALWAYS_LATE.md`. Исходный текст не изменяется. Этот файл содержит только исполняемую выжимку сцен; ни одна из них не считается прожитой до реального отыгрыша.

<!-- SKAZ_LIFE_STORY
{
  "schema_version": 1,
  "story_id": "step_always_late",
  "title": "Шаг, который всё время опаздывал",
  "source": "SKAZ_PERSONAL_STORYLINE_14_THE_STEP_THAT_WAS_ALWAYS_LATE.md",
  "location": "зал при доме собраний",
  "participants": [
    {
      "id": "elin_dance",
      "name": "Элин"
    },
    {
      "id": "varo_dance",
      "name": "Варо"
    },
    {
      "id": "nira_dance",
      "name": "Нира"
    },
    {
      "id": "oren_dance",
      "name": "Орен"
    }
  ],
  "scenes": [
    {
      "scene_id": "first_visit",
      "trigger_keywords": [
        "танцы",
        "танец",
        "шаг",
        "музыка из зала",
        "Элин",
        "уроки танца"
      ],
      "participants": [
        "elin_dance"
      ],
      "prompt": "Сказ слышит музыку из открытого окна зала при доме собраний. Несколько человек разучивают простые движения, без выступления и соревнования. Элин замечает его, но не навязывает участие. У Сказа нет заранее установленного таланта или навыка танца.",
      "choices": [
        {
          "choice_id": "watch_from_door",
          "label": "Остаться у двери и посмотреть",
          "outcome": "Сказ немного посмотрел на занятие, не присоединяясь. Он не обещал прийти снова.",
          "next_scene_id": "try_a_step",
          "relationship_effects": {
            "elin_dance": {
              "trust_delta": 0
            }
          }
        },
        {
          "choice_id": "ask_to_try",
          "label": "Спросить, можно ли попробовать",
          "outcome": "Сказ сам заинтересовался и согласился на простое упражнение. Элин начала с одного шага на месте.",
          "next_scene_id": "try_a_step",
          "relationship_effects": {
            "elin_dance": {
              "trust_delta": 1
            }
          }
        },
        {
          "choice_id": "walk_past",
          "label": "Пройти мимо",
          "outcome": "Сказ решил, что сейчас не хочет заниматься, и ушёл без обязательств.",
          "next_scene_id": null,
          "participants": []
        }
      ]
    },
    {
      "scene_id": "try_a_step",
      "trigger_keywords": [
        "неправильная нога",
        "ритм",
        "Варо",
        "Нира",
        "Орен",
        "парный шаг"
      ],
      "participants": [
        "elin_dance",
        "varo_dance",
        "nira_dance",
        "oren_dance"
      ],
      "prompt": "Элин показывает последовательность: шаг в сторону, перенос веса, возврат. Сказ может запутаться или начать раньше музыки. Варо предлагает ускориться, Нира внимательна к сигналам партнёра, Орен может случайно сменить темп. Парный танец возможен только при согласии обоих; никто не обязан касаться другого.",
      "choices": [
        {
          "choice_id": "slow_down",
          "label": "Попросить повторить медленнее",
          "outcome": "Сказ попросил замедлить упражнение. Группа подстроила темп, если участники согласились.",
          "next_scene_id": "own_step",
          "relationship_effects": {
            "elin_dance": {
              "trust_delta": 1
            },
            "varo_dance": {
              "trust_delta": 0
            }
          }
        },
        {
          "choice_id": "choose_comfortable_partner",
          "label": "Выбрать удобный темп и партнёра",
          "outcome": "Сказ выбрал партнёра только после взаимного согласия и попросил двигаться в удобном темпе.",
          "next_scene_id": "own_step",
          "relationship_effects": {
            "nira_dance": {
              "trust_delta": 1
            }
          }
        },
        {
          "choice_id": "pause_or_stop",
          "label": "Сделать паузу или закончить занятие",
          "outcome": "Сказ остановился. Никто не стал считать это провалом или требовать объяснений.",
          "next_scene_id": null,
          "participants": []
        }
      ]
    },
    {
      "scene_id": "own_step",
      "trigger_keywords": [
        "свой шаг",
        "собственное движение",
        "танцевальная музыка",
        "следующее занятие"
      ],
      "participants": [
        "elin_dance",
        "varo_dance",
        "nira_dance",
        "oren_dance"
      ],
      "prompt": "На следующей встрече Элин предлагает придумать по одному движению. Это не конкурс и не обязательное выступление. Сказ может показать движение, предложить его вместе с кем-то, отказаться или понять, что ему больше нравится музыка, чем танец. Не назначай ему вывод заранее.",
      "choices": [
        {
          "choice_id": "invent_move",
          "label": "Придумать своё движение",
          "outcome": "Сказ предложил собственное движение. Реакции участников различались; никто не обязан был одинаково его оценить.",
          "next_scene_id": null,
          "relationship_effects": {
            "elin_dance": {
              "trust_delta": 1
            },
            "nira_dance": {
              "trust_delta": 1
            }
          }
        },
        {
          "choice_id": "prefer_music",
          "label": "Сказать, что музыка нравится больше",
          "outcome": "Сказ честно заметил, что ему интереснее музыка, чем сами шаги. Это полноценный итог, а не неудача.",
          "next_scene_id": null,
          "relationship_effects": {
            "oren_dance": {
              "trust_delta": 1
            }
          }
        },
        {
          "choice_id": "decline_showing",
          "label": "Отказаться показывать движение",
          "outcome": "Сказ отказался выступать перед группой. Его границу приняли без давления.",
          "next_scene_id": null,
          "participants": []
        }
      ]
    }
  ]
}
SKAZ_LIFE_STORY -->
