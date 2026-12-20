#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <iterator>
#include <random>
#include <string>
#include <tuple>
#include <vector>

namespace py = pybind11;


// Constants

constexpr int W = 800, H = 400;
constexpr int GROUND_Y = 330;
constexpr int FLY_FLOOR = H - 14;       // touching this in the Flying stage = elimination
constexpr int STAGE_LENGTH = 800;

constexpr double SPEED_START = 250.0;   // px/s at score 0
constexpr double SPEED_MAX = 900.0;     // px/s from score 3000 onwards
constexpr double SPEED_CAP_SCORE = 3000.0;
constexpr double DIFFICULTY_CAP_SCORE = 5000.0;
constexpr double SCORE_RATE = 0.08;     // score per pixel travelled

constexpr int PLAYER_W = 40, PLAYER_H = 44;
constexpr int PLAYER_X = 90;            // 1P x-position
constexpr int P1_X = 70, P2_X = 135;    // 2P x-positions


// Helpers

struct Rect {
    int x, y, w, h;
    int right() const { return x + w; }
    int bottom() const { return y + h; }
    bool collides(const Rect &o) const {
        return x < o.right() && o.x < right() && y < o.bottom() && o.y < bottom();
    }
    Rect inflate(int dx, int dy) const { return {x - dx / 2, y - dy / 2, w + dx, h + dy}; }
    std::tuple<int, int, int, int> tuple() const { return {x, y, w, h}; }
};

int stage_for_score(double score) { return (static_cast<int>(score) / STAGE_LENGTH) % 3; }

double speed_for_score(double score) {
    double t = std::min(score, SPEED_CAP_SCORE) / SPEED_CAP_SCORE;
    return SPEED_START + (SPEED_MAX - SPEED_START) * t;
}

double difficulty_for_score(double score) {
    return std::min(score, DIFFICULTY_CAP_SCORE) / DIFFICULTY_CAP_SCORE;
}

// --------------------------------------------------------------------------
// Player
// --------------------------------------------------------------------------
struct Player {
    int x = PLAYER_X;
    double y = GROUND_Y - PLAYER_H;
    double vy = 0.0;
    bool on_ground = true;
    double anim = 0.0;
    bool crashed = false;
    bool alive = true;
    int final_score = 0;

    void reset(int start_x = PLAYER_X, bool is_alive = true) {
        x = start_x;
        y = GROUND_Y - PLAYER_H;
        vy = 0.0;
        on_ground = true;
        anim = 0.0;
        crashed = false;
        alive = is_alive;
        final_score = 0;
    }

    Rect rect() const { return {x, static_cast<int>(y), PLAYER_W, PLAYER_H}; }
    Rect hitbox() const { return rect().inflate(-12, -10); }

    void press(int stage) {
        if (!alive) return;
        if (stage == 0) {
            if (on_ground) {
                vy = -760.0;
                on_ground = false;
            }
        } else if (stage == 1) {
            vy = -430.0;
        } else {
            vy -= 100.0;
        }
    }

    void update(double dt, int stage, bool up_held, bool down_held, double speed,
                bool floor_deadly) {
        if (!alive) return;
        anim += dt * (speed / 360.0);

        if (stage == 0) {  // ---- Running
            double gravity = (down_held && !on_ground) ? 4200.0 : 2300.0;
            vy += gravity * dt;
            y += vy * dt;
            double floor_y = GROUND_Y - PLAYER_H;
            if (y >= floor_y) {
                y = floor_y;
                vy = 0.0;
                on_ground = true;
            } else {
                on_ground = false;
            }
        } else if (stage == 1) {  // ---- Flying
            on_ground = false;
            vy += 1500.0 * dt;
            vy = std::min(vy, 700.0);
            y += vy * dt;
            if (y < 0) {
                y = 0.0;
                vy = std::max(vy, 0.0);
            }
            double floor_y = FLY_FLOOR - PLAYER_H;
            if (y >= floor_y) {
                y = floor_y;
                if (floor_deadly) crashed = true;
                else vy = -380.0;  // gentle bounce during grace time
            }
        } else {  // ---- Swimming
            on_ground = false;
            double accel = 120.0;
            if (up_held) accel -= 1350.0;
            if (down_held) accel += 1800.0;
            vy += accel * dt;
            vy -= vy * 2.2 * dt;  // water drag
            vy = std::max(-270.0, std::min(vy, 340.0));
            y += vy * dt;
            if (y < 0) { y = 0.0; vy = 0.0; }
            if (y > H - PLAYER_H) { y = H - PLAYER_H; vy = 0.0; }
        }
    }
};

