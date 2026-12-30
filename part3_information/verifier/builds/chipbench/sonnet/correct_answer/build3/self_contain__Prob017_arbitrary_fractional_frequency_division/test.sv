`timescale 1ns/1ps
// Testbench: 8.7x fractional divider (87-cycle super period: 3 x 8 + 7 x 9 input cycles). The output is a clock,
// so it is compared at 12 points of every 10 ns input period. Reset is asynchronous ("clk_out is 0 while rst is low"):
// it is asserted and released at many sub-cycle phases (glitches shorter than a cycle, holds over several edges)
// and at all phases of the 87-cycle super period.
module tb;
  reg clk = 0;
  always #5 clk = ~clk;                       // posedges at 5,15,25,...

  reg rst = 1'b0;
  wire o_r, o_d;

  RefModule ref0 (.clk_in(clk), .rst(rst), .clk_out(o_r));
  TopModule dut0 (.clk_in(clk), .rst(rst), .clk_out(o_d));

  integer errors  = 0;
  integer samples = 0;
  reg     chk_en  = 1'b0;
  integer ncyc    = 0;

  real offs [0:11];
  initial begin
    offs[0] = 0.5;  offs[1] = 1.5;  offs[2] = 2.5;  offs[3] = 3.5;  offs[4] = 4.0;  offs[5] = 4.5;
    offs[6] = 5.5;  offs[7] = 6.5;  offs[8] = 7.5;  offs[9] = 8.5;  offs[10] = 9.0; offs[11] = 9.9;
  end

  task automatic check(input integer ph);
    begin
      if (chk_en) begin
        samples = samples + 1;
        if (o_r !== o_d) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t ph=%0d cyc=%0d rst=%b : ref clk_out=%b dut clk_out=%b", $time, ph, ncyc, rst, o_r, o_d);
        end
      end
    end
  endtask

  integer kk;
  real    tprev;
  always @(posedge clk) begin
    ncyc  = ncyc + 1;
    tprev = 0.0;
    for (kk = 0; kk < 12; kk = kk + 1) begin
      #(offs[kk] - tprev);
      tprev = offs[kk];
      check(kk);
    end
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  // ------------------------------------------------------------------ stimulus (main thread re-synchronises to posedge+1)
  task automatic sync;
    begin @(posedge clk); #1; end
  endtask
  task automatic run(input integer n);        // let n rising edges pass
    begin repeat (n) @(posedge clk); #1; end
  endtask

  // asynchronous reset pulse: starts `off` ns after the call time (posedge+1), lasts `len` ns; off and len are chosen so
  // that rst never changes exactly on a clock edge or on a sample point
  task automatic arst(input real off, input real len);
    begin
      #(off);
      rst = 1'b0;
      #(len);
      rst = 1'b1;
      sync;
    end
  endtask

  real aoff [0:10];
  real alen [0:9];
  integer i, n, a, b;
  initial begin
    aoff[0] = 0.25; aoff[1] = 1.25; aoff[2] = 2.75; aoff[3] = 3.75; aoff[4] = 4.25; aoff[5] = 4.75;
    aoff[6] = 5.25; aoff[7] = 6.25; aoff[8] = 7.75; aoff[9] = 8.25; aoff[10] = 8.5;
    alen[0] = 0.5;  alen[1] = 1.0;  alen[2] = 3.0;  alen[3] = 8.0;  alen[4] = 10.0;
    alen[5] = 12.5; alen[6] = 20.0; alen[7] = 25.5; alen[8] = 35.0; alen[9] = 0.25;

    // power-on reset (rst low from time 0)
    sync; sync;
    chk_en = 1'b1;
    sync;
    #1.75 rst = 1'b1;
    sync;
    run(87 * 6 + 13);                           // six full super periods and a bit

    // reset applied after N cycles (N = 1..200 covers every phase of the 87-cycle super period twice), at
    // varying sub-cycle phases and with varying lengths
    for (n = 1; n <= 200; n = n + 1) begin
      a = n % 11;
      case (n % 7)
        0: b = 0;                               // 0.5 ns glitch
        1: b = 2;                               // 3 ns
        2: b = 5;                               // spans an edge
        3: b = 6;                               // spans two edges
        4: b = 9;                               // 0.25 ns glitch
        5: b = 1;
        default: b = 7;
      endcase
      arst(aoff[a], alen[b]);
      run(n);
      if (n % 5 == 0) begin                     // second reset a few cycles later (reset right after release)
        arst(aoff[(a + 3) % 11], alen[(b + 4) % 10]);
        run(2 + (n % 3));
      end
    end
    run(30);

    // long free run: many super periods
    run(87 * 40);

    // random resets at random times / phases / lengths
    for (i = 0; i < 500; i = i + 1) begin
      arst(aoff[$urandom % 11], alen[$urandom % 10]);
      case ($urandom % 4)
        0: run(1 + ($urandom % 12));
        1: run(1 + ($urandom % 100));
        2: run(60 + ($urandom % 120));
        default: run(1 + ($urandom % 250));
      endcase
    end
    // reset glitches in a row without clock edge between
    for (i = 0; i < 40; i = i + 1) begin
      #0.25 rst = 1'b0; #0.5 rst = 1'b1; #0.75 rst = 1'b0; #0.5 rst = 1'b1; sync;
      run(1 + ($urandom % 20));
    end

    // long reset, then long run again from a clean start
    arst(3.25, 95.0);
    run(87 * 6 + 5);
    // reset in the middle of the long run at the switching points
    run(23);  arst(0.25, 0.5); run(24);
    run(86);  arst(0.25, 0.5); run(87);
    run(87 * 3 + 40);
    #3;
    $finish;
  end

  initial begin
    #40000000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
