`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;           // posedges at 5,15,..  negedges at 10,20,..

  reg rst_n;
  reg [1:0] wave_choice;
  wire [4:0] w_ref, w_dut;

  RefModule ref_i (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(w_ref));
  TopModule dut_i (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(w_dut));

  // reference X/Z bits are "don't care", everything else must match exactly
  function automatic bit eqx(input [255:0] r, input [255:0] d);
    eqx = ((d ==? r) === 1'b1);
  endfunction

  integer errors = 0, samples = 0;
  // sample 1 ns before every clock edge (t = 4, 9, 14, ...)
  initial begin
    #4;
    forever begin
      samples = samples + 1;
      if (!eqx({251'b0, w_ref}, {251'b0, w_dut})) errors = errors + 1;
      #5;
    end
  end

  // ---------------------------------------------------------------- stimulus helpers
  // "grid point" = 2 ns after a posedge (t = 7, 17, ...). Inputs change on grid points.
  task align;                      // advance to the next grid point (no-op if already on one)
    integer r;
    begin
      r = ($time + 3) % 10;
      if (r != 0) #(10 - r);
    end
  endtask

  task run(input integer cnt);     // let cnt clock edges pass (stay on the grid)
    integer i;
    begin for (i = 0; i < cnt; i = i + 1) begin @(posedge clk); #2; end end
  endtask

  // asynchronous reset event starting at a grid point: off = 0 (posedge+2) or 5 (posedge+7);
  // dur = 5,10,15,.. ns (dur=5,off=0 is a glitch that contains no rising clock edge)
  task rstev(input integer off, input integer dur);
    begin
      if (off != 0) #(off);
      rst_n = 0; #(dur); rst_n = 1;
      align;
    end
  endtask

  task rstev_rand;
    begin rstev(5 * ($urandom % 2), 5 * (1 + $urandom % 4)); end
  endtask

  // ---------------------------------------------------------------- stimulus
  integer n, a, b, d1, d2, j, ph, pos, m;

  // one random phase: choose a waveform (0,1,2 only), keep it for a while, with an optional reset inside
  task phase;
    begin
      wave_choice = $urandom % 3;
      case ($urandom % 8)
        0:       d1 = 1 + $urandom % 3;
        1:       d1 = 8 + $urandom % 5;           // around the 10 clock hold of the square wave
        2:       d1 = 18 + $urandom % 5;          // around the square period
        3:       d1 = 60 + $urandom % 60;         // several full periods
        default: d1 = 1 + $urandom % 45;
      endcase
      if (($urandom % 6) == 0) begin
        pos = $urandom % (d1 + 1);
        run(pos);
        rstev_rand;
        run(d1 - pos);
      end else run(d1);
    end
  endtask

  initial begin
    rst_n <= 0; wave_choice <= 0;
    @(posedge clk); @(posedge clk); #2;       // reset low over the first two edges (also from t = 0)
    rst_n = 1;
    // directed part: each waveform from reset release for several periods
    run(65);
    rstev(0, 5);  wave_choice = 1; run(60);
    rstev(5, 10); wave_choice = 2; run(100);
    rstev(0, 15); wave_choice = 0; run(30);
    rstev(0, 5);  wave_choice = 2; run(10);                 // triangle straight after reset
    rstev(5, 5);  wave_choice = 1; run(25);                 // sawtooth straight after reset

    // all ordered pairs (A -> B), A kept for d1 = 1..45 clocks (from a fresh reset), then B for 50 clocks
    for (a = 0; a < 3; a = a + 1)
      for (b = 0; b < 3; b = b + 1)
        if (a != b)
          for (d1 = 1; d1 <= 45; d1 = d1 + 1) begin
            rstev(5 * (d1 % 2), 5 * (1 + d1 % 3));
            wave_choice = a; run(d1);
            wave_choice = b; run(50);
          end
    // A -> B -> A -> C : re-entering a waveform restarts its behaviour
    for (a = 0; a < 3; a = a + 1)
      for (b = 0; b < 3; b = b + 1)
        if (a != b)
          for (d1 = 1; d1 <= 24; d1 = d1 + 1)
            for (d2 = 1; d2 <= 3; d2 = d2 + 1) begin
              rstev(5 * (d1 % 2), 10);
              wave_choice = a; run(12 + 3 * d1);
              wave_choice = b; run(d2 * (d1 % 4));
              wave_choice = a; run(26);
              wave_choice = (a + b + d2) % 3; run(26);
            end
    // switch every clock (random waveform each cycle) and every second clock
    for (n = 0; n < 1500; n = n + 1) begin wave_choice = $urandom % 3; run(1); end
    for (n = 0; n < 800; n = n + 1) begin wave_choice = $urandom % 3; run(1 + $urandom % 2); end
    for (n = 0; n < 40; n = n + 1) begin wave_choice = n % 3; run(1); end
    // random phases
    for (n = 0; n < 3500; n = n + 1) phase;
    run(3);
    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
