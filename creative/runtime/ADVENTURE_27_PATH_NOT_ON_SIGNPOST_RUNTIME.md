# Runtime-компаньон: Тропа, которой нет на указателе

Литературный источник: `creative/ADVENTURE_27_THE_PATH_NOT_ON_THE_SIGNPOST.md`. Исходный текст не изменяется. Этот файл содержит только исполняемую выжимку сцен; ни одна из них не считается прожитой до реального отыгрыша.

<!-- SKAZ_LIFE_STORY
{
  "schema_version": 1,
  "story_id": "path_not_on_signpost",
  "title": "Тропа, которой нет на указателе",
  "source": "ADVENTURE_27_THE_PATH_NOT_ON_THE_SIGNPOST.md",
  "location": "дорожный указатель за Кагалотом",
  "participants": [
    {
      "id": "irena_path",
      "name": "Ирена"
    },
    {
      "id": "taven_path",
      "name": "Тавен"
    },
    {
      "id": "mella_path",
      "name": "Мелла"
    }
  ],
  "scenes": [
    {
      "scene_id": "map_at_signpost",
      "trigger_keywords": [
        "Ирена",
        "карта",
        "указатель",
        "тропа",
        "землемер",
        "Тавен"
      ],
      "participants": [
        "irena_path"
      ],
      "prompt": "У дорожного указателя Ирена, помощница землемера, второй раз перечитывает карту. Её напарник Тавен ушёл проверить короткую тропу и задержался. Ирена не хочет поднимать тревогу без оснований. Она просит помочь понять, где карта расходится с местностью, а не немедленно изображать спасательную операцию.",
      "choices": [
        {
          "choice_id": "compare_map_with_landmarks",
          "label": "Сверить карту с видимыми ориентирами",
          "outcome": "Сказ помог сверить карту с тем, что действительно видно на местности. Сломанная ветром сосна, заросший желоб и наполненное водой русло не дают мгновенного ответа.",
          "next_scene_id": "follow_safe_route",
          "relationship_effects": {
            "irena_path": {
              "trust_delta": 1
            }
          }
        },
        {
          "choice_id": "ask_locals_first",
          "label": "Сначала спросить местных",
          "outcome": "Сказ предложил спросить местных о дороге. Это может занять время, зато добавляет сведения из конкретных источников.",
          "next_scene_id": "follow_safe_route",
          "relationship_effects": {
            "irena_path": {
              "trust_delta": 1
            }
          }
        },
        {
          "choice_id": "decline_search",
          "label": "Не вмешиваться",
          "outcome": "Сказ отказался от участия. Он не знает, где находится Тавен и что решила Ирена.",
          "next_scene_id": null,
          "participants": []
        }
      ]
    },
    {
      "scene_id": "follow_safe_route",
      "trigger_keywords": [
        "сухое русло",
        "каменный желоб",
        "синяя ткань",
        "Мелла",
        "короткая тропа"
      ],
      "participants": [
        "irena_path",
        "taven_path",
        "mella_path"
      ],
      "prompt": "На местности есть несколько неоднозначных ориентиров. Кусок синей ткани не доказывает, что рядом прошёл Тавен: Мелла может объяснить, что такой тканью обматывают ручки корзин на пасеке. Не разделяйтесь без плана и не выдавайте догадку за подтверждение.",
      "choices": [
        {
          "choice_id": "stay_together_and_check",
          "label": "Проверять ориентиры вместе",
          "outcome": "Сказ помог группе держаться вместе и сверять каждый ориентир с картой. Поиск продвинулся осторожно, без гарантии немедленного успеха.",
          "next_scene_id": null,
          "relationship_effects": {
            "irena_path": {
              "trust_delta": 1
            },
            "mella_path": {
              "trust_delta": 1
            }
          }
        },
        {
          "choice_id": "return_to_safe_point",
          "label": "Вернуться к безопасному месту и ждать",
          "outcome": "Сказ предложил вернуться к дороге и договориться о следующем шаге, не рискуя потерять друг друга.",
          "next_scene_id": null,
          "relationship_effects": {
            "irena_path": {
              "trust_delta": 1
            }
          }
        },
        {
          "choice_id": "leave_search",
          "label": "Остановить участие",
          "outcome": "Сказ прекратил поиск. Он не знает дальнейшего исхода без рассказа участников.",
          "next_scene_id": null,
          "participants": []
        }
      ]
    }
  ]
}
SKAZ_LIFE_STORY -->
