`timescale 1ns/1ps
`default_nettype wire
module tb;
  // clock: period 10 ns, posedge at t = 5, 15, 25, ...
  reg clk = 0;
  always #5 clk = ~clk;

  reg        rst_n, valid_a, ready_b;
  reg  [7:0] data_in;
  wire       ready_a_r, valid_b_r;  wire [9:0] data_out_r;
  wire       ready_a_d, valid_b_d;  wire [9:0] data_out_d;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b),
                   .ready_a(ready_a_r), .valid_b(valid_b_r), .data_out(data_out_r));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b),
                   .ready_a(ready_a_d), .valid_b(valid_b_d), .data_out(data_out_d));

  localparam NB = 12;                      // width of the compared vector {ready_a, valid_b, data_out}
  function automatic bit mism(input [NB-1:0] r, input [NB-1:0] d);
    mism = 0;
    if (r !== d) begin
      if ((^r) !== 1'bx) mism = 1;   // ref fully known and vectors differ: mismatch (no per-bit scan needed)
      else                           // ref has X/Z bits: those are don't-care, scan the others
        for (int i = 0; i < NB; i++)
        if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) mism = 1;
    end
  endfunction

  // The prompt does not say reset is sync or async and does not give data_out a reset value:
  //  * blank: no comparison from any rst_n change until the next posedge+0.5 (a synchronous-reset design reacts at the edge)
  //  * dv:    data_out is only compared once an input has been accepted since the last reset
  reg blank = 1, dv = 0;
  always @(rst_n) blank = 1;
  always @(posedge clk) begin #0.5 blank = 0; end
  always @(posedge clk) begin
    if (!rst_n) dv <= 1'b0;
    else if (valid_a && ready_a_r) dv <= 1'b1;
  end

  integer errors = 0, samples = 0;
  reg chk_en = 0;
  wire [9:0] dut_do_eff = dv ? data_out_d : data_out_r;
  task automatic compare;
    if (chk_en && !blank) begin
      samples++;
      if (mism({ready_a_r, valid_b_r, data_out_r}, {ready_a_d, valid_b_d, dut_do_eff})) begin
        errors++;
        if (errors <= 10)
          $display("MISMATCH t=%0t rst_n=%b va=%b d=%0d rb=%b | ref ready_a=%b valid_b=%b out=%0d | dut ready_a=%b valid_b=%b out=%0d",
                   $time, rst_n, valid_a, data_in, ready_b, ready_a_r, valid_b_r, data_out_r, ready_a_d, valid_b_d, data_out_d);
      end
    end
  endtask
  // sample 4x per cycle: posedge+1, +3, negedge+1 (=+6), +9. Inputs change at +2, reset events at +4 / +7.
  always @(posedge clk) begin #1 compare; #2 compare; end
  always @(negedge clk) begin #1 compare; #3 compare; end

  // ---------------- stimulus helpers ----------------
  integer dctr = 0;
  function automatic [7:0] gd(input integer m);   // data patterns (sum of 4 can reach 1020)
    begin
      dctr = dctr + 1;
      case (m)
        0: gd = $urandom;
        1: gd = 8'hff;
        2: gd = 8'h00;
        3: gd = (dctr & 1) ? 8'hff : 8'h00;
        4: gd = (dctr & 1) ? 8'h80 : 8'h7f;
        5: gd = $urandom % 4;
        6: gd = 8'hfe + (dctr & 1);
        default: gd = $urandom | 8'h80;
      endcase
    end
  endfunction

  // One cycle: all inputs change at posedge+2.  mode (in-cycle reset activity):
  //   0 none | 2 assert at +4 (stays low) | 3 assert at +7 (stays low) | 4 release at +4 | 5 release at +7
  task automatic stepm(input r, input v, input [7:0] d, input rb, input integer mode);
    begin
      @(posedge clk); #2;
      rst_n = r; valid_a = v; data_in = d; ready_b = rb;
      case (mode)
        2: begin #2 rst_n = 0; end
        3: begin #5 rst_n = 0; end
        4: begin #2 rst_n = 1; end
        5: begin #5 rst_n = 1; end
        default: ;
      endcase
    end
  endtask
  task automatic step(input r, input v, input [7:0] d, input rb);
    stepm(r, v, d, rb, 0);
  endtask
  task automatic rstep(input integer pv, input integer pr, input integer dm);
    step(1, ($urandom % 100) < pv, gd(dm), ($urandom % 100) < pr);
  endtask

  // Reset event that always spans at least one rising edge (so sync and async reset styles end in the same state).
  //   entry: 0 low from +2 | 1 low from +4 | 2 low from +7     hold: number of edges that see rst_n low (>= 1)
  //   exitm: 0 release at next +2 | 1 release at +4 of one more cycle | 2 release at +7 of one more cycle
  task automatic rst_event(input integer entry, input integer hold, input integer exitm, input integer pv, input integer pr);
    integer i;
    begin
      stepm(entry == 0 ? 1'b0 : 1'b1, ($urandom % 100) < pv, gd(0), ($urandom % 100) < pr, entry == 0 ? 0 : entry + 1);
      for (i = 1; i < hold; i++) step(0, ($urandom % 100) < pv, gd(0), ($urandom % 100) < pr);
      if (exitm == 1)      stepm(0, ($urandom % 100) < pv, gd(0), ($urandom % 100) < pr, 4);
      else if (exitm == 2) stepm(0, ($urandom % 100) < pv, gd(0), ($urandom % 100) < pr, 5);
    end
  endtask

  integer k, e, h, x, rbd, j, n, ph, pvi, pri, dm;
  integer pvl [0:4];
  integer prl [0:5];

  initial begin
    rst_n = 0; valid_a = 1; data_in = 8'hff; ready_b = 1;
    pvl[0] = 100; pvl[1] = 75; pvl[2] = 50; pvl[3] = 25; pvl[4] = 10;
    prl[0] = 100; prl[1] = 75; prl[2] = 50; prl[3] = 25; prl[4] = 5; prl[5] = 0;
    step(0, 1, 8'hff, 1); step(0, 1, 8'h55, 0); step(0, 0, 8'h01, 1);
    chk_en = 1;
    step(0, 1, 8'hff, 0);
    step(1, 0, 8'h00, 1);

    // ---- full speed (valid_a = ready_b = 1 always): all-ones, zeros, alternating, ramp, random sums ----
    for (dm = 0; dm < 8; dm++) repeat (24) step(1, 1, gd(dm), 1);
    for (j = 0; j < 16; j++) step(1, 1, 8'd1 + j * 3, 1);
    step(1, 0, 8'd0, 1); step(1, 0, 8'd0, 1);

    // ---- output stall: finished sum waits (valid_b = 1, ready_b = 0) with valid_a held high and changing data ----
    for (dm = 0; dm < 8; dm++) begin
      repeat (4) step(1, 1, gd(dm), 1);      // sum is produced at the last of these
      repeat (6) step(1, 1, gd(0), 0);        // ready_a must be 0; inputs must not be consumed
      step(1, 1, gd(dm), 1);                  // one ready cycle: transfer and the first input of the next group together
      repeat (3) step(1, 1, gd(dm), 1);
      repeat (9) step(1, 1, gd(0), 0);        // stall again
      step(1, 0, gd(0), 1);                   // transfer with no new input
      repeat (3) step(1, 1, gd(dm), 1);
    end
    // ready_b low for a long time, then pulses
    for (j = 0; j < 4; j++) begin
      repeat (8) step(1, 1, gd(1), 0);
      step(1, 1, gd(1), 1); step(1, 1, gd(2), 0); step(1, 1, gd(1), 0); step(1, 0, gd(1), 1);
      repeat (4) step(1, 1, gd(7), 1);
    end
    // ready_b toggling every cycle, valid_a continuously high (both phases)
    for (j = 0; j < 300; j++) step(1, 1, gd(j % 8), j[0]);
    for (j = 0; j < 300; j++) step(1, 1, gd(j % 8), ~j[0]);
    for (j = 0; j < 300; j++) step(1, ((j / 3) % 2) == 0, gd(0), ((j / 2) % 2) == 0);   // slower patterns

    // ---- reset at every position of the group, with the output stalled / not stalled ----
    for (k = 0; k <= 4; k++)                  // inputs accepted before the reset (4 = sum just finished)
      for (rbd = 0; rbd < 2; rbd++)           // ready_b during the cycle(s) before the reset
        for (e = 0; e < 3; e++)
          for (h = 1; h <= 2; h++)
            for (x = 0; x < 3; x++) begin
              rst_event(0, 1, 0, 50, 50);     // resynchronise: group position 0
              step(1, 0, gd(0), 1);
              for (j = 0; j < k; j++) step(1, 1, gd(0), 1);
              repeat (2) step(1, 0, gd(0), rbd);    // idle; a finished sum stays in valid_b when rbd = 0
              rst_event(e, h, x, 70, 50);
              for (j = 0; j < 9; j++) step(1, 1, gd(0), 1);   // new data after reset: a clean first group of 4, then more
              repeat (3) step(1, 1, gd(1), (j % 2) == 0);
            end
    // reset while the stalled sum is pending and valid_a held high
    for (j = 0; j < 6; j++) begin
      repeat (4) step(1, 1, gd(1), 0);
      repeat (j) step(1, 1, gd(0), 0);
      rst_event(j % 3, 1 + j % 2, j % 3, 100, 0);
      repeat (10) step(1, 1, gd(0), 0);
      repeat (10) step(1, 1, gd(0), 1);
    end

    // ---- random phases: valid_a probability x ready_b probability, mixed data patterns ----
    for (pvi = 0; pvi < 5; pvi++)
      for (pri = 0; pri < 6; pri++) begin
        for (n = 0; n < 350; n++) rstep(pvl[pvi], prl[pri], (n / 40) % 8);
        for (n = 0; n < 40; n++)  rstep(pvl[pvi], prl[pri], 0);
        rst_event($urandom % 3, 1 + $urandom % 2, $urandom % 3, pvl[pvi], prl[pri]);
      end
    // random phases with frequent resets
    for (ph = 0; ph < 6; ph++)
      for (n = 0; n < 1500; n++) begin
        if (($urandom % 1000) < 15 + 10 * ph) rst_event($urandom % 3, 1 + $urandom % 3, $urandom % 3, 80, 50);
        else rstep(pvl[ph % 3], prl[1 + (ph % 4)], (n / 25) % 8);
      end
    repeat (3) step(1, 0, 8'd0, 1);
    @(posedge clk); #9;
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  // watchdog (stimulus never waits on the DUT, so this must never fire)
  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule
