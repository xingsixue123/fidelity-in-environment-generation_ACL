`timescale 1ns/1ps
`default_nettype wire
module tb;
  // ---- two independent clocks, nominal ratio 10:1 ----
  // clk_fast: period 10 ns, posedge at t = 5, 15, 25, ...
  // clk_slow: period 100 ns; posedge phase relative to the fast posedge is selectable (only changed while rst_n is low)
  reg clk_fast = 0;
  always #5 clk_fast = ~clk_fast;

  reg     clk_slow = 0;
  integer stretch  = 0;                  // extra ns added to the next low phase of clk_slow (phase shift; used only during reset)
  integer tmp_st;
  initial begin
    #23;                                 // first slow posedge: 23 = 5+8+10 -> 8 ns after a fast posedge
    forever begin
      clk_slow = 1; #50;
      clk_slow = 0;
      tmp_st = stretch; stretch = 0;
      #(50 + tmp_st);
    end
  end

  reg  rst_n, data_in;
  wire out_ref, out_dut;

  RefModule u_ref (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(out_ref));
  TopModule u_dut (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(out_dut));

  integer errors = 0, samples = 0;
  reg chk_en = 0;
  task automatic compare;
    if (chk_en) begin
      samples++;
      if (out_ref !== 1'bx && out_ref !== 1'bz && out_ref !== out_dut) begin
        errors++;
        if (errors <= 10) $display("MISMATCH t=%0t rst_n=%b data_in=%b data_out ref=%b dut=%b", $time, rst_n, data_in, out_ref, out_dut);
      end
    end
  endtask
  // Sample 10x per fast cycle at half-integer offsets after the fast posedge (0.5 ... 9.5 ns).
  // All edges of both clocks and all input changes are on integer ns, so every sample is >= 0.5 ns away from any of them.
  always @(posedge clk_fast) begin
    #0.5 compare;
    repeat (9) begin #1 compare; end
  end

  // ---- stimulus primitives (fast-clock grid; inputs change at posedge_fast+2 and, for rst_n only, +7) ----
  task automatic fstep(input r, input d);
    begin
      @(posedge clk_fast); #2;
      rst_n = r; data_in = d;
    end
  endtask
  task automatic fstep2(input r1, input d, input r2);       // rst_n = r1 at +2, rst_n = r2 at +7
    begin
      @(posedge clk_fast); #2;
      rst_n = r1; data_in = d;
      #5;
      rst_n = r2;
    end
  endtask
  task automatic idle(input integer n);
    repeat (n) fstep(1, 0);
  endtask
  task automatic pulse(input integer w);                    // data_in high at w consecutive clk_fast edges
    begin
      repeat (w) fstep(1, 1);
      fstep(1, 0);
    end
  endtask

  // reset events, all expressed with rst_n changes at +2 / +7 of a fast cycle; d = data_in value used meanwhile
  //  0: low from +7, one fast edge inside, released at +7 of next cycle
  //  1: low glitch +2..+7 (no clock edge of either clock inside)
  //  2: low from +7 until +2 of next cycle
  //  3: low for n+1 fast cycles starting at +2
  //  4: low from +7 for n further cycles
  task automatic rst_event(input integer kind, input integer n, input d);
    begin
      case (kind)
        0: begin fstep2(1, d, 0); fstep2(0, d, 1); end
        1: fstep2(0, d, 1);
        2: begin fstep2(1, d, 0); fstep2(1, d, 1); end
        3: begin fstep(0, d); repeat (n) fstep(0, d); end
        default: begin fstep2(1, d, 0); repeat (n) fstep(0, d); end
      endcase
      fstep(1, 0);
    end
  endtask

  integer cur_phase = 8;
  // move the slow clock to a new phase relative to the fast clock (stimulus must be inside a reset)
  task automatic set_phase(input integer dst);
    integer d;
    begin
      d = ((dst - cur_phase) % 10 + 10) % 10;
      repeat (12) fstep(0, $urandom);
      stretch = d;
      repeat (40) fstep(0, $urandom);
      cur_phase = dst;
    end
  endtask

  // ---- one full suite with the current clock phase ----
  task automatic suite(input integer nrand);
    integer pos, w, dly, k, kind, gap, r;
    begin
      // (a) a single pulse at each of the 10 positions of the fast clock inside one slow period
      for (pos = 0; pos < 10; pos++) begin
        @(posedge clk_slow);
        repeat (pos) @(posedge clk_fast);
        pulse(1);
        idle(75);
      end
      // (b) several consecutive high cycles: toggles at every edge (level sampled, not edge detected)
      for (w = 2; w <= 5; w++)
        for (pos = 0; pos < 10; pos++) begin
          @(posedge clk_slow);
          repeat (pos) @(posedge clk_fast);
          pulse(w);
          idle(70);
        end
      // (c) odd number of pulses leaves q_fast = 1, then reset in the idle gap: no spurious pulse after the reset
      pulse(1); idle(60);
      rst_event(3, 3, 0); idle(60);
      pulse(1); idle(60); pulse(1); idle(60); pulse(1); idle(60);
      rst_event(1, 0, 0); idle(60);
      pulse(1); idle(60);
      rst_event(2, 0, 1); idle(60);
      // data_in held high through a reset and released while still high
      fstep(0, 1); fstep(0, 1); fstep(0, 1); fstep(0, 1);
      fstep(1, 1); fstep(1, 1); fstep(1, 0); idle(80);
      fstep2(0, 1, 1); fstep(1, 1); fstep(1, 0); idle(80);
      // (d) reset hitting a pulse at every point of its flight (before / between / after the synchroniser stages)
      for (dly = 0; dly < 46; dly++) begin
        pulse(1);
        idle(dly);
        rst_event(dly % 5, 1 + (dly % 3), dly % 2);
        idle(45);
        // fresh pulse after the reset must work normally
        pulse(1);
        idle(60);
      end
      // (e) constrained random: single pulses, bursts, resets, with large gaps
      for (k = 0; k < nrand; k++) begin
        r = $urandom % 100;
        if (r < 62)      pulse(1);
        else if (r < 80) pulse(2 + ($urandom % 3));
        else if (r < 90) begin
          pulse(1); idle($urandom % 40);
          rst_event($urandom % 5, $urandom % 4, $urandom);
        end else begin
          // reset while data_in is busy
          fstep(0, 1); fstep(0, 0); fstep(0, 1);
          rst_event($urandom % 5, $urandom % 3, 1);
        end
        gap = 40 + ($urandom % 60);
        if (($urandom % 4) == 0) gap = 40 + 10 * ($urandom % 5);        // gap that is a multiple of the slow period
        idle(gap);
      end
    end
  endtask

  integer ph;
  integer phases [0:5];
  initial begin
    phases[0] = 8; phases[1] = 3; phases[2] = 6; phases[3] = 1; phases[4] = 9; phases[5] = 4;
    rst_n = 0; data_in = 0;
    repeat (45) fstep(0, 0);
    chk_en = 1;
    repeat (6) fstep(0, $urandom);
    fstep(1, 0);
    for (ph = 0; ph < 6; ph++) begin
      if (ph != 0) begin
        fstep(0, 0);
        set_phase(phases[ph]);
        fstep(1, 0);
      end
      suite(70);
    end
    idle(50);
    @(posedge clk_fast); #9;
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  initial begin #200_000_000; $display("TIMEOUT"); $finish; end
endmodule
