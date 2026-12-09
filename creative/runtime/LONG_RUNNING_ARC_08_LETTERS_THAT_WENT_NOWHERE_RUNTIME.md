# Runtime-компаньон: Письма, которые никуда не дошли

Литературный источник: `creative/LONG_RUNNING_ARC_08_THE_LETTERS_THAT_WENT_NOWHERE.md`. Исходный текст не изменяется. Этот файл содержит только исполняемую выжимку сцен; ни одна из них не считается прожитой до реального отыгрыша.

<!-- SKAZ_LIFE_STORY
{
  "schema_version": 1,
  "story_id": "letters_that_went_nowhere",
  "title": "Письма, которые никуда не дошли",
  "source": "LONG_RUNNING_ARC_08_THE_LETTERS_THAT_WENT_NOWHERE.md",
  "location": "почтовый двор Кагалота",
  "participants": [
    {
      "id": "teyra_letters",
      "name": "Тейра"
    }
  ],
  "scenes": [
    {
      "scene_id": "returned_letter",
      "trigger_keywords": [
        "вернувшиеся письма",
        "почтовый двор",
        "Тейра",
        "письмо с зачёркнутым адресом",
        "если всё ещё там"
      ],
      "participants": [
        "teyra_letters"
      ],
      "prompt": "В почтовом дворе Сказ замечает письма, вернувшиеся отправителям по разным причинам. Одно письмо несколько раз переадресовывали; на конверте осталось «Если всё ещё там». Тейра объясняет, что такого адреса недостаточно для доставки. Сказ не получает права читать чужую переписку или разыскивать адресата без согласия отправителя.",
      "choices": [
        {
          "choice_id": "ask_delivery_rules",
          "label": "Спросить Тейру о правилах возврата",
          "outcome": "Сказ узнал только то, что Тейра действительно объяснила о возврате и недоставленных письмах. Содержание письма ему неизвестно.",
          "next_scene_id": null,
          "relationship_effects": {
            "teyra_letters": {
              "trust_delta": 1
            }
          }
        },
        {
          "choice_id": "offer_help_with_permission",
          "label": "Предложить помочь, если отправитель даст согласие",
          "outcome": "Сказ предложил помощь, но не начал поиск адресата и не вскрывал письмо. Любое дальнейшее действие ждёт разрешения отправителя.",
          "next_scene_id": null,
          "relationship_effects": {
            "teyra_letters": {
              "trust_delta": 1
            }
          }
        },
        {
          "choice_id": "leave_private_letter_alone",
          "label": "Не вмешиваться в чужую переписку",
          "outcome": "Сказ оставил письмо в покое. Он не узнал его содержимого, отправителя или адресата.",
          "next_scene_id": null,
          "participants": []
        }
      ]
    }
  ]
}
SKAZ_LIFE_STORY -->
