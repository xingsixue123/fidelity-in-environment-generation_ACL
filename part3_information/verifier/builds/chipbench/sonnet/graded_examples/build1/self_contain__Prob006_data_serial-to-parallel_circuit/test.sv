`timescale 1ns/1ps
`default_nettype wire
module tb;
  // clock: period 10 ns, posedge at t = 5, 15, 25, ...
  reg clk = 0;
  always #5 clk = ~clk;

  // DUT inputs (stimulus only)
  reg rst_n, valid_a, data_a;
  wire       ready_a_r, valid_b_r;  wire [5:0] data_b_r;
  wire       ready_a_d, valid_b_d;  wire [5:0] data_b_d;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a),
                   .ready_a(ready_a_r), .valid_b(valid_b_r), .data_b(data_b_r));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a),
                   .ready_a(ready_a_d), .valid_b(valid_b_d), .data_b(data_b_d));

  // comparison: X/Z bits of the REF are don't-care, X/Z in the DUT where ref is known is a mismatch
  localparam NB = 8;                       // width of the compared vector {ready_a, valid_b, data_b}
  function automatic bit mism(input [NB-1:0] r, input [NB-1:0] d);
    mism = 0;
    if (r !== d) begin
      if ((^r) !== 1'bx) mism = 1;   // ref fully known and vectors differ: mismatch (no per-bit scan needed)
      else                           // ref has X/Z bits: those are don't-care, scan the others
        for (int i = 0; i < NB; i++)
        if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) mism = 1;
    end
  endfunction

  integer errors = 0, samples = 0;
  reg chk_en = 0;
  task automatic compare;
    if (chk_en) begin
      samples++;
      if (mism({ready_a_r, valid_b_r, data_b_r}, {ready_a_d, valid_b_d, data_b_d})) begin
        errors++;
        if (errors <= 10)
          $display("MISMATCH t=%0t rst_n=%b va=%b da=%b | ref ready_a=%b valid_b=%b data_b=%b | dut ready_a=%b valid_b=%b data_b=%b",
                   $time, rst_n, valid_a, data_a, ready_a_r, valid_b_r, data_b_r, ready_a_d, valid_b_d, data_b_d);
      end
    end
  endtask
  // sample 4x per cycle: posedge+1, +3, negedge+1 (=+6), +9. Inputs change at +2, async-reset events at +4 / +7.
  always @(posedge clk) begin #1 compare; #2 compare; end
  always @(negedge clk) begin #1 compare; #3 compare; end

  // ---------------- stimulus helpers ----------------
  // One clock cycle: inputs change at posedge+2.  mode: extra in-cycle reset activity
  //   0 none | 1 glitch low +4..+7 (between edges) | 2 assert at +4 (stays low) | 3 assert at +7 (stays low)
  //   4 release at +4 | 5 release at +7
  task automatic stepm(input r, input v, input d, input integer mode);
    begin
      @(posedge clk); #2;
      rst_n = r; valid_a = v; data_a = d;
      case (mode)
        1: begin #2 rst_n = 0; #3 rst_n = 1; end
        2: begin #2 rst_n = 0; end
        3: begin #5 rst_n = 0; end
        4: begin #2 rst_n = 1; end
        5: begin #5 rst_n = 1; end
        default: ;
      endcase
    end
  endtask
  task automatic step(input r, input v, input d);
    stepm(r, v, d, 0);
  endtask
  task automatic rstep(input integer pv);               // normal cycle, random data, valid with pv %
    step(1, ($urandom % 100) < pv, $urandom);
  endtask

  // one reset event.  entry: 0 low from +2 | 1 low from +4 | 2 low from +7 | 3 glitch inside one cycle (no posedge sees it)
  //   hold: number of clock edges that see rst_n low (entry 0..2)   exitm: 0 release at next +2, 1 release at +4, 2 release at +7
  //   pv: probability of valid_a during the reset cycles (inputs must be ignored)
  task automatic rst_event(input integer entry, input integer hold, input integer exitm, input integer pv);
    integer i;
    begin
      if (entry == 3) stepm(1, ($urandom % 100) < pv, $urandom, 1);
      else begin
        stepm(entry == 0 ? 1'b0 : 1'b1, ($urandom % 100) < pv, $urandom, entry == 0 ? 0 : (entry == 1 ? 2 : 3));
        for (i = 1; i < hold; i++) step(0, ($urandom % 100) < pv, $urandom);
        if (exitm == 1)      stepm(0, ($urandom % 100) < pv, $urandom, 4);
        else if (exitm == 2) stepm(0, ($urandom % 100) < pv, $urandom, 5);
      end
    end
  endtask

  task automatic send_word(input [5:0] w, input integer pv);   // 6 bits LSB first, idle gaps with prob (100-pv)%
    integer i;
    begin
      for (i = 0; i < 6; i++) begin
        while (($urandom % 100) >= pv) step(1, 0, $urandom);
        step(1, 1, w[i]);
      end
    end
  endtask

  integer k, e, h, x, a, j, n, ph;
  integer pvs [0:7];
  integer prs [0:7];

  initial begin
    rst_n = 0; valid_a = 1; data_a = 1;
    pvs[0] = 100; pvs[1] = 90; pvs[2] = 50; pvs[3] = 20; pvs[4] = 100; pvs[5] = 75; pvs[6] = 5;  pvs[7] = 60;
    prs[0] = 0;   prs[1] = 5;  prs[2] = 10; prs[3] = 20; prs[4] = 40;  prs[5] = 0;  prs[6] = 30; prs[7] = 100;
    // initial reset (inputs active while in reset)
    step(0, 1, 1); step(0, 1, 0); step(0, 1, 1);
    chk_en = 1;
    step(0, 1, 1);
    // release with valid_a low in the first cycle, then the exhaustive set of 64 words back to back
    step(1, 0, 1);
    for (j = 0; j < 64; j++) send_word(j[5:0], 100);
    // all 64 words again with 50% idle gaps (garbage on data_a while valid_a is low)
    for (j = 0; j < 64; j++) send_word(63 - j, 50);
    // very sparse input: 25 idle cycles between bits
    for (j = 0; j < 3; j++) begin
      for (n = 0; n < 6; n++) begin repeat (25) step(1, 0, $urandom); step(1, 1, (j + n) & 1); end
    end
    // single-bit words, all-ones, all-zeros, alternating
    for (j = 0; j < 6; j++) send_word(6'd1 << j, 100);
    send_word(6'h3f, 100); send_word(6'h00, 100); send_word(6'h2a, 100); send_word(6'h15, 100); send_word(6'h3e, 100); send_word(6'h01, 100);
    // valid_a held high with data_a held low / high across many words
    repeat (20) step(1, 1, 0);
    repeat (20) step(1, 1, 1);
    // ---- reset in the middle of a word, every position (0..5 bits received, 6 = word just completed, valid_b high) ----
    for (k = 0; k <= 6; k++)
      for (e = 0; e < 4; e++)
        for (h = 1; h <= 2; h++)
          for (x = 0; x < 3; x++)
            for (a = 0; a < 2; a++) begin
              for (j = 0; j < k; j++) step(1, 1, $urandom);
              rst_event(e, h, x, 70);
              step(1, a, 1'b1);             // first edge after release: ready_a is still 0 -> this bit must be dropped
              for (j = 0; j < 8; j++) step(1, 1, $urandom);
              repeat (a) step(1, 0, 0);
            end
    // reset held for a long time with valid_a active
    for (j = 0; j < 3; j++) begin
      for (n = 0; n < 3; n++) step(1, 1, $urandom);
      repeat (7) step(0, 1, $urandom);
      for (n = 0; n < 14; n++) step(1, 1, $urandom);
    end
    // ---- random phases ----
    for (ph = 0; ph < 8; ph++) begin
      for (n = 0; n < 1400; n++) begin
        if (($urandom % 1000) < prs[ph]) rst_event($urandom % 4, 1 + $urandom % 3, $urandom % 3, pvs[ph]);
        else rstep(pvs[ph]);
      end
    end
    for (n = 0; n < 1200; n++) begin   // data biased to long runs of equal bits
      if (($urandom % 1000) < 8) rst_event($urandom % 4, 1 + $urandom % 2, $urandom % 3, 80);
      else step(1, ($urandom % 100) < 85, (n / 7) & 1);
    end
    repeat (3) step(1, 0, 0);
    @(posedge clk); #9;
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  // watchdog (stimulus never waits on the DUT, so this must never fire)
  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule
