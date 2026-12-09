# Runtime-компаньон: Час, когда город не шумит

Литературный источник: `creative/ADVENTURE_34_THE_HOUR_WITHOUT_NOISE.md`. Исходный текст не изменяется. Этот файл содержит только исполняемую выжимку сцен; ни одна из них не считается прожитой до реального отыгрыша.

<!-- SKAZ_LIFE_STORY
{
  "schema_version": 1,
  "story_id": "hour_without_noise",
  "title": "Час, когда город не шумит",
  "source": "ADVENTURE_34_THE_HOUR_WITHOUT_NOISE.md",
  "location": "жилой переулок Кагалота",
  "participants": [
    {
      "id": "tarvin_quiet",
      "name": "Тарвин"
    },
    {
      "id": "sevi_quiet",
      "name": "Севи"
    },
    {
      "id": "lorn_quiet",
      "name": "Лорн"
    }
  ],
  "scenes": [
    {
      "scene_id": "three_needs",
      "trigger_keywords": [
        "Тарвин",
        "Севи",
        "Лорн",
        "шум во дворе",
        "тишина после полудня"
      ],
      "participants": [
        "tarvin_quiet",
        "sevi_quiet",
        "lorn_quiet"
      ],
      "prompt": "В жилом переулке спорят из-за шума. Тарвин работает по ночам и просит два часа тишины после полудня. Севи торгует именно в эти часы, когда больше покупателей. Лорн чинит ящики при дневном свете и после заката помогает семье. У каждого есть реальная причина; никто не обязан уступать всё.",
      "choices": [
        {
          "choice_id": "listen_to_each",
          "label": "Выслушать каждого отдельно",
          "outcome": "Сказ дал каждому объяснить, что именно ему мешает и что он может изменить. Ни одну просьбу не объявили капризом.",
          "next_scene_id": "trial_arrangement",
          "relationship_effects": {
            "tarvin_quiet": {
              "trust_delta": 1
            },
            "sevi_quiet": {
              "trust_delta": 1
            },
            "lorn_quiet": {
              "trust_delta": 1
            }
          }
        },
        {
          "choice_id": "propose_small_trial",
          "label": "Предложить короткий пробный порядок",
          "outcome": "Сказ предложил проверить небольшой временный компромисс, не превращая его в постоянное правило без согласия.",
          "next_scene_id": "trial_arrangement",
          "relationship_effects": {
            "tarvin_quiet": {
              "trust_delta": 1
            },
            "sevi_quiet": {
              "trust_delta": 1
            },
            "lorn_quiet": {
              "trust_delta": 1
            }
          }
        },
        {
          "choice_id": "stay_out",
          "label": "Не вмешиваться",
          "outcome": "Сказ не стал вмешиваться. Он не знает, как соседи решили спор.",
          "next_scene_id": null,
          "participants": []
        }
      ]
    },
    {
      "scene_id": "trial_arrangement",
      "trigger_keywords": [
        "пробный порядок",
        "два часа тишины",
        "перенести торговлю",
        "дневной свет",
        "компромисс во дворе"
      ],
      "participants": [
        "tarvin_quiet",
        "sevi_quiet",
        "lorn_quiet"
      ],
      "prompt": "Соседи обсуждают пробный порядок. Тарвин может быть резким от усталости, но его просьба не становится неразумной. Севи не обязана терять самые выгодные часы торговли. Лорн не может полностью перенести работу на вечер. Любое соглашение должно учитывать цену для каждого и может не получиться.",
      "choices": [
        {
          "choice_id": "agree_limited_trial",
          "label": "Согласовать ограниченный пробный вариант",
          "outcome": "Соседи согласились попробовать ограниченный порядок на короткое время. Это не постоянное решение и его можно пересмотреть.",
          "next_scene_id": null,
          "relationship_effects": {
            "tarvin_quiet": {
              "trust_delta": 1
            },
            "sevi_quiet": {
              "trust_delta": 1
            },
            "lorn_quiet": {
              "trust_delta": 1
            }
          }
        },
        {
          "choice_id": "no_agreement",
          "label": "Признать, что договориться не получилось",
          "outcome": "Соседи не пришли к общему решению. Они могут остаться недовольны, но это не означает автоматическую вражду.",
          "next_scene_id": null,
          "relationship_effects": {
            "tarvin_quiet": {
              "trust_delta": 0
            },
            "sevi_quiet": {
              "trust_delta": 0
            },
            "lorn_quiet": {
              "trust_delta": 0
            }
          }
        },
        {
          "choice_id": "withdraw",
          "label": "Отойти от спора",
          "outcome": "Сказ решил не быть посредником. Соседи продолжили решать вопрос без него.",
          "next_scene_id": null,
          "participants": []
        }
      ]
    }
  ]
}
SKAZ_LIFE_STORY -->
