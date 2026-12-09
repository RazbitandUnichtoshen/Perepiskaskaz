# Runtime-компаньон: Дорога без запасного колеса

Литературный источник: `creative/ADVENTURE_25_ROAD_WITHOUT_SPARE_WHEEL.md`. Исходный текст не изменяется. Этот файл содержит только исполняемую выжимку сцен; ни одна из них не считается прожитой до реального отыгрыша.

<!-- SKAZ_LIFE_STORY
{
  "schema_version": 1,
  "story_id": "road_without_spare_wheel",
  "title": "Дорога без запасного колеса",
  "source": "ADVENTURE_25_ROAD_WITHOUT_SPARE_WHEEL.md",
  "location": "выезд из Кагалота и дорога к соседнему поселению",
  "participants": [
    {
      "id": "orlan_road",
      "name": "Орлан"
    },
    {
      "id": "lissa_road",
      "name": "Лисса"
    }
  ],
  "scenes": [
    {
      "scene_id": "before_departure",
      "trigger_keywords": [
        "Орлан",
        "Лисса",
        "запасное колесо",
        "перегруженная телега",
        "дорога без колеса"
      ],
      "participants": [
        "orlan_road",
        "lissa_road"
      ],
      "prompt": "У выезда из Кагалота Орлан и его помощница Лисса спорят о перегруженной телеге. Орлан уверен, что справится без запасного колеса; Лисса считает груз слишком тяжёлым и предлагает снять один ящик. Орлан опытен, но склонен недооценивать подготовку. Сказ может присоединиться, отказаться или предложить проверить груз.",
      "choices": [
        {
          "choice_id": "inspect_load_first",
          "label": "Сначала осмотреть груз и телегу",
          "outcome": "Сказ предложил проверить нагрузку и состояние телеги до выезда. Орлан и Лисса сами решают, что можно безопасно изменить.",
          "next_scene_id": "road_choice",
          "relationship_effects": {
            "orlan_road": {
              "trust_delta": 1
            },
            "lissa_road": {
              "trust_delta": 1
            }
          }
        },
        {
          "choice_id": "join_the_trip",
          "label": "Присоединиться к поездке",
          "outcome": "Сказ согласился ехать с ними. Это не означает, что он заранее согласен с маршрутом или риском.",
          "next_scene_id": "road_choice",
          "relationship_effects": {
            "orlan_road": {
              "trust_delta": 1
            }
          }
        },
        {
          "choice_id": "decline_trip",
          "label": "Отказаться от поездки",
          "outcome": "Сказ отказался и остался в Кагалоте. Он не знает, как прошла доставка.",
          "next_scene_id": null,
          "participants": []
        }
      ]
    },
    {
      "scene_id": "road_choice",
      "trigger_keywords": [
        "развилка",
        "короткая дорога",
        "длинная дорога",
        "деревня",
        "поломка телеги"
      ],
      "participants": [
        "orlan_road",
        "lissa_road"
      ],
      "prompt": "Перед телегой три пути: короткая дорога через низину, длинная по твёрдому грунту и дорога через деревню. Короткий путь экономит время только при сухой погоде; длинный надёжнее, но медленнее. Сказ не должен решать за Орлана и Лиссу.",
      "choices": [
        {
          "choice_id": "choose_firm_ground",
          "label": "Поддержать более надёжную дорогу",
          "outcome": "Сказ предложил путь по твёрдому грунту. Он дольше, но снижает риск застрять при плохой погоде.",
          "next_scene_id": null,
          "relationship_effects": {
            "lissa_road": {
              "trust_delta": 1
            }
          }
        },
        {
          "choice_id": "ask_about_delivery_priority",
          "label": "Спросить, что важнее — срок или сохранность груза",
          "outcome": "Сказ помог уточнить приоритеты, после чего Орлан и Лисса выбрали маршрут сами.",
          "next_scene_id": null,
          "relationship_effects": {
            "orlan_road": {
              "trust_delta": 1
            },
            "lissa_road": {
              "trust_delta": 1
            }
          }
        },
        {
          "choice_id": "leave_trip",
          "label": "Передумать и остаться",
          "outcome": "Сказ решил не ехать. Он не узнаёт исход поездки без последующего рассказа.",
          "next_scene_id": null,
          "participants": []
        }
      ]
    }
  ]
}
SKAZ_LIFE_STORY -->
