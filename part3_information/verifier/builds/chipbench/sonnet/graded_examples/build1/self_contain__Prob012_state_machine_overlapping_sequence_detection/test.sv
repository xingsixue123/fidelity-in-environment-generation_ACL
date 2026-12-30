`timescale 1ns/1ps
`default_nettype wire
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg  rst;      // active low
  reg  data;
  wire flag_ref, flag_dut;

  RefModule u_ref (.clk(clk), .rst(rst), .data(data), .flag(flag_ref));
  TopModule u_dut (.clk(clk), .rst(rst), .data(data), .flag(flag_dut));

  localparam [3:0] PAT = 4'b1011;

  integer errors = 0, samples = 0, hits = 0;
  reg chk_en = 0;
  reg blank  = 0;   // rst re-asserted between clock edges: the prompt does not say sync/async -> do not compare until the next edge
  task automatic compare;
    if (chk_en && !blank) begin
      samples++;
      if (flag_ref !== 1'bx && flag_ref !== 1'bz && flag_ref !== flag_dut) begin
        errors++;
        if (errors <= 10) $display("MISMATCH t=%0t rst=%b data=%b flag ref=%b dut=%b", $time, rst, data, flag_ref, flag_dut);
      end
    end
  endtask
  // 4 sample points per cycle: posedge+1, +3, negedge+1 (+6), +9
  always @(posedge clk) begin blank = 0; #1 compare; #2 compare; end
  always @(negedge clk) begin #1 compare; #3 compare; end
  always @(posedge clk) if (chk_en && flag_ref === 1'b1) hits++;

  // ---------------- stimulus helpers: inputs change at posedge+2 ----------------
  reg prev_rst = 0;
  task automatic step(input r, input d);
    begin
      @(posedge clk); #2;
      if (prev_rst && !r) blank = 1;
      prev_rst = r;
      rst = r; data = d;
    end
  endtask
  task automatic bits(input [63:0] v, input integer n);   // n bits, MSB (v[n-1]) first, reset inactive
    integer i;
    for (i = n - 1; i >= 0; i = i - 1) step(1, v[i]);
  endtask
  task automatic rstc(input integer n);
    repeat (n) step(0, $urandom);
  endtask
  task automatic rnd(input integer n, input integer p1);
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

  task automatic token;
    reg [15:0] w;
    integer r, i, k;
    begin
      r = $urandom % 28;
      case (r)
        0, 1, 2, 3, 4: bits(PAT, 4);                                       // clean occurrence
        5, 6: bits(8'b10110111, 8);                                        // the documented example: detected twice
        7, 8: begin bits(PAT, 4); bits(3'b011, 3); if ($urandom % 2) bits(3'b011, 3); end   // chain of overlapping occurrences
        9: begin bits(PAT, 4); bits(PAT, 4); end                           // back to back
        10: begin bits(PAT, 4); bits(2'b01, 2); bits(PAT, 4); end
        11, 12: begin i = $urandom % 4; w = PAT; w[i] = ~w[i]; bits(w, 4); end   // one wrong bit
        13: begin bits(4'b1010, 4); bits(PAT, 4); end                      // "1010" then pattern
        14: begin bits(4'b1001, 4); bits(4'b0011, 4); bits(4'b0111, 4); end
        15: begin k = $urandom % 5; bits(PAT >> (4 - k), k); rstc(1 + $urandom % 3); bits(PAT, 4 - k); end   // reset inside a pattern
        16: begin bits(PAT, 4); rstc(1 + $urandom % 2); end                // reset when the FSM is in the accept state
        17: begin bits(PAT, 4); step(1, $urandom); rstc(1 + $urandom % 2); end   // reset while flag is high
        18: begin bits(PAT, 3); step(0, 1); bits(PAT, 4); end              // the completing bit is presented during reset
        19: rstc(1 + $urandom % 6);
        20: rnd(1 + $urandom % 16, 50);
        21: rnd(1 + $urandom % 16, 70);
        22: rnd(1 + $urandom % 16, 30);
        23: begin bits(PAT, 4); step(1, 1); bits(PAT, 4); end
        24: begin bits(PAT, 4); step(1, 0); bits(4'b1110, 4); end
        25: begin bits(5'b10101, 5); bits(5'b10111, 5); end
        26: begin i = $urandom % 5; bits(PAT >> (4 - i), i); step(1, $urandom % 2); bits(PAT, 4 - i); end   // inserted bit
        default: begin rnd(2, 0); bits(PAT, 4); rnd(2, 100); end
      endcase
    end
  endtask

  integer ii, jj, kk;
  initial begin
    rst = 0; data = 0;
    rstc(3);
    chk_en = 1;
    // ---- directed ----
    rnd(8, 0); bits(PAT, 4); rnd(8, 0);
    rnd(8, 100); bits(PAT, 4); rnd(8, 100);
    bits(8'b10110111, 8); rnd(6, 0);
    bits(PAT, 4); bits(PAT, 4); bits(PAT, 4); rnd(6, 50);
    bits(3'b101, 3); bits(3'b101, 3); bits(PAT, 4); rnd(6, 50);
    bits(PAT, 4); bits(3'b011, 3); bits(3'b011, 3); bits(3'b011, 3); rnd(6, 50);       // 1011011011: three overlapping occurrences
    bits(PAT, 4); bits(2'b01, 2); bits(PAT, 4); rnd(4, 50);                           // "10110" keeps "10"
    // all 16 four-bit values and all 32 five-bit values
    for (ii = 0; ii < 16; ii = ii + 1) begin bits(ii[3:0], 4); rnd(1, 0); end
    for (ii = 0; ii < 32; ii = ii + 1) begin bits(ii[4:0], 5); end
    // every single-bit error, and extra / missing bit
    for (ii = 0; ii < 4; ii = ii + 1) begin rnd(4, 50); bits(PAT ^ (4'b1 << ii), 4); rnd(4, 50); end
    for (ii = 0; ii <= 4; ii = ii + 1)
      for (jj = 0; jj < 2; jj = jj + 1) begin rnd(3, 50); bits(PAT >> (4 - ii), ii); step(1, jj); bits(PAT, 4 - ii); rnd(4, 50); end
    // reset in the middle of a pattern: every split point, 1..3 cycles
    for (ii = 0; ii <= 4; ii = ii + 1)
      for (jj = 1; jj <= 3; jj = jj + 1) begin
        rnd(3, 50); bits(PAT >> (4 - ii), ii); rstc(jj); bits(PAT, 4 - ii); rnd(6, 50);
      end
    // reset while the FSM is in the accept state / while flag is high / right after (all offsets)
    for (ii = 0; ii < 5; ii = ii + 1) begin
      rnd(3, 50); bits(PAT, 4); for (jj = 0; jj < ii; jj = jj + 1) step(1, $urandom); rstc(1); bits(PAT, 4); rnd(6, 50);
      rnd(3, 50); bits(PAT, 4); for (jj = 0; jj < ii; jj = jj + 1) step(1, $urandom); rstc(2); rnd(6, 50);
    end
    // reset with the stream continuing as if nothing happened (state must be cleared)
    for (ii = 1; ii < 4; ii = ii + 1) begin bits(PAT >> (4 - ii), ii); rstc(1); bits(PAT, 4 - ii); bits(PAT, 4); end
    rstc(7); rnd(10, 50);
    // ---- every n-bit window ----
    build_db(6);  play_db(6);  rstc(1); play_db(6);
    build_db(10); play_db(10); rstc(2);
    build_db(12); play_db(12);
    // ---- constrained random ----
    for (kk = 0; kk < 6000; kk = kk + 1) token;
    for (kk = 0; kk < 3000; kk = kk + 1) step(($urandom % 30) != 0, ($urandom % 100) < 50);
    rnd(20, 50);
    @(posedge clk); #9;
    $finish;
  end

  final begin
    $display("info: ref flag cycles = %0d", hits);
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule
