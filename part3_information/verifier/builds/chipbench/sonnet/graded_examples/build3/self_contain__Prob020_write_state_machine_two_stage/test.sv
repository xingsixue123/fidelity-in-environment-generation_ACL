`timescale 1ns/1ps
// Testbench for the two-stage Moore state machine (Prob020).
// Clock period 10 (posedge at 5,15,..). data / rst change at posedge+2; rst (async, active low) may also pulse low
// strictly between clock edges. flag compared at posedge+1, +3, +9.
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;

  reg rst, data;
  wire f_ref, f_dut;

  RefModule u_ref (.clk(clk), .rst(rst), .data(data), .flag(f_ref));
  TopModule u_dut (.clk(clk), .rst(rst), .data(data), .flag(f_dut));

  integer errors = 0;
  integer samples = 0;

  task automatic check;
    begin
      samples = samples + 1;
      if (f_ref !== 1'bx && f_ref !== 1'bz && f_ref !== f_dut) begin
        errors = errors + 1;
        if (errors <= 10) $display("MISMATCH t=%0t rst=%b data=%b ref=%b dut=%b", $time, rst, data, f_ref, f_dut);
      end
    end
  endtask

  always @(posedge clk) begin
    #1 check;
    #2 check;
    #6 check;
  end

  task automatic cyc(input r, input d);
    begin
      @(posedge clk); #2;
      rst = r; data = d;
    end
  endtask
  // reset pulse strictly between two clock edges (async clear)
  task automatic glitch(input d);
    begin
      @(posedge clk); #2;
      rst = 1; data = d;
      #0.5 rst = 0;      // +2.5 (never exactly on a compare point)
      #3.5 rst = 1;      // +6
    end
  endtask
  // low pulse: assert at +2, release at +2+w (w must not make the release land on +3 or +9)
  task automatic glitch_w(input d, input real w);
    begin
      @(posedge clk); #2;
      rst = 0; data = d;
      #(w) rst = 1;
    end
  endtask

  function automatic real gw(input [2:0] x);
    case (x)
      0: gw = 0.5; 1: gw = 2.0; 2: gw = 3.0; 3: gw = 4.0; 4: gw = 5.0; 5: gw = 6.5; 6: gw = 3.5; default: gw = 1.5;
    endcase
  endfunction

  integer k, j, run, p;
  reg [31:0] seed = 32'h20A55A02;
  reg [31:0] rv;

  initial begin
    rst = 1'b1; data = 1'b0;
    #1 rst = 1'b0;
    cyc(0,0); cyc(0,1); cyc(0,1);
    cyc(1,0); cyc(1,0); cyc(1,0);
    // walk S0->S4 and out via every branch
    cyc(1,1); cyc(1,1); cyc(1,1); cyc(1,1); cyc(1,0); cyc(1,0); cyc(1,0);       // S4 -0-> S0
    cyc(1,1); cyc(1,1); cyc(1,1); cyc(1,1); cyc(1,1); cyc(1,0); cyc(1,0);       // S4 -1-> S1 ; S1 -0-> S1
    cyc(1,1); cyc(1,1); cyc(1,1); cyc(1,1); cyc(1,1); cyc(1,1); cyc(1,1); cyc(1,1); cyc(1,1); cyc(1,1); cyc(1,0);
    // holds in each of S1..S3
    for (j = 1; j <= 4; j = j + 1) begin
      cyc(1,0); cyc(1,0);
      repeat (j) cyc(1,1);
      repeat (3) cyc(1,0);
      repeat (4) cyc(1,1);
      repeat (2) cyc(1,0);
    end
    // reset in each state and each data value, held 1..3 edges, plus between-edge pulses
    for (j = 0; j <= 6; j = j + 1) begin
      for (p = 0; p < 6; p = p + 1) begin
        repeat (j) cyc(1,1);
        if (p == 0) begin cyc(0,0); cyc(1,0); end
        else if (p == 1) begin cyc(0,1); cyc(0,1); cyc(1,1); end
        else if (p == 2) begin glitch(1); cyc(1,1); cyc(1,1); end
        else if (p == 3) begin glitch(0); cyc(1,1); cyc(1,0); end
        else if (p == 4) begin glitch_w(1, 0.5); cyc(1,1); cyc(1,1); end
        else begin glitch_w(0, 6.5); cyc(1,1); cyc(1,1); cyc(1,1); end
        cyc(1,0); cyc(1,0);
      end
    end
    // random with different densities of ones
    for (k = 0; k < 6000; k = k + 1) begin
      rv = $random(seed);
      run = rv[31:29];
      case (run)
        0: p = 1;   // 12.5% ones
        1, 2: p = 6;
        3, 4, 5: p = 10;
        default: p = 14;
      endcase
      for (j = 0; j < 8; j = j + 1) begin
        rv = $random(seed);
        if (rv[7:0] < 8'd3)       glitch(rv[8]);
        else if (rv[7:0] < 8'd8)  begin cyc(0, rv[8]); if (rv[9]) cyc(0, rv[10]); end
        else if (rv[7:0] < 8'd10) glitch_w(rv[8], gw(rv[11:9]));
        else                      cyc(1, (rv[15:12] < p));
      end
    end
    @(posedge clk); #30;
    $finish;
  end

  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
