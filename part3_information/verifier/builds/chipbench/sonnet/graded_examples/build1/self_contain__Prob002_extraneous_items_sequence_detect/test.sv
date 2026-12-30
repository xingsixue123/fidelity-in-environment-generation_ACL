`timescale 1ns/1ps
`default_nettype wire
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg  rst_n;
  reg  a;
  wire match_ref, match_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .a(a), .match(match_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .a(a), .match(match_dut));

  integer errors = 0, samples = 0, hits = 0;
  reg chk_en = 0;
  task automatic compare;
    if (chk_en) begin
      samples++;
      if (match_ref !== 1'bx && match_ref !== 1'bz && match_ref !== match_dut) begin
        errors++;
        if (errors <= 10) $display("MISMATCH t=%0t rst_n=%b a=%b match ref=%b dut=%b", $time, rst_n, a, match_ref, match_dut);
      end
    end
  endtask
  // 4 sample points per cycle: posedge+1, +3, negedge+1 (+6), +9  (the reset is ASYNCHRONOUS per the prompt, so reset events are also sampled right after they happen)
  always @(posedge clk) begin #1 compare; #2 compare; end
  always @(negedge clk) begin #1 compare; #3 compare; end
  always @(posedge clk) if (chk_en && match_ref === 1'b1) hits++;

  // ---------------- stimulus helpers: inputs change at posedge+2 ----------------
  task automatic step(input r_n, input d);
    begin
      @(posedge clk); #2;
      rst_n = r_n; a = d;
    end
  endtask
  task automatic bits(input [63:0] v, input integer n);   // n bits, MSB (v[n-1]) first, reset inactive
    integer i;
    for (i = n - 1; i >= 0; i = i - 1) step(1, v[i]);
  endtask
  task automatic rst(input integer n);                    // n cycles of reset (asserted at posedge+2)
    repeat (n) step(0, $urandom);
  endtask
  task automatic rst_late(input integer n);              // reset asserted late in the cycle (posedge+7), held n cycles
    begin
      @(posedge clk); #2; a = $urandom;
      #5 rst_n = 0; #1 compare;
      repeat (n - 1) step(0, $urandom);
    end
  endtask
  task automatic glitch;                                  // reset pulse entirely between two clock edges (async reset must still clear the state)
    begin
      @(posedge clk); #2; a = $urandom; rst_n = 0;
      #1 compare; #4 rst_n = 1; #1 compare;
    end
  endtask
  task automatic rnd(input integer n, input integer p1);  // n random bits, P(1) = p1 %
    repeat (n) step(1, ($urandom % 100) < p1);
  endtask
  task automatic pat(input [2:0] mid);                    // 011 mid 110
    bits({3'b011, mid, 3'b110}, 9);
  endtask

  // de Bruijn (prefer-one) linear sequence: every n-bit window occurs exactly once
  reg db   [0:16500];
  reg seen [0:16383];
  task automatic build_db(input integer n);
    integer i, w, w1;
    begin
      for (i = 0; i < (1 << n); i = i + 1) seen[i] = 0;
      for (i = 0; i < n; i = i + 1) db[i] = 0;
      w = 0; seen[0] = 1;
      for (i = n; i < (1 << n) + n - 1; i = i + 1) begin
        w1 = ((w << 1) | 1) & ((1 << n) - 1);
        if (!seen[w1]) begin db[i] = 1; w = w1; end
        else begin db[i] = 0; w = (w << 1) & ((1 << n) - 1); end
        seen[w] = 1;
      end
    end
  endtask
  task automatic play_db(input integer n);
    integer i;
    for (i = 0; i < (1 << n) + n - 1; i = i + 1) step(1, db[i]);
  endtask

  task automatic token;
    reg [15:0] w;
    reg [2:0] m, m2;
    integer r, i, j, k;
    begin
      r = $urandom % 32; m = $urandom; m2 = $urandom;
      case (r)
        0, 1, 2, 3, 4, 5, 6: pat(m);                                         // clean occurrence
        7, 8: begin i = $urandom % 9; w = {3'b011, m, 3'b110}; w[i] = ~w[i]; bits(w, 9); end   // one bit wrong (middle bits too)
        9: begin i = $urandom % 9; j = $urandom % 9; w = {3'b011, m, 3'b110}; w[i] = ~w[i]; w[j] = ~w[j]; bits(w, 9); end
        10, 11: begin pat(m); bits({2'b11, m2, 3'b110}, 8); end    // overlap: last 0 is the first 0 of the next pattern
        12: begin bits(6'b011_011, 6); bits(6'b110_110, 6); end              // shift-3 overlap
        13: begin pat(3'b011); bits(3'b110, 3); end                          // middle 011 -> next pattern starts 3 later
        14: begin bits({3'b011, m}, 6); bits(m2, 3); end         // front half only
        15: begin bits(m2, 3); bits({m, 3'b110}, 6); end         // back half only
        16: begin k = $urandom % 10; bits({3'b011, m, 3'b110} >> (9 - k), k); rst(1 + $urandom % 3); bits({3'b011, m, 3'b110}, 9 - k); end  // reset inside a pattern
        17: begin pat(m); rst(1 + $urandom % 2); end                         // reset as match is about to rise
        18: begin pat(m); step(1, $urandom); rst(1 + $urandom % 2); end      // reset while match is high (asserted at +2)
        19: begin pat(m); step(1, $urandom); rst_late(1 + $urandom % 2); end // ... asserted at +7
        20: begin pat(m); step(1, $urandom); glitch; end                     // reset glitch between edges while match is high
        21: begin k = $urandom % 10; bits({3'b011, m, 3'b110} >> (9 - k), k); glitch; bits({3'b011, m, 3'b110}, 9 - k); end
        22: begin pat(m); glitch; rnd(2, 50); end
        23: rst(1 + $urandom % 12);
        24: rnd(1 + $urandom % 16, 50);
        25: rnd(1 + $urandom % 16, 70);
        26: rnd(1 + $urandom % 16, 30);
        27: begin rst(1); bits({2'b11, m, 3'b110}, 8); end                   // reset zero acts as the leading 0 of the pattern
        28: begin i = $urandom % 9; bits({3'b011, m, 3'b110} >> (9 - i), i); step(1, $urandom % 2); bits({3'b011, m, 3'b110}, 9 - i); end  // inserted bit
        29: begin pat(m); pat($urandom); end
        30: begin pat(m); rnd(1, 50); pat($urandom); end
        default: begin rnd(3, 0); pat(m); rnd(3, 100); end
      endcase
    end
  endtask

  integer ii, jj, kk;
  reg [8:0] pv;
  initial begin
    rst_n = 0; a = 0;
    rst(3);
    chk_en = 1;
    // ---- directed: all 8 middles in zeros / ones context, back to back ----
    for (ii = 0; ii < 8; ii = ii + 1) begin rnd(10, 0); pat(ii[2:0]); rnd(10, 0); end
    for (ii = 0; ii < 8; ii = ii + 1) begin rnd(10, 100); pat(ii[2:0]); rnd(10, 100); end
    for (ii = 0; ii < 8; ii = ii + 1) begin pat(ii[2:0]); pat(7 - ii[2:0]); end
    // overlapping chains
    pat(3'b101); bits(8'b11_010_110, 8); bits(8'b11_001_110, 8); rnd(10, 50);
    bits(12'b011_011_110_110, 12); rnd(10, 50);
    bits(15'b011_011_011_110_110, 15); rnd(10, 50);
    // ---- every single / double bit error, every position ----
    for (ii = 0; ii < 9; ii = ii + 1)
      for (jj = 0; jj < 8; jj = jj + 1) begin
        pv = {3'b011, jj[2:0], 3'b110} ^ (9'h1 << ii);
        rnd(9, 50); bits(pv, 9); rnd(9, 50);
      end
    for (ii = 0; ii < 9; ii = ii + 1)
      for (jj = ii + 1; jj < 9; jj = jj + 1) begin
        pv = {3'b011, 3'b101, 3'b110} ^ (9'h1 << ii) ^ (9'h1 << jj);
        rnd(3, 50); bits(pv, 9); rnd(3, 50);
      end
    // 8-bit and 10-bit "almost patterns"
    for (ii = 0; ii < 4; ii = ii + 1) begin
      rnd(9, 50); bits({3'b011, 2'b01 + ii[1:0], 3'b110}, 8); rnd(9, 50);
      rnd(9, 50); bits({3'b011, 4'b0110 + ii[1:0], 3'b110}, 10); rnd(9, 50);
    end
    // ---- reset in the middle of a pattern: every split, 1..3 cycles, normal / late / glitch ----
    for (ii = 0; ii <= 9; ii = ii + 1)
      for (jj = 0; jj < 5; jj = jj + 1) begin
        rnd(3, 50); bits(9'b011_101_110 >> (9 - ii), ii);
        case (jj)
          0: rst(1);
          1: rst(2);
          2: rst(3);
          3: rst_late(1);
          default: glitch;
        endcase
        bits(9'b011_101_110, 9 - ii); rnd(10, 50);
      end
    // after reset a_tem is 0, so the reset zero is the leading 0 of a pattern given by 8 bits
    for (ii = 0; ii < 8; ii = ii + 1) begin rnd(5, 50); rst(1 + ii % 3); bits({2'b11, ii[2:0], 3'b110}, 8); rnd(10, 50); end
    // reset while match is high / just before / just after (all three timings)
    for (ii = 0; ii < 4; ii = ii + 1)
      for (jj = 0; jj < 4; jj = jj + 1) begin
        rnd(4, 50); pat(3'b010); for (kk = 0; kk < ii; kk = kk + 1) step(1, $urandom);
        case (jj) 0: rst(1); 1: rst_late(1); 2: glitch; default: rst(3); endcase
        rnd(12, 60);
      end
    rst(7); rnd(20, 50);
    // ---- every n-bit window ----
    build_db(9);  play_db(9);  rst(1); play_db(9);
    build_db(12); play_db(12); rst(2);
    build_db(14); play_db(14);
    // ---- constrained random: dense in occurrences, near misses, overlaps and resets ----
    for (kk = 0; kk < 4000; kk = kk + 1) token;
    for (kk = 0; kk < 3000; kk = kk + 1) step(($urandom % 40) != 0, ($urandom % 100) < 55);
    rnd(20, 50);
    @(posedge clk); #9;
    $finish;
  end

  final begin
    $display("info: ref match cycles = %0d", hits);
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule
