`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;                       // posedges at 5,15,25,...

  reg rst = 1'b0;
  reg d1  = 1'b0;
  reg d2  = 1'b0;
  reg sel = 1'b0;

  wire o1_r, o2_r, o3_r, o1_d, o2_d, o3_d;

  RefModule ref0 (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(o1_r), .out2(o2_r), .out3(o3_r));
  TopModule dut0 (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(o1_d), .out2(o2_d), .out3(o3_d));

  integer errors  = 0;
  integer samples = 0;
  reg     chk_en  = 1'b0;

  task automatic check(input integer ph);
    begin
      if (chk_en) begin
        samples = samples + 1;
        if ({o1_r, o2_r, o3_r} !== {o1_d, o2_d, o3_d}) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t ph=%0d rst=%b d1=%b d2=%b sel=%b : ref out=%b%b%b dut out=%b%b%b",
                     $time, ph, rst, d1, d2, sel, o1_r, o2_r, o3_r, o1_d, o2_d, o3_d);
        end
      end
    end
  endtask

  // inputs only change at posedge+1; compare points after they settle, around the falling edge and before the next rising edge
  always @(posedge clk) begin
    #2.0 check(0);
    #2.0 check(1);
    #1.5 check(2);
    #3.5 check(3);
  end
  // reset: outputs must be 0 at once when reset falls (no clock edge needed) and stay 0
  always @(negedge rst) begin
    #0.25 check(4);
    #0.5  check(5);
  end
  // after the release (amount must have been cleared)
  always @(posedge rst) begin
    #0.25 check(6);
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  // ------------------------------------------------------------------ stimulus
  task automatic cyc(input a, input b, input s);          // one clock cycle with the given inputs
    begin @(posedge clk); #1; d1 = a; d2 = b; sel = s; end
  endtask
  task automatic cyc3(input [2:0] v);
    begin cyc(v[2], v[1], v[0]); end
  endtask

  // asynchronous reset pulse starting `off` ns after the call time (call at posedge+1), lasting len ns
  task automatic arst(input real off, input real len);
    begin
      #(off);
      rst = 1'b0;
      #(len);
      rst = 1'b1;
    end
  endtask

  // random async reset thread (any sub-cycle phase, glitches and multi-cycle holds)
  reg     auto_en = 1'b0;
  integer auto_mean = 40;
  integer rcyc, k;
  real    ta, tl;
  initial begin
    forever begin
      @(posedge clk);
      if (auto_en) begin
        rcyc = 1 + ($urandom % (2 * auto_mean));
        repeat (rcyc) @(posedge clk);
        if (auto_en) begin
          k  = $urandom % 18;
          ta = 1.25 + 0.5 * k;                   // 1.25 .. 9.75 after the edge
          case ($urandom % 4)
            0: tl = 0.5 * (1 + $urandom % 6);
            1: tl = 0.5 * (1 + $urandom % 20);
            2: tl = 10.0 * (1 + $urandom % 3) + 0.5 * ($urandom % 10);
            default: tl = 0.5 * (1 + $urandom % 60);
          endcase
          #(ta);
          rst = 1'b0;
          #(tl);
          rst = 1'b1;
        end
      end
    end
  end

  integer i, j, n, m;
  reg [14:0] code;
  real offs [0:7];
  initial begin
    offs[0] = 1.25; offs[1] = 2.5; offs[2] = 3.75; offs[3] = 4.25; offs[4] = 5.75; offs[5] = 7.25; offs[6] = 8.5; offs[7] = 9.75;
    // initial reset: low from time 0 (async), released between edges
    @(posedge clk); chk_en = 1'b1; @(posedge clk); #1.25;
    rst = 1'b1;
    cyc(0, 0, 0); cyc(0, 0, 1); cyc(0, 0, 0);

    // ---- directed purchases
    // beverage 1 with exact money: 3 x d1, 1 x d1+d2 ..., then idle
    cyc(1,0,0); cyc(1,0,0); cyc(1,0,0); cyc(0,0,0); cyc(0,0,0); cyc(0,0,0);
    cyc(1,0,0); cyc(0,1,0); cyc(0,0,0); cyc(0,0,0);                     // 0.5 + 1 = 1.5
    cyc(0,1,0); cyc(0,1,0); cyc(0,0,0); cyc(0,0,0);                     // 2.0 -> 1.5 with change
    cyc(1,1,0); cyc(1,1,0); cyc(1,1,0); cyc(0,0,0); cyc(0,0,0);        // both high: only d1 counts
    // beverage 2
    cyc(0,1,1); cyc(0,1,1); cyc(1,0,1); cyc(0,0,1); cyc(0,0,1); cyc(0,0,0);   // 2.5 exactly
    cyc(0,1,1); cyc(0,1,1); cyc(0,1,1); cyc(0,0,1); cyc(0,0,1);                // 3.0 -> change
    cyc(1,0,1); cyc(1,0,1); cyc(1,0,1); cyc(1,0,1); cyc(1,0,1); cyc(0,0,1); cyc(0,0,1);
    // sel switched in the middle of accumulating
    cyc(0,1,1); cyc(0,1,1); cyc(0,0,0); cyc(0,0,0); cyc(0,0,1);
    cyc(0,1,1); cyc(0,1,1); cyc(0,0,1); cyc(0,0,0); cyc(0,0,1); cyc(0,0,0);
    cyc(1,0,1); cyc(1,0,1); cyc(1,0,1); cyc(1,0,1); cyc(0,0,0); cyc(0,0,0); cyc(0,0,1); cyc(0,0,1);
    // coin presented in the vending cycle is not counted
    cyc(1,0,0); cyc(1,0,0); cyc(1,0,0); cyc(1,0,0); cyc(1,0,0); cyc(0,0,0); cyc(0,0,0);
    cyc(0,1,0); cyc(0,1,0); cyc(0,1,0); cyc(0,1,0); cyc(0,0,0); cyc(0,0,0);

    // ---- exhaustive input sequences of length 5 (d1,d2,sel per cycle) from a fresh reset, reset pulses of varying phase/length
    for (i = 0; i < 32768; i = i + 1) begin
      m = i % 8;
      d1 = 1'b0; d2 = 1'b0;                          // no coin while the reset pulse is applied (clean start)
      case ((i / 8) % 4)
        0: arst(offs[m], 0.5);                         // glitch, no clock edge inside
        1: arst(offs[m], 3.0);
        2: arst(offs[m], 11.0 + offs[m]);              // spans an edge
        default: arst(1.25, 0.5 * (1 + (i % 11)));
      endcase
      code = i;
      for (j = 4; j >= 0; j = j - 1) cyc3(code[3*j +: 3]);
    end
    // ---- exhaustive length-3 sequences, no reset in between (state carries over): all 512 triples, twice
    for (i = 0; i < 1024; i = i + 1) begin
      code = i;
      cyc3(code[8:6]); cyc3(code[5:3]); cyc3(code[2:0]);
    end

    // ---- random traffic, no resets
    for (n = 0; n < 3; n = n + 1) begin
      for (i = 0; i < 3000; i = i + 1) begin
        case (n)
          0: cyc3($urandom);
          1: cyc(($urandom % 100) < 25, ($urandom % 100) < 20, ($urandom % 100) < 50);
          default: cyc(($urandom % 100) < 70, ($urandom % 100) < 70, ($urandom % 100) < 10);
        endcase
      end
    end
    // slow trickle: long idle gaps and held sel
    for (i = 0; i < 3000; i = i + 1)
      cyc(($urandom % 100) < 8, ($urandom % 100) < 6, (i / 50) % 2);

    // ---- random traffic with random asynchronous resets
    auto_en = 1'b1; auto_mean = 12;
    for (i = 0; i < 6000; i = i + 1) cyc3($urandom);
    auto_mean = 5;
    for (i = 0; i < 4000; i = i + 1) cyc(($urandom % 100) < 40, ($urandom % 100) < 30, $urandom);
    auto_mean = 2;
    for (i = 0; i < 3000; i = i + 1) cyc3($urandom);
    auto_mean = 40;
    for (i = 0; i < 6000; i = i + 1) cyc(($urandom % 100) < 30, ($urandom % 100) < 30, (i / 7) % 2);
    auto_en = 1'b0;
    #50;
    for (i = 0; i < 300; i = i + 1) cyc3($urandom);
    cyc(0, 0, 0); cyc(0, 0, 0);
    #20;
    $finish;
  end

  initial begin
    #20000000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