// --------------------------------------------------------------------------
// Obstacles
// --------------------------------------------------------------------------
enum class Kind { Cactus, Storm, Seaweed };

struct Obstacle {
    Kind kind;
    double x;
    int y, w, h;
    double speed_mult = 1.0;

    Rect rect() const { return {static_cast<int>(x), y, w, h}; }
    Rect hitbox() const {
        if (kind == Kind::Seaweed) return rect().inflate(-10, 0);
        if (kind == Kind::Storm) return rect().inflate(-16, -14);
        return rect().inflate(-8, -8);
    }
    void update(double dt, double speed) { x -= speed * speed_mult * dt; }
    bool off_screen() const { return x + w < -30; }
    std::string kind_name() const {
        return kind == Kind::Cactus ? "cactus" : kind == Kind::Storm ? "storm" : "seaweed";
    }
};

// --------------------------------------------------------------------------
// High score persistence
// --------------------------------------------------------------------------
int load_high_score(const std::string &path) {
    std::ifstream f(path);
    if (!f) return 0;
    std::string s((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
    auto p = s.find("high_score");
    if (p == std::string::npos) return 0;
    p = s.find(':', p);
    if (p == std::string::npos) return 0;
    return static_cast<int>(std::strtol(s.c_str() + p + 1, nullptr, 10));
}

void save_high_score(const std::string &path, int value) {
    std::ofstream f(path);
    if (f) f << "{\"high_score\": " << value << "}";
}

// --------------------------------------------------------------------------
// Game
// --------------------------------------------------------------------------
class Game {
public:
    explicit Game(std::string hs_path = "dino_highscore.json", int seed = -1)
        : hs_path_(std::move(hs_path)) {
        if (seed < 0) rng_.seed(std::random_device{}());
        else rng_.seed(static_cast<unsigned>(seed));
        high_score = load_high_score(hs_path_);
        reset();
        state = "start";
    }

    // --- public state (read from Python) ---
    std::string state = "start";  // start | playing | gameover
    bool two_player = false;
    Player player;
    Player player2;
    std::vector<Obstacle> obstacles;
    double score = 0.0;
    int stage = 0;
    int high_score = 0;
    double spawn_timer = 1.5;
    double banner_timer = 0.0;
    double fly_grace = 0.0;
    double time = 0.0;
    double death_time = 0.0;
    bool new_record = false;
    int winner = 0;  // 0 = none/tie, 1 = P1, 2 = P2

    void set_two_player(bool enabled) {
        two_player = enabled;
        if (state == "start") {
            reset();
            state = "start";
        }
    }

    void reset() {
        if (two_player) {
            player.reset(P1_X, true);
            player2.reset(P2_X, true);
        } else {
            player.reset(PLAYER_X, true);
            player2.reset(P2_X, false);
        }
        obstacles.clear();
        score = 0.0;
        stage = 0;
        spawn_timer = 1.5;
        banner_timer = 0.0;
        fly_grace = 0.0;
        time = 0.0;
        death_time = 0.0;
        new_record = false;
        winner = 0;
    }

    double speed() const {
        return state == "playing" || state == "gameover" ? speed_for_score(score) : SPEED_START;
    }
    double difficulty() const { return difficulty_for_score(score); }
    int level() const { return 1 + static_cast<int>(difficulty() * 9); }

    // 1-Player update wrapper (kept for backwards compatibility)
    void update(double dt, bool press, bool up_held, bool down_held) {
        update_2p(dt, press, up_held, down_held, false, false, false);
    }

    // 2-Player update
    void update_2p(double dt,
                   bool p1_press, bool p1_up, bool p1_down,
                   bool p2_press, bool p2_up, bool p2_down) {
        time += dt;

        if (state == "start") {
            player.update(dt, 0, false, false, SPEED_START, false);
            if (two_player) {
                player2.update(dt, 0, false, false, SPEED_START, false);
            }
            if (p1_press || (two_player && p2_press)) start_playing();
            return;
        }
        if (state == "gameover") {
            death_time += dt;
            if ((p1_press || (two_player && p2_press)) && death_time > 0.4) {
                start_playing();
            }
            return;
        }

        // ---- playing
        double spd = speed_for_score(score);
        score += spd * dt * SCORE_RATE;

        int new_stage = stage_for_score(score);
        if (new_stage != stage) change_stage(new_stage);
        spd = speed_for_score(score);
        double d = difficulty_for_score(score);

        if (p1_press) player.press(stage);
        if (two_player && p2_press) player2.press(stage);

        if (fly_grace > 0) fly_grace -= dt;
        bool floor_deadly = (stage == 1 && fly_grace <= 0);

        player.update(dt, stage, p1_up, p1_down, spd, floor_deadly);
        if (two_player) {
            player2.update(dt, stage, p2_up, p2_down, spd, floor_deadly);
        }

        if (player.alive && player.crashed) eliminate_player(player);
        if (two_player && player2.alive && player2.crashed) eliminate_player(player2);

        if (all_eliminated()) {
            finish_game();
            return;
        }

        spawn_timer -= dt;
        if (spawn_timer <= 0) {
            auto fresh = spawn_obstacles(stage, d);
            obstacles.insert(obstacles.end(), fresh.begin(), fresh.end());
            spawn_timer = uniform(2.0 - 1.1 * d, 3.0 - 1.7 * d);
        }

        for (auto &o : obstacles) o.update(dt, spd);
        obstacles.erase(std::remove_if(obstacles.begin(), obstacles.end(),
                                       [](const Obstacle &o) { return o.off_screen(); }),
                        obstacles.end());

        if (banner_timer > 0) banner_timer -= dt;

        if (player.alive) {
            Rect hb1 = player.hitbox();
            for (const auto &o : obstacles) {
                if (hb1.collides(o.hitbox())) {
                    eliminate_player(player);
                    break;
                }
            }
        }

        if (two_player && player2.alive) {
            Rect hb2 = player2.hitbox();
            for (const auto &o : obstacles) {
                if (hb2.collides(o.hitbox())) {
                    eliminate_player(player2);
                    break;
                }
            }
        }

        if (all_eliminated()) {
            finish_game();
        }
    }

private:
    std::string hs_path_;
    std::mt19937 rng_;

    int randint(int a, int b) { return std::uniform_int_distribution<int>(a, b)(rng_); }
    double uniform(double a, double b) { return std::uniform_real_distribution<double>(a, b)(rng_); }
    int choice(const std::vector<double> &weights) {
        return std::discrete_distribution<int>(weights.begin(), weights.end())(rng_);
    }

    void eliminate_player(Player &p) {
        p.alive = false;
        p.crashed = true;
        p.final_score = static_cast<int>(score);
    }

    bool all_eliminated() const {
        if (!two_player) return !player.alive;
        return !player.alive && !player2.alive;
    }

    void change_stage(int new_stage) {
        stage = new_stage;
        obstacles.clear();
        spawn_timer = 1.6;
        banner_timer = 2.5;
        if (player.alive) {
            player.vy = (new_stage == 1) ? -520.0 : 0.0;
        }
        if (two_player && player2.alive) {
            player2.vy = (new_stage == 1) ? -520.0 : 0.0;
        }
        if (new_stage == 1) {
            fly_grace = 0.7;
        }
    }

    void start_playing() {
        reset();
        state = "playing";
        banner_timer = 2.5;
    }

    void finish_game() {
        state = "gameover";
        death_time = 0.0;
        if (two_player) {
            if (player.final_score > player2.final_score) winner = 1;
            else if (player2.final_score > player.final_score) winner = 2;
            else winner = 0;
        }
        if (static_cast<int>(score) > high_score) {
            high_score = static_cast<int>(score);
            new_record = true;
            save_high_score(hs_path_, high_score);
        }
    }

    std::vector<Obstacle> spawn_obstacles(int stg, double d) {
        const double x = W + 40;

        if (stg == 0) {  // ---- cacti
            std::vector<double> weights = {8 - 6 * d, 3.0, 1 + 3 * d, 2 * d};
            int cluster = choice(weights) + 1;
            std::vector<Obstacle> out;
            double cx = x;
            for (int i = 0; i < cluster; ++i) {
                int w = randint(20, 34);
                int h = randint(30 + static_cast<int>(10 * d), 52 + static_cast<int>(18 * d));
                out.push_back({Kind::Cactus, cx, GROUND_Y - h, w, h, 1.0});
                cx += w + randint(2, 8);
            }
            return out;
        }

        if (stg == 1) {  // ---- storm clouds
            double mult = 1.0 + 0.4 * d;
            int lo_y = 40, hi_y = FLY_FLOOR - 110;
            int y = randint(lo_y, hi_y);
            std::vector<Obstacle> clouds;
            clouds.push_back({Kind::Storm, x, y, randint(70, 90), 52, mult});
            if (uniform(0.0, 1.0) < 0.7 * d) {
                int delta = (randint(0, 1) ? 1 : -1) * randint(40, 100);
                int y2 = std::max(lo_y, std::min(hi_y, y + delta));
                clouds.push_back({Kind::Storm, x + randint(300, 380), y2, randint(70, 90), 52, mult});
            }
            return clouds;
        }

        // ---- stage 2: seaweed
        int mode = choice({3.0, 3.0, 2 + 4 * d});  // 0 bottom, 1 top, 2 pair
        int w = randint(28, 40);
        if (mode < 2) {
            int h = randint(80, 150 + static_cast<int>(70 * d));
            if (mode == 0) return {{Kind::Seaweed, x, H - h, w, h, 1.0}};
            return {{Kind::Seaweed, x, 0, w, h, 1.0}};
        }
        int gap_min = static_cast<int>(245 - 100 * d);  // gap shrinks 245 -> 145
        int gap = randint(gap_min, gap_min + 40);
        int top_h = randint(40, H - gap - 40);
        int bot_h = H - gap - top_h;
        return {{Kind::Seaweed, x, 0, w, top_h, 1.0},
                {Kind::Seaweed, x, H - bot_h, w, bot_h, 1.0}};
    }
};

// --------------------------------------------------------------------------
// Python bindings
// --------------------------------------------------------------------------
PYBIND11_MODULE(dino_core, m) {
    m.doc() = "Dino Stages v6 - C++ game core (1P & 2P)";

    m.attr("W") = W;
    m.attr("H") = H;
    m.attr("GROUND_Y") = GROUND_Y;
    m.attr("FLY_FLOOR") = FLY_FLOOR;
    m.attr("STAGE_LENGTH") = STAGE_LENGTH;
    m.attr("SPEED_START") = SPEED_START;
    m.attr("SPEED_MAX") = SPEED_MAX;
    m.attr("PLAYER_W") = PLAYER_W;
    m.attr("PLAYER_H") = PLAYER_H;
    m.attr("PLAYER_X") = PLAYER_X;
    m.attr("P1_X") = P1_X;
    m.attr("P2_X") = P2_X;

    m.def("stage_for_score", &stage_for_score);
    m.def("speed_for_score", &speed_for_score);
    m.def("difficulty_for_score", &difficulty_for_score);

    py::class_<Player>(m, "Player")
        .def_readonly("x", &Player::x)
        .def_readonly("y", &Player::y)
        .def_readonly("vy", &Player::vy)
        .def_readonly("on_ground", &Player::on_ground)
        .def_readonly("anim", &Player::anim)
        .def_readonly("alive", &Player::alive)
        .def_readonly("final_score", &Player::final_score)
        .def_property_readonly("rect", [](const Player &p) { return p.rect().tuple(); })
        .def_property_readonly("hitbox", [](const Player &p) { return p.hitbox().tuple(); });

    py::class_<Obstacle>(m, "Obstacle")
        .def_property_readonly("kind", &Obstacle::kind_name)
        .def_readonly("speed_mult", &Obstacle::speed_mult)
        .def_property_readonly("rect", [](const Obstacle &o) { return o.rect().tuple(); })
        .def_property_readonly("hitbox", [](const Obstacle &o) { return o.hitbox().tuple(); });

    py::class_<Game>(m, "Game")
        .def(py::init<std::string, int>(), py::arg("highscore_path") = "dino_highscore.json",
             py::arg("seed") = -1)
        .def("update", &Game::update, py::arg("dt"), py::arg("press"), py::arg("up_held"),
             py::arg("down_held"))
        .def("update_2p", &Game::update_2p,
             py::arg("dt"),
             py::arg("p1_press"), py::arg("p1_up"), py::arg("p1_down"),
             py::arg("p2_press"), py::arg("p2_up"), py::arg("p2_down"))
        .def("set_two_player", &Game::set_two_player, py::arg("enabled"))
        .def("reset", &Game::reset)
        .def_readonly("state", &Game::state)
        .def_readonly("two_player", &Game::two_player)
        .def_readonly("score", &Game::score)
        .def_readonly("stage", &Game::stage)
        .def_readonly("high_score", &Game::high_score)
        .def_readonly("banner_timer", &Game::banner_timer)
        .def_readonly("fly_grace", &Game::fly_grace)
        .def_readonly("time", &Game::time)
        .def_readonly("new_record", &Game::new_record)
        .def_readonly("winner", &Game::winner)
        .def_property_readonly("speed", &Game::speed)
        .def_property_readonly("difficulty", &Game::difficulty)
        .def_property_readonly("level", &Game::level)
        .def_property_readonly(
            "player", [](Game &g) -> Player & { return g.player; },
            py::return_value_policy::reference_internal)
        .def_property_readonly(
            "player2", [](Game &g) -> Player & { return g.player2; },
            py::return_value_policy::reference_internal)
        .def_property_readonly("obstacles", [](const Game &g) { return g.obstacles; });
}