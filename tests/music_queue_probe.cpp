#include "MusicQueue.h"
#include <cassert>
#include <iostream>
#include <set>

int main() {
  std::vector<JF360::MusicTrack> songs;
  for (int i = 0; i < 12; ++i) {
    JF360::MusicTrack song;
    song.id = std::string(1, 'A' + i);
    song.sourceIndex = i;
    songs.push_back(song);
  }
  // Duplicate playlist entries must remain separate positions.
  songs[7].id = songs[2].id;
  JF360::MusicQueue queue;
  queue.Load(songs, 7, false, 123);
  assert(queue.Size() == 12 && queue.Current()->sourceIndex == 7);
  assert(queue.Previous() == 6 && queue.Next(true) == 8);
  queue.SetRepeat(2);
  assert(queue.Next(true) == 7 && queue.Next(false) == 8);
  queue.SetRepeat(0);
  queue.Select(11);
  assert(queue.Next(true) == -1);
  queue.SetRepeat(1);
  assert(queue.Next(true) == 0);
  queue.Select(0);
  assert(queue.Previous() == 11);

  queue.Load(songs, 7, true, 321);
  assert(queue.Current()->sourceIndex == 7 && queue.Cursor() == 0);
  std::set<int> positions;
  for (int i = 0; i < queue.Size(); ++i) positions.insert(queue.At(i)->sourceIndex);
  assert(positions.size() == songs.size());
  queue.Select(3);
  int history[4];
  for (int i = 0; i < 4; ++i) history[i] = queue.At(i)->sourceIndex;
  queue.ToggleShuffle(9);
  for (int i = 0; i < 4; ++i) assert(history[i] == queue.At(i)->sourceIndex);
  for (int i = 5; i < queue.Size(); ++i)
    assert(queue.At(i - 1)->sourceIndex < queue.At(i)->sourceIndex);

  JF360::MusicTrack added;
  added.id = "Play next";
  assert(queue.Add(added, true) && queue.At(4)->id == "Play next");
  added.id = "Queue tail";
  assert(queue.Add(added, false) && queue.At(queue.Size() - 1)->id == "Queue tail");
  added.id.clear();
  assert(!queue.Add(added, false));
  songs.clear();
  queue.Load(songs, 0, false, 1);
  assert(queue.Empty() && !queue.Current() && queue.Next(true) == -1);
  std::cout << "Production queue passed: duplicate positions, repeat, shuffle, history, Play Next, append and empty queue.\n";
}
