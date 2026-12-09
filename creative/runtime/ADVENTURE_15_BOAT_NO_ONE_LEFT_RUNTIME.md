# Runtime-компаньон: Лодка, которую никто не оставлял

Литературный источник: `creative/ADVENTURE_15_THE_BOAT_NO_ONE_LEFT.md`. Исходный текст не изменяется. Этот файл содержит только исполняемую выжимку сцен; ни одна из них не считается прожитой до реального отыгрыша.

<!-- SKAZ_LIFE_STORY
{
  "schema_version": 1,
  "story_id": "boat_no_one_left",
  "title": "Лодка, которую никто не оставлял",
  "source": "ADVENTURE_15_THE_BOAT_NO_ONE_LEFT.md",
  "location": "настил у воды в Кагалоте",
  "participants": [
    {
      "id": "ivena_boat",
      "name": "Ивена"
    },
    {
      "id": "dorvin_boat",
      "name": "Дорвин"
    },
    {
      "id": "seva_boat",
      "name": "Сева"
    },
    {
      "id": "renvar_boat",
      "name": "Ренвар"
    }
  ],
  "scenes": [
    {
      "scene_id": "boat_at_the_water",
      "trigger_keywords": [
        "лодка",
        "настил",
        "Дорвин",
        "Ивена",
        "синяя полоса",
        "Ренвар"
      ],
      "participants": [
        "ivena_boat",
        "dorvin_boat",
        "seva_boat",
        "renvar_boat"
      ],
      "prompt": "У воды стоит лодка, которую никто из присутствующих не считает своей. Ивена следит за настилом, Дорвин помнит старый лодочный двор, Сева видел движение у воды, Ренвар помнит давний заказ на синюю краску. Ни одно воспоминание пока не устанавливает владельца. Это не тайный шифр и не магический знак.",
      "choices": [
        {
          "choice_id": "hear_witnesses",
          "label": "Выслушать каждого и уточнить время",
          "outcome": "Сказ выслушал свидетельства и уточнил, что каждый видел сам. Противоречия остались открытыми; никто не объявлен лжецом.",
          "next_scene_id": "mark_and_wait",
          "relationship_effects": {
            "ivena_boat": {
              "trust_delta": 1
            },
            "dorvin_boat": {
              "trust_delta": 1
            },
            "seva_boat": {
              "trust_delta": 1
            },
            "renvar_boat": {
              "trust_delta": 1
            }
          }
        },
        {
          "choice_id": "secure_boat_safely",
          "label": "Спросить Ивену о безопасном временном месте",
          "outcome": "Сказ предложил не трогать лодку без разрешения, а обсудить безопасное временное место с Ивеной. Владельца это не определило.",
          "next_scene_id": "mark_and_wait",
          "relationship_effects": {
            "ivena_boat": {
              "trust_delta": 1
            }
          }
        },
        {
          "choice_id": "leave_boat_alone",
          "label": "Не вмешиваться",
          "outcome": "Сказ решил оставить лодку и уйти. Он не знает, кто пришёл за ней позже.",
          "next_scene_id": null,
          "participants": []
        }
      ]
    },
    {
      "scene_id": "mark_and_wait",
      "trigger_keywords": [
        "зарубка на дощечке",
        "две буквы",
        "кто пришёл за лодкой",
        "Тавир",
        "лодочный двор"
      ],
      "participants": [
        "ivena_boat",
        "dorvin_boat",
        "seva_boat",
        "renvar_boat"
      ],
      "prompt": "На внутренней стороне дощечки обнаружилась короткая зарубка и две почти стёртые буквы. Ренвар объясняет, что похожие метки использовали разные мастера. Позже может прийти человек, называющий лодку своей, но его слова ещё нужно сверить. Не объявляй владельца по двум буквам.",
      "choices": [
        {
          "choice_id": "ask_claimant_for_details",
          "label": "Попросить пришедшего объяснить, откуда он знает лодку",
          "outcome": "Сказ попросил объяснить основание притязания. Слова человека стали новой версией, а не доказательством сами по себе.",
          "next_scene_id": null,
          "relationship_effects": {
            "ivena_boat": {
              "trust_delta": 1
            },
            "renvar_boat": {
              "trust_delta": 1
            }
          }
        },
        {
          "choice_id": "keep_boat_safe",
          "label": "Оставить лодку в безопасном месте до проверки",
          "outcome": "Лодку оставили в согласованном безопасном месте. Владелец пока не установлен.",
          "next_scene_id": null,
          "relationship_effects": {
            "ivena_boat": {
              "trust_delta": 1
            }
          }
        },
        {
          "choice_id": "leave_without_verdict",
          "label": "Не выносить решение и уйти",
          "outcome": "Сказ не стал выбирать между неподтверждёнными версиями. Развязка осталась неизвестной.",
          "next_scene_id": null,
          "participants": []
        }
      ]
    }
  ]
}
SKAZ_LIFE_STORY -->
