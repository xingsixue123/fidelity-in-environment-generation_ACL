`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;           // posedges at 5,15,..  negedges at 10,20,..

  reg        rst_n, pass_request;
  wire [7:0] clk_ref, clk_dut;
  wire       r_ref, y_ref, g_ref, r_dut, y_dut, g_dut;

  RefModule ref_i (.clk(clk), .rst_n(rst_n), .pass_request(pass_request),
                   .clock(clk_ref), .red(r_ref), .yellow(y_ref), .green(g_ref));
  TopModule dut_i (.clk(clk), .rst_n(rst_n), .pass_request(pass_request),
                   .clock(clk_dut), .red(r_dut), .yellow(y_dut), .green(g_dut));

  // reference X (and only reference X) is "don't care" per bit (wildcard equality, vectorised)
  function automatic bit eqx(input [255:0] r, input [255:0] d);
    eqx = ((d ==? r) === 1'b1);
  endfunction

  integer errors = 0, samples = 0;
  // sample 1 ns before every clock edge (t = 4, 9, 14, ...)
  initial begin
    #4;
    forever begin
      samples = samples + 1;
      if (!eqx({245'b0, clk_ref, r_ref, y_ref, g_ref}, {245'b0, clk_dut, r_dut, y_dut, g_dut})) errors = errors + 1;
      #5;
    end
  end

  // ---------------------------------------------------------------------------
  // stimulus (all changes on the 2 ns-after-posedge grid, except the mid-run reset events).
  // The stimulus follows the reference outputs (never the DUT outputs) to hit particular light/counter phases.
  // ---------------------------------------------------------------------------
  // The one corner where "reload the clock at a light change" and "pedestrian request" collide is the LAST green
  // cycle (green on, clock == 1) with pass_request high: the prompt says a request with remaining time <= 10 leaves
  // the sequence unchanged, but an implementation whose request branch has priority over the yellow reload would load
  // clock = 0 instead of 5.  The prompt does not fix this, so the stimulus never raises pass_request in that cycle.
  task setp(input p);                       // set pass_request now (grid time) for the coming edge
    begin pass_request = p & ~(g_ref === 1'b1 && clk_ref === 8'd1); end
  endtask
  task tick(input p);                       // next grid slot
    begin @(posedge clk); #2; setp(p); end
  endtask

  // mid-run asynchronous reset event, called on the grid; returns on a grid
  //   kind 0: glitch  : low from +3 to +8 (no clock edge inside)
  //   kind 1: spans ncy posedges, released 2 ns after the last one
  //   kind 2: spans ncy posedges, released 7 ns after the last one
  //   kind 3: asserted at +6 (after the negedge), spans ncy posedges, released 2 ns after the last one
  task rst_event(input integer kd, input integer ncy);
    integer j;
    begin
      if (kd == 3) #4; else #1;
      rst_n = 1'b0;
      if (kd == 0) begin
        #5; rst_n = 1'b1;
        @(posedge clk); #2;
      end else if (kd == 1 || kd == 3) begin
        for (j = 0; j < ncy; j = j + 1) begin @(posedge clk); #2; end
        rst_n = 1'b1;
      end else begin
        for (j = 0; j < ncy; j = j + 1) begin @(posedge clk); end
        #7; rst_n = 1'b1;
        @(posedge clk); #2;
      end
    end
  endtask

  // wait (with pass_request low) until the reference displays the given light state, then return on the grid
  task wait_green(input [7:0] c);  begin while (!(g_ref === 1'b1 && clk_ref === c)) tick(0); end endtask
  task wait_red(input [7:0] c);    begin while (!(r_ref === 1'b1 && clk_ref === c)) tick(0); end endtask
  task wait_yellow(input [7:0] c); begin while (!(y_ref === 1'b1 && clk_ref === c)) tick(0); end endtask
  task run(input integer ncy, input p);    // ncy slots with constant pass_request
    integer j;
    begin for (j = 0; j < ncy; j = j + 1) tick(p); end
  endtask

  integer n, m, k, kind, hold;
  integer pr;
  reg [7:0] cl;
  initial begin
    rst_n <= 1'b0; pass_request <= 1'b0;             // reset asserted from t = 0
    @(posedge clk); @(posedge clk); #2;              // two edges inside reset, release at t = 17
    rst_n = 1'b1;

    // 1. no pedestrian request: two full light sequences (the start: off, off, red)
    run(150 + 3, 0);

    // 2. single-cycle requests at many phases of green (remaining > 10, == 10, < 10), always followed
    //    by the rest of the sequence
    for (n = 0; n < 24; n = n + 1) begin
      case (n)
        0: cl = 60;  1: cl = 59;  2: cl = 58;  3: cl = 45;  4: cl = 31;  5: cl = 30;
        6: cl = 20;  7: cl = 13;  8: cl = 12;  9: cl = 11; 10: cl = 10; 11: cl = 9;
        12: cl = 8; 13: cl = 7;  14: cl = 6;  15: cl = 5;  16: cl = 4;  17: cl = 3;
        18: cl = 2; 19: cl = 1;  20: cl = 17; 21: cl = 25; 22: cl = 40; default: cl = 52;
      endcase
      wait_green(cl);
      setp(1); tick(0);
      wait_red(10);
      run(1 + (n % 3), 0);
    end

    // 3. held-high requests of various lengths starting at various phases of green
    for (n = 0; n < 7; n = n + 1) begin
      case (n) 0: cl = 60; 1: cl = 50; 2: cl = 30; 3: cl = 12; 4: cl = 11; 5: cl = 10; default: cl = 6; endcase
      for (k = 0; k < 8; k = k + 1) begin
        case (k) 0: hold = 2; 1: hold = 3; 2: hold = 5; 3: hold = 9; 4: hold = 12; 5: hold = 30; 6: hold = 60; default: hold = 130; endcase
        wait_green(cl);
        setp(1); run(hold, 1);
        run(1, 0);
        wait_red(10);
      end
    end

    // 4. requests while red or yellow is lit (no effect), single cycles and long held-high periods
    for (n = 1; n <= 10; n = n + 1) begin wait_red(n);    setp(1); tick(0); end
    for (n = 1; n <= 5;  n = n + 1) begin wait_yellow(n); setp(1); tick(0); end
    wait_red(10); run(150, 1);                       // held high through two full sequences
    run(2, 0);
    wait_yellow(5); run(20, 1); run(5, 0);
    wait_red(9); run(40, 1); run(5, 0);
    wait_green(1); run(10, 1); run(3, 0);

    // 5. directed mid-run resets: at every phase after start-up, in red, green (also a shortened green), yellow
    for (kind = 0; kind < 4; kind = kind + 1) begin
      for (n = 0; n < 8; n = n + 1) begin           // reset again 0..7 slots after release
        run(n, 0);
        rst_event(kind, 1 + (n % 3));
        run(15 + n, 0);
      end
      wait_red(6);   rst_event(kind, 1 + (kind % 2)); run(30, 0);
      wait_green(33); rst_event(kind, 1);              run(20, 0);
      wait_green(12); rst_event(kind, 2);              run(13, 0);
      wait_green(40); setp(1); run(3, 1); rst_event(kind, 1); run(40, 1);    // request active across the reset
      wait_green(20); setp(1); tick(0); run(2, 0); rst_event(kind, 2); run(25, 0);
      wait_yellow(3); rst_event(kind, 1);              run(18, 0);
      wait_yellow(5); rst_event(kind, 3);              run(8, 0);
      wait_red(1);   rst_event(kind, 1);               run(5, 0);
      wait_green(60); rst_event(kind, 1);              run(5, 0);
    end

    // 6. random request traffic (several densities, bursts), random mid-run resets
    for (m = 0; m < 16; m = m + 1) begin
      for (n = 0; n < 1000; n = n + 1) begin
        case (m % 8)
          0: tick($urandom % 2);
          1: tick(($urandom % 4) == 0);
          2: tick(($urandom % 16) == 0);
          3: tick(($urandom % 64) == 0);
          4: begin run(1 + ($urandom % 12), 1); run(1 + ($urandom % 90), 0); n = n + 40; end
          5: begin run(1 + ($urandom % 70), 1); run(1 + ($urandom % 30), 0); n = n + 40; end
          6: begin run(1 + ($urandom % 3), 1); run(1 + ($urandom % 8), 0); n = n + 6; end
          default: tick(($urandom % 3) != 0);
        endcase
        if (m >= 8 && (($urandom % 200) == 0)) rst_event($urandom % 4, 1 + ($urandom % 3));
      end
    end
    run(80, 0);
    @(posedge clk); #2;
    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
