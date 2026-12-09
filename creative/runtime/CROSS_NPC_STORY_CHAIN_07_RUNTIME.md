# Runtime-схема: перекрёстная цепочка «Ключ, который переходил из рук в руки»

Источник литературного сюжета: creative/CROSS_NPC_STORY_CHAIN_07_THE_KEY_THAT_CHANGED_HANDS.md.
Этот файл содержит только машиночитаемые развилки для runtime; художественный источник остаётся главным описанием сцен. Ни один эпизод не считается прожитым до выбора Сказа.

<!-- SKAZ_LIFE_STORY
{
  "schema_version": 1,
  "story_id": "key_that_changed_hands",
  "title": "Ключ, который переходил из рук в руки",
  "location": "доска объявлений и общая кладовая Кагалота",
  "participants": [
    {
      "id": "kel",
      "name": "Кел"
    },
    {
      "id": "vesta",
      "name": "Веста"
    },
    {
      "id": "olven",
      "name": "Олвен"
    },
    {
      "id": "rada",
      "name": "Рада"
    },
    {
      "id": "marten",
      "name": "Мартен"
    }
  ],
  "offscreen_events": [
    {
      "event_id": "olven_finds_smudged_register_note",
      "after_scene_id": "three_theories",
      "after_choice_ids": [
        "ask_olven_for_records"
      ],
      "delay_days": 1,
      "participants": [
        "olven"
      ],
      "summary": "Пока Сказа не было рядом, Олвен выделил время на старые записи и нашёл выцветшую пометку о ящике для образцов красок. Чернила расплылись, поэтому он не стал делать окончательный вывод и решил сверить её с Мартеном.",
      "reveal_in_scene": "marten_confession"
    }
  ],
  "scenes": [
    {
      "scene_id": "key_on_board",
      "trigger_keywords": [
        "ключ",
        "связка",
        "доска объявлений",
        "бирка",
        "Кел",
        "Веста",
        "Рада"
      ],
      "participants": [
        "kel",
        "vesta",
        "rada"
      ],
      "prompt": "На доске объявлений висит старый ключ и записка: «Вернуть тому, кто знает, куда он подходит». Это обычный ключ, не артефакт. Кел предполагает, что он от шкафа для инструментов; Веста узнаёт похожую бирку, но не уверена; Рада напоминает, что нельзя проверять ключ во всех дверях подряд. Сказ может вмешаться, спросить, не трогать ключ или оставить понятную записку. Никто не обязан ждать его решения.",
      "choices": [
        {
          "choice_id": "ask_who_left_key",
          "label": "Спросить, кто оставил ключ",
          "outcome": "Сказ спросил, кто повесил ключ. Никто не знал наверняка; Кел и Веста предложили проверить свои версии, а Рада попросила не трогать чужие помещения без разрешения.",
          "relationship_effects": {
            "kel": {
              "trust_delta": 1
            },
            "vesta": {
              "trust_delta": 1
            },
            "rada": {
              "trust_delta": 1
            }
          },
          "next_scene_id": "three_theories"
        },
        {
          "choice_id": "take_key_leave_note",
          "label": "Взять ключ и оставить записку",
          "outcome": "Сказ снял ключ, оставив ясную записку о том, где его искать. Он взял на себя ответственность за вещь, но не присвоил её и не стал проверять чужие замки.",
          "relationship_effects": {
            "kel": {
              "trust_delta": 1
            },
            "vesta": {
              "trust_delta": 0
            },
            "rada": {
              "trust_delta": 1
            }
          },
          "next_scene_id": "three_theories"
        },
        {
          "choice_id": "leave_key_untouched",
          "label": "Не трогать ключ",
          "outcome": "Сказ решил не вмешиваться и ушёл. Он не знает, что остальные решили делать с ключом; у него нет новых сведений или обязательств.",
          "relationship_effects": {
            "kel": {
              "trust_delta": 0
            },
            "vesta": {
              "trust_delta": 0
            },
            "rada": {
              "trust_delta": 0
            }
          },
          "next_scene_id": null,
          "participants": []
        },
        {
          "choice_id": "set_safe_return_place",
          "label": "Предложить место для возврата",
          "outcome": "Сказ предложил оставить ключ в известном месте с записью о находке. Рада одобрила ясный порядок, но напомнила, что это не заменяет поиск владельца.",
          "relationship_effects": {
            "rada": {
              "trust_delta": 2
            },
            "kel": {
              "trust_delta": 0
            },
            "vesta": {
              "trust_delta": 0
            }
          },
          "next_scene_id": "three_theories"
        }
      ]
    },
    {
      "scene_id": "three_theories",
      "trigger_keywords": [
        "ключ",
        "шкаф",
        "короб",
        "ящик",
        "Олвен",
        "бирка",
        "версии"
      ],
      "participants": [
        "kel",
        "vesta",
        "olven",
        "rada"
      ],
      "prompt": "Участники предлагают три версии: Кел думает о шкафе для инструментов, Веста вспоминает короб для старых вывесок, Олвен предполагает ящик с макетами переплётов. Проверка шкафа показывает, что ключ не подходит. Веста помнит только часть истории. Олвен готов посмотреть старые записи, но это займёт время. Сказ может выбрать одну версию, предложить проверить их по очереди или сначала спросить владельцев помещений.",
      "choices": [
        {
          "choice_id": "check_kels_cabinet",
          "label": "Проверить версию Кела с разрешения владельца",
          "outcome": "Сказ помог проверить шкаф с разрешения владельца. Ключ не подошёл. Кел признал ошибку без унижения; теперь у них есть одна проверенная, но неверная версия.",
          "relationship_effects": {
            "kel": {
              "trust_delta": 1
            },
            "vesta": {
              "trust_delta": 0
            },
            "olven": {
              "trust_delta": 0
            },
            "rada": {
              "trust_delta": 1
            }
          },
          "next_scene_id": "marten_confession"
        },
        {
          "choice_id": "follow_vestas_memory",
          "label": "Помочь Весте восстановить воспоминание",
          "outcome": "Сказ помог Весте восстановить детали о коробе для вывесок. Она вспомнила, что его переносили, но не стала утверждать, что ключ точно от него.",
          "relationship_effects": {
            "vesta": {
              "trust_delta": 2
            },
            "kel": {
              "trust_delta": 0
            },
            "olven": {
              "trust_delta": 0
            },
            "rada": {
              "trust_delta": 0
            }
          },
          "next_scene_id": "marten_confession"
        },
        {
          "choice_id": "ask_olven_for_records",
          "label": "Попросить Олвена проверить старые записи",
          "outcome": "Сказ попросил Олвена посмотреть записи. Олвен согласился, но предупредил, что не бросит текущие заказы ради чужой загадки.",
          "relationship_effects": {
            "olven": {
              "trust_delta": 1
            },
            "kel": {
              "trust_delta": 0
            },
            "vesta": {
              "trust_delta": 0
            },
            "rada": {
              "trust_delta": 0
            }
          },
          "next_scene_id": "marten_confession"
        },
        {
          "choice_id": "ask_owners_first",
          "label": "Сначала спросить владельцев помещений",
          "outcome": "Сказ настоял, чтобы сначала спросили владельцев помещений. Проверка стала медленнее, зато никто не нарушил чужие границы и не повредил чужие вещи.",
          "relationship_effects": {
            "rada": {
              "trust_delta": 2
            },
            "kel": {
              "trust_delta": 0
            },
            "vesta": {
              "trust_delta": 0
            },
            "olven": {
              "trust_delta": 1
            }
          },
          "next_scene_id": "marten_confession"
        },
        {
          "choice_id": "leave_investigation_to_others",
          "label": "Оставить дальнейшие поиски другим",
          "outcome": "Сказ решил не продолжать расследование. Остальные могут заняться ключом сами, но Сказ не знает, чем это закончится, пока ему не расскажут.",
          "relationship_effects": {
            "kel": {
              "trust_delta": 0
            },
            "vesta": {
              "trust_delta": 0
            },
            "olven": {
              "trust_delta": 0
            },
            "rada": {
              "trust_delta": 0
            }
          },
          "next_scene_id": null
        }
      ]
    },
    {
      "scene_id": "marten_confession",
      "trigger_keywords": [
        "Мартен",
        "вывесочник",
        "рабочее место",
        "ключ",
        "записка"
      ],
      "participants": [
        "marten",
        "olven"
      ],
      "prompt": "Если поиски продолжаются, выясняется, что ключ оставил Мартен, бывший помощник вывесочника. Он нашёл его при разборе старого рабочего места и забыл, откуда ключ. Он не устраивал загадку намеренно и стесняется своей забывчивости. Мартен может вспомнить, что ключ был от ящика для образцов красок, который передали в общую кладовую. Не высмеивай его и не делай вид, будто Сказ знал это заранее.",
      "choices": [
        {
          "choice_id": "let_marten_explain",
          "label": "Дать Мартену спокойно объяснить",
          "outcome": "Сказ дал Мартену спокойно объяснить, откуда взялся ключ. Мартен признался, что забыл назначение ключа и не хотел выглядеть небрежным.",
          "relationship_effects": {
            "marten": {
              "trust_delta": 2
            },
            "olven": {
              "trust_delta": 1
            }
          },
          "next_scene_id": "box_in_storehouse"
        },
        {
          "choice_id": "ask_calmly_about_workplace",
          "label": "Спокойно спросить о старом рабочем месте",
          "outcome": "Сказ задал Мартену несколько спокойных вопросов. Тот вспомнил ящик для образцов красок, но не был уверен, сохранился ли он.",
          "relationship_effects": {
            "marten": {
              "trust_delta": 1
            },
            "olven": {
              "trust_delta": 0
            }
          },
          "next_scene_id": "box_in_storehouse"
        },
        {
          "choice_id": "mock_martens_forgetfulness",
          "label": "Публично пошутить над забывчивостью",
          "outcome": "Сказ неудачно пошутил над забывчивостью Мартена при других. Мартен смутился и стал менее охотно объяснять подробности; не превращай это в мгновенную вражду.",
          "relationship_effects": {
            "marten": {
              "trust_delta": -2
            },
            "olven": {
              "trust_delta": -1
            }
          },
          "next_scene_id": "box_in_storehouse"
        },
        {
          "choice_id": "leave_marten_alone",
          "label": "Не расспрашивать Мартена",
          "outcome": "Сказ решил не расспрашивать Мартена. Происхождение ключа осталось ему неизвестно; он не стал делать вид, будто разгадал историю.",
          "participants": [],
          "next_scene_id": null
        }
      ]
    },
    {
      "scene_id": "box_in_storehouse",
      "trigger_keywords": [
        "общая кладовая",
        "образцы красок",
        "цветовые карточки",
        "ящик",
        "ключ"
      ],
      "participants": [
        "marten",
        "olven",
        "rada"
      ],
      "prompt": "В общей кладовой находится обычный ящик с образцами красок. Ключ подходит. Внутри выцветшие цветовые карточки, обрезки дерева и список названий красок, часть которых уже никто не использует. Сказ не решает судьбу чужих вещей единолично. Он может вернуть ящик в мастерскую и спросить, кому он нужен, передать карточки работающим с цветом, оставить их в кладовой с подписью или договориться о разборе.",
      "choices": [
        {
          "choice_id": "return_box_to_workshop",
          "label": "Вернуть ящик и спросить, кому он нужен",
          "outcome": "Сказ вернул ящик в мастерскую и спросил, кому могут пригодиться образцы. Решение о дальнейшей судьбе вещей осталось за владельцами.",
          "relationship_effects": {
            "marten": {
              "trust_delta": 1
            },
            "olven": {
              "trust_delta": 1
            },
            "rada": {
              "trust_delta": 1
            }
          },
          "next_scene_id": null
        },
        {
          "choice_id": "share_cards_with_craftspeople",
          "label": "Передать карточки тем, кто работает с цветом",
          "outcome": "Сказ предложил передать часть карточек ремесленникам, которым они могут пригодиться. Владельцы согласовали передачу; никто не забрал чужое без спроса.",
          "relationship_effects": {
            "marten": {
              "trust_delta": 1
            },
            "olven": {
              "trust_delta": 2
            },
            "rada": {
              "trust_delta": 1
            }
          },
          "next_scene_id": null
        },
        {
          "choice_id": "label_and_store_box",
          "label": "Оставить ящик в кладовой с подписью",
          "outcome": "Сказ помог оставить ящик в кладовой с понятной подписью о содержимом и происхождении. Вещи не стали ценнее, но теперь их не перепутают с бесхозным хламом.",
          "relationship_effects": {
            "marten": {
              "trust_delta": 0
            },
            "olven": {
              "trust_delta": 1
            },
            "rada": {
              "trust_delta": 2
            }
          },
          "next_scene_id": null
        },
        {
          "choice_id": "agree_on_dismantling",
          "label": "Договориться о разборе ненужного",
          "outcome": "Сказ помог договориться, какие образцы сохранить, а какие разобрать. Решение приняли те, кому принадлежали вещи.",
          "relationship_effects": {
            "marten": {
              "trust_delta": 0
            },
            "olven": {
              "trust_delta": 1
            },
            "rada": {
              "trust_delta": 1
            }
          },
          "next_scene_id": null
        }
      ]
    }
  ]
}
SKAZ_LIFE_STORY -->
