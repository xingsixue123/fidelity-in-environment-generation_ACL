`timescale 1ns/1ps
`default_nettype wire
// Valid-only data-width converter testbench (self_contain__Prob010_integer_multiple_data_bit_width_conversion_8to16): 8-bit input -> 16-bit output, group period 2 inputs.
// rst_n is an ASYNCHRONOUS active-low reset (prompt): outputs are 0 while it is low and are compared immediately.
module tb;
  // clock: period 10 ns, posedge at t = 5, 15, 25, ...
  reg clk = 0;
  always #5 clk = ~clk;

  localparam W  = 8;      // input width
  localparam WO = 16;     // output width
  localparam P  = 2;      // inputs per repeating group

  reg           rst_n, valid_in;
  reg  [W-1:0]  data_in;
  wire          valid_out_r, valid_out_d;
  wire [WO-1:0] data_out_r,  data_out_d;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
                   .valid_out(valid_out_r), .data_out(data_out_r));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
                   .valid_out(valid_out_d), .data_out(data_out_d));

  localparam NB = WO + 1;                  // compared vector {valid_out, data_out}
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
      if (mism({valid_out_r, data_out_r}, {valid_out_d, data_out_d})) begin
        errors++;
        if (errors <= 10)
          $display("MISMATCH t=%0t rst_n=%b vin=%b din=%h | ref valid_out=%b data_out=%h | dut valid_out=%b data_out=%h",
                   $time, rst_n, valid_in, data_in, valid_out_r, data_out_r, valid_out_d, data_out_d);
      end
    end
  endtask
  // sample 4x per cycle: posedge+1, +3, negedge+1 (=+6), +9. Inputs change at +2, async-reset events at +4 / +7.
  always @(posedge clk) begin #1 compare; #2 compare; end
  always @(negedge clk) begin #1 compare; #3 compare; end

  // ---------------- stimulus helpers ----------------
  integer dctr = 0;
  function automatic [W-1:0] gd(input integer m);        // data patterns
    begin
      dctr = dctr + 1;
      case (m)
        0: gd = $urandom;
        1: gd = {W{1'b1}};
        2: gd = {W{1'b0}};
        3: gd = (dctr & 1) ? {W{1'b1}} : {W{1'b0}};
        4: gd = {{(W-1){1'b0}}, 1'b1} << (dctr % W);          // walking one
        5: gd = ~({{(W-1){1'b0}}, 1'b1} << (dctr % W));       // walking zero
        6: gd = (dctr * 32'h01010101 + 32'h35) ^ (dctr << 3);  // counter-like
        default: gd = $urandom | $urandom;
      endcase
    end
  endfunction

  // One clock cycle: inputs change at posedge+2.  mode: extra in-cycle reset activity
  //   0 none | 1 glitch low +4..+7 (between edges) | 2 assert at +4 (stays low) | 3 assert at +7 (stays low)
  //   4 release at +4 | 5 release at +7
  task automatic stepm(input r, input v, input [W-1:0] d, input integer mode);
    begin
      @(posedge clk); #2;
      rst_n = r; valid_in = v; data_in = d;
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
  task automatic step(input r, input v, input [W-1:0] d);
    stepm(r, v, d, 0);
  endtask
  task automatic rstep(input integer pv, input integer dm);
    step(1, ($urandom % 100) < pv, gd(dm));
  endtask

  // one reset event.  entry: 0 low from +2 | 1 low from +4 | 2 low from +7 | 3 glitch inside one cycle (no posedge sees it)
  //   hold: number of clock edges that see rst_n low (entries 0..2)   exitm: 0 release at next +2, 1 at +4, 2 at +7 of one more cycle
  //   pv: probability of valid_in during the reset cycles (must be ignored)
  task automatic rst_event(input integer entry, input integer hold, input integer exitm, input integer pv);
    integer i;
    begin
      if (entry == 3) stepm(1, ($urandom % 100) < pv, gd(0), 1);
      else begin
        stepm(entry == 0 ? 1'b0 : 1'b1, ($urandom % 100) < pv, gd(0), entry == 0 ? 0 : entry + 1);
        for (i = 1; i < hold; i++) step(0, ($urandom % 100) < pv, gd(0));
        if (exitm == 1)      stepm(0, ($urandom % 100) < pv, gd(0), 4);
        else if (exitm == 2) stepm(0, ($urandom % 100) < pv, gd(0), 5);
      end
    end
  endtask

  integer k, e, h, x, a, j, n, ph, dm, g, hm;
  integer pvs [0:7];
  integer prs [0:7];

  initial begin
    rst_n = 0; valid_in = 1; data_in = {W{1'b1}};
    pvs[0] = 100; pvs[1] = 90; pvs[2] = 50; pvs[3] = 20; pvs[4] = 100; pvs[5] = 75; pvs[6] = 5;  pvs[7] = 60;
    prs[0] = 0;   prs[1] = 3;  prs[2] = 6;  prs[3] = 15; prs[4] = 30;  prs[5] = 0;  prs[6] = 20; prs[7] = 80;
    // initial reset (inputs active while in reset must be ignored)
    step(0, 1, gd(0)); step(0, 1, gd(1)); step(0, 1, gd(0));
    chk_en = 1;
    step(0, 1, gd(0));
    // release with valid_in already high: the first input after release starts the first group
    // ---- back-to-back inputs, every data pattern, several full periods of the group pattern ----
    for (dm = 0; dm < 8; dm++) begin
      for (j = 0; j < 4 * P + 3; j++) step(1, 1, gd(dm));
      step(1, 0, gd(0));                      // idle cycle in the middle of a stream (a group may be pending)
      for (j = 0; j < 2 * P + 1; j++) step(1, 1, gd(dm));
    end
    for (j = 0; j < 12 * P; j++) step(1, 1, gd(0));
    // ---- idle patterns: valid_in high for one cycle followed by g idle cycles (garbage data while idle) ----
    for (g = 1; g <= 5; g++)
      for (j = 0; j < 2 * P + 2; j++) begin step(1, 1, gd(0)); repeat (g) step(1, 0, gd(7)); end
    for (j = 0; j < 2 * P + 2; j++) begin step(1, 1, gd(0)); repeat (20) step(1, 0, gd(0)); end
    // pulses of valid_in of length 2/3 with gaps of 1..3
    for (g = 1; g <= 3; g++)
      for (j = 0; j < 3 * P; j++) begin repeat (1 + g % 2) step(1, 1, gd(0)); repeat (g) step(1, 0, gd(0)); end
    // alternating valid every other cycle, and valid held low for long
    for (j = 0; j < 4 * P; j++) step(1, j[0], gd(0));
    for (j = 0; j < 4 * P; j++) step(1, ~j[0], gd(0));
    repeat (40) step(1, 0, gd(0));
    for (j = 0; j < 2 * P; j++) step(1, 1, gd(0));
    // ---- reset after every number of inputs (0..P; also lands on the cycle where valid_out is high), all reset kinds ----
    hm = (P > 4) ? 1 : 2;
    for (k = 0; k <= P + 1; k++)
      for (e = 0; e < 4; e++)
        for (h = 1; h <= hm; h++)
          for (x = 0; x < 3; x++) begin
            a = (k + e + x + h) % 2;
            rst_event(0, 1, 0, 50);             // resynchronise: group position 0
            step(1, 0, gd(0));
            for (j = 0; j < k; j++) step(1, 1, gd(0));
            if (k % 3 == 2) step(1, 0, gd(0));  // sometimes an idle cycle before the reset
            rst_event(e, h, x, 70);
            for (j = 0; j < 2 * P + 4; j++) step(1, (j == 0) ? a : 1, gd(0));   // 1st input after release (or one idle cycle first)
            step(1, 0, gd(0));
          end
    // reset held for a long time with valid_in active, repeated
    for (j = 0; j < 3; j++) begin
      for (n = 0; n < 3; n++) step(1, 1, gd(0));
      repeat (7) step(0, 1, gd(0));
      for (n = 0; n < 3 * P + 2; n++) step(1, 1, gd(0));
    end
    // ---- random phases ----
    for (ph = 0; ph < 8; ph++)
      for (n = 0; n < 1300; n++) begin
        if (($urandom % 1000) < prs[ph]) rst_event($urandom % 4, 1 + $urandom % 3, $urandom % 3, pvs[ph]);
        else rstep(pvs[ph], (n / 50 + ph) % 8);
      end
    for (n = 0; n < 1500; n++) begin    // frequent resets, data patterns that identify bit positions
      if (($urandom % 1000) < 50) rst_event($urandom % 4, 1 + $urandom % 2, $urandom % 3, 90);
      else rstep(85, 4 + (n / 100) % 3);
    end
    repeat (3) step(1, 0, gd(0));
    @(posedge clk); #9;
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  // watchdog (stimulus never waits on the DUT, so this must never fire)
  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule
