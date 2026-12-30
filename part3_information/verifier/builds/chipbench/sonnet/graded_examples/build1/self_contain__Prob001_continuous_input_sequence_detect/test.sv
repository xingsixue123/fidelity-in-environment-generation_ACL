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

  localparam [7:0] PAT = 8'b0111_0001;

  integer errors = 0, samples = 0, hits = 0;
  reg chk_en = 0;
  reg blank  = 0;   // set when rst_n is re-asserted between clock edges: the prompt does not say sync/async, so do not compare until the next edge
  task automatic compare;
    if (chk_en && !blank) begin
      samples++;
      if (match_ref !== 1'bx && match_ref !== 1'bz && match_ref !== match_dut) begin
        errors++;
        if (errors <= 10) $display("MISMATCH t=%0t rst_n=%b a=%b match ref=%b dut=%b", $time, rst_n, a, match_ref, match_dut);
      end
    end
  endtask
  // 4 sample points per cycle: posedge+1, +3, negedge+1 (+6), +9
  always @(posedge clk) begin blank = 0; #1 compare; #2 compare; end
  always @(negedge clk) begin #1 compare; #3 compare; end
  always @(posedge clk) if (chk_en && match_ref === 1'b1) hits++;

  // ---------------- stimulus helpers: inputs change at posedge+2 ----------------
  reg prev_rst = 0;
  task automatic step(input r_n, input d);
    begin
      @(posedge clk); #2;
      if (prev_rst && !r_n) blank = 1;
      prev_rst = r_n;
      rst_n = r_n; a = d;
    end
  endtask
  task automatic bits(input [63:0] v, input integer n);   // send n bits, MSB (v[n-1]) first, reset inactive
    integer i;
    for (i = n - 1; i >= 0; i = i - 1) step(1, v[i]);
  endtask
  task automatic rst(input integer n);                    // n cycles of reset, random data
    repeat (n) step(0, $urandom);
  endtask
  task automatic rnd(input integer n, input integer p1);  // n random bits, P(1) = p1 %
    repeat (n) step(1, ($urandom % 100) < p1);
  endtask

  // de Bruijn (prefer-one) linear sequence: every n-bit window occurs exactly once
  reg db   [0:4200];
  reg seen [0:4095];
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

  // one randomly chosen "interesting" token
  task automatic token;
    reg [15:0] w;
    integer r, i, j, k;
    begin
      r = $urandom % 24;
      case (r)
        0, 1, 2, 3, 4, 5: bits(PAT, 8);                               // clean occurrence
        6, 7: begin i = $urandom % 8; w = PAT; w[i] = ~w[i]; bits(w, 8); end        // 1 bit wrong
        8: begin i = $urandom % 8; j = $urandom % 8; w = PAT; w[i] = ~w[i]; w[j] = ~w[j]; bits(w, 8); end
        9, 10: begin bits(PAT, 8); bits(6'b110001, 6); if ($urandom % 2) bits(6'b110001, 6); end   // overlapping occurrences (share 2 bits)
        11: begin k = $urandom % 8; bits(PAT >> (8 - k), k); rst(1 + $urandom % 3); bits(PAT, 8 - k); end  // reset inside a pattern
        12: begin k = 1 + $urandom % 7; bits(PAT >> (8 - k), k); rst(1); bits(PAT >> 0, 8); end
        13: begin bits(PAT, 8); rst(1 + $urandom % 2); end                                  // reset right as match would rise
        14: begin bits(PAT, 8); step(1, $urandom); rst(1 + $urandom % 2); end               // reset while match is high
        15: begin i = $urandom % 9; bits(PAT >> (8 - i), i); step(1, $urandom); bits(PAT, 8 - i); end   // pattern with an inserted bit
        16: begin i = 1 + $urandom % 7; bits(PAT >> (8 - i), i); bits(PAT, 8 - i); end      // pattern with a deleted bit (shifted copy)
        17: rst(1 + $urandom % 12);
        18: rnd(1 + $urandom % 16, 50);
        19: rnd(1 + $urandom % 16, 75);
        20: rnd(1 + $urandom % 16, 25);
        21: rnd(1 + $urandom % 10, 85);
        22: rnd(1 + $urandom % 10, 15);
        default: begin bits(PAT, 8); bits(PAT, 8); end                                      // back to back
      endcase
    end
  endtask

  integer ii, jj, kk;
  initial begin
    rst_n = 0; a = 0;
    rst(3);
    chk_en = 1;
    // ---- directed: clean occurrence in zeros / ones, back-to-back, overlapped ----
    rnd(12, 0);  bits(PAT, 8); rnd(12, 0);
    rnd(12, 100); bits(PAT, 8); rnd(12, 100);
    bits(PAT, 8); bits(PAT, 8); bits(PAT, 8); rnd(10, 50);
    bits(PAT, 8); bits(6'b110001, 6); bits(6'b110001, 6); bits(6'b110001, 6); rnd(10, 50);   // chain of overlapping occurrences
    // ---- single and double bit errors, bit insertions / deletions ----
    for (ii = 0; ii < 8; ii = ii + 1) begin
      rnd(9, 50); bits(PAT ^ (8'h1 << ii), 8); rnd(9, 50);
    end
    for (ii = 0; ii < 8; ii = ii + 1)
      for (jj = ii + 1; jj < 8; jj = jj + 1) begin
        bits(PAT ^ (8'h1 << ii) ^ (8'h1 << jj), 8); rnd(2, 50);
      end
    for (ii = 0; ii <= 8; ii = ii + 1)
      for (jj = 0; jj < 2; jj = jj + 1) begin     // insert one extra bit (0/1) after ii bits of the pattern
        rnd(8, 50); bits(PAT >> (8 - ii), ii); step(1, jj); bits(PAT, 8 - ii); rnd(8, 50);
      end
    for (ii = 1; ii < 8; ii = ii + 1) begin       // pattern with one bit removed
      rnd(8, 50); bits(PAT >> (8 - ii), ii); bits(PAT, 8 - ii); rnd(9, 50);
    end
    // ---- reset in the middle of a pattern (every split point, 1..3 reset cycles) ----
    for (ii = 0; ii <= 8; ii = ii + 1)
      for (jj = 1; jj <= 3; jj = jj + 1) begin
        rnd(3, 50); bits(PAT >> (8 - ii), ii); rst(jj); bits(PAT, 8 - ii); rnd(10, 50);
      end
    // after reset a_tem is 0 (zero fill is part of the shift register): 7 bits of the pattern complete it
    for (ii = 1; ii <= 3; ii = ii + 1) begin
      rnd(5, 50); rst(ii); bits(7'b1110001, 7); rnd(10, 50);
    end
    // reset exactly when a match is about to be produced / is being produced
    for (ii = 0; ii < 4; ii = ii + 1) begin
      rnd(4, 50); bits(PAT, 8); for (jj = 0; jj < ii; jj = jj + 1) step(1, $urandom); rst(1); rnd(12, 60);
    end
    rst(7); rnd(20, 50);
    // ---- every n-bit window: de Bruijn sequences ----
    build_db(8);  play_db(8);  rst(1); play_db(8);
    build_db(10); play_db(10); rst(2);
    build_db(12); play_db(12);
    // ---- constrained random: dense in occurrences, near misses, overlaps and resets ----
    for (kk = 0; kk < 2200; kk = kk + 1) token;
    // random background with sparse resets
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
