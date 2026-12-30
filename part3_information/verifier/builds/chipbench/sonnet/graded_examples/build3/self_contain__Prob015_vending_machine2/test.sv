`timescale 1ns/1ps
// Testbench for the vending machine (Prob015).
// Clock period 10 (posedge at 5,15,..). Inputs change at posedge+2 (sel optionally again at +6, rst may pulse
// low between edges).  Outputs are compared at posedge+1, +3, +9.
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;

  reg rst, d1, d2, sel;
  wire r1, r2, r3, t1, t2, t3;

  RefModule u_ref (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(r1), .out2(r2), .out3(r3));
  TopModule u_dut (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(t1), .out2(t2), .out3(t3));

  integer errors = 0;
  integer samples = 0;

  function automatic bit same(input [2:0] r, input [2:0] d);
    integer i;
    begin
      same = 1'b1;
      for (i = 0; i < 3; i = i + 1)
        if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) same = 1'b0;
    end
  endfunction

  task automatic check;
    begin
      samples = samples + 1;
      if (!same({r1, r2, r3}, {t1, t2, t3})) begin
        errors = errors + 1;
        if (errors <= 10)
          $display("MISMATCH t=%0t rst=%b d1=%b d2=%b sel=%b ref=%b%b%b dut=%b%b%b", $time, rst, d1, d2, sel, r1, r2, r3, t1, t2, t3);
      end
    end
  endtask

  always @(posedge clk) begin
    #1 check;
    #2 check;
    #6 check;
  end

  // one cycle of stimulus
  task automatic cyc(input r, input a, input b, input s);
    begin
      @(posedge clk); #2;
      rst = r; d1 = a; d2 = b; sel = s;
    end
  endtask
  // same, but sel changes again in the middle of the cycle (value at the edge is s2)
  task automatic cyc_sel2(input r, input a, input b, input s, input s2);
    begin
      @(posedge clk); #2;
      rst = r; d1 = a; d2 = b; sel = s;
      #4 sel = s2;
    end
  endtask
  // rst pulses low (and back high) strictly between two clock edges
  task automatic rst_glitch(input a, input b, input s);
    begin
      @(posedge clk); #2;
      rst = 1; d1 = a; d2 = b; sel = s;
      #0.5 rst = 0;      // +2.5 (never exactly on a compare point)
      #3.5 rst = 1;      // +6
    end
  endtask

  integer k, j, n;
  reg ca, cb;
  reg [31:0] seed = 32'h0BADF00D;
  reg [31:0] rv;

  initial begin
    rst = 1; d1 = 0; d2 = 0; sel = 0;
    #1 rst = 0;
    // hold reset for a few edges with inputs toggling (must stay 0)
    cyc(0, 0, 0, 0); cyc(0, 1, 0, 0); cyc(0, 0, 1, 1); cyc(0, 1, 1, 1);
    cyc(1, 0, 0, 0); cyc(1, 0, 0, 1); cyc(1, 0, 0, 0);

    // ---- directed: beverage 1 (3 units) ----
    cyc(1,1,0,0); cyc(1,1,0,0); cyc(1,1,0,0); cyc(1,0,0,0); cyc(1,0,0,0);   // 0.5+0.5+0.5 -> vend, no change
    cyc(1,0,1,0); cyc(1,1,0,0); cyc(1,0,0,0); cyc(1,0,0,0);                 // 1.0+0.5 -> vend
    cyc(1,0,1,0); cyc(1,0,1,0); cyc(1,0,0,0); cyc(1,0,0,0);                 // 2.0 -> vend + change
    cyc(1,0,1,0); cyc(1,0,1,0); cyc(1,1,1,0); cyc(1,0,0,0);                 // 2.0 then coins during vend cycle ignored
    cyc(1,0,0,0); cyc(1,0,0,0);
    cyc(1,1,1,0); cyc(1,1,1,0); cyc(1,1,1,0); cyc(1,0,0,0); cyc(1,0,0,0);   // both high: only d1 counts
    // ---- directed: beverage 2 (5 units) ----
    cyc(1,0,1,1); cyc(1,0,1,1); cyc(1,1,0,1); cyc(1,0,0,1); cyc(1,0,0,1); cyc(1,0,0,1);  // 2.5 -> out2 no change
    cyc(1,0,1,1); cyc(1,0,1,1); cyc(1,0,1,1); cyc(1,0,0,1); cyc(1,0,0,1);               // 3.0 -> out2 + out3
    cyc(1,1,0,1); cyc(1,1,0,1); cyc(1,1,0,1); cyc(1,1,0,1); cyc(1,1,0,1); cyc(1,1,0,1); cyc(1,0,0,1); cyc(1,0,0,1);
    cyc(1,0,1,1); cyc(1,0,1,1); cyc(1,1,0,1); cyc(1,1,1,1); cyc(1,1,1,1); cyc(1,0,0,1); cyc(1,0,0,1);
    // ---- sel toggling while holding an amount ----
    cyc(1,0,1,1); cyc(1,0,1,1); cyc(1,0,0,1); cyc(1,0,0,0); cyc(1,0,0,0); cyc(1,0,0,1);   // 2.0 held: sel=1 no output, sel=0 vends w/ change
    cyc(1,1,0,1); cyc(1,1,0,1); cyc(1,1,0,1); cyc(1,0,0,1); cyc(1,0,0,0); cyc(1,0,0,1);   // 1.5 : sel=1 nothing, sel=0 vends
    cyc_sel2(1,1,0,0,1); cyc_sel2(1,1,0,1,0); cyc_sel2(1,0,1,0,1); cyc_sel2(1,0,0,1,0); cyc_sel2(1,0,0,0,1);
    cyc(1,0,0,0); cyc(1,0,0,0);
    // ---- directed resets in the middle of operation ----
    cyc(1,0,1,0); cyc(1,0,1,0); cyc(0,0,1,0); cyc(0,0,0,0); cyc(1,0,0,0); cyc(1,0,0,0);     // reset while 2.0 held (beverage1 would vend)
    cyc(1,1,0,0); cyc(1,1,0,0); cyc(1,1,0,0); cyc(0,0,0,0); cyc(1,0,0,0); cyc(1,0,0,0);     // reset while vending (outputs must drop at once)
    cyc(1,0,1,1); cyc(1,0,1,1); cyc(1,0,1,1); cyc(1,0,0,1); rst_glitch(0,0,1); cyc(1,0,0,1); cyc(1,0,0,1);   // short reset pulse without clock edge
    cyc(1,0,1,0); cyc(1,0,1,0); rst_glitch(0,0,0); cyc(1,0,0,0); cyc(1,0,0,0); cyc(1,0,0,1);
    cyc(1,1,0,0); cyc(1,1,0,0); cyc(1,0,0,0); cyc(0,1,0,0); cyc(1,1,0,0); cyc(1,0,0,0); cyc(1,0,0,0);  // reset, coin at release edge counts afterwards

    // ---- every (amount, sel, coin) corner by exhaustive short sequences from reset ----
    for (n = 0; n < 4096; n = n + 1) begin
      // 5 stimulus cycles per n: bits of n select (d1,d2,sel) per cycle
      cyc(0, 0, 0, n[0]);
      cyc(1, n[1], n[2], n[3]);
      cyc(1, n[4], n[5], n[6]);
      cyc(1, n[7], n[8], n[9]);
      cyc(1, n[10], n[11], n[0] ^ n[5]);
      cyc(1, 0, 0, n[3] ^ n[8]);
    end

    // ---- random stress ----
    for (k = 0; k < 40000; k = k + 1) begin
      rv = $random(seed);
      // coin selection: none / d1 / d2 / both, equally likely
      ca = (rv[1:0] == 2'd1) || (rv[1:0] == 2'd3);
      cb = (rv[1:0] == 2'd2) || (rv[1:0] == 2'd3);
      if (rv[15:8] <= 8'd1) begin
        // multi-cycle reset (low from +2 of this cycle for 1..3 edges)
        j = 1 + (rv[17:16] % 3);
        cyc(0, ca, cb, rv[6]);
        repeat (j - 1) cyc(0, rv[7], rv[8], rv[9]);
      end else if (rv[15:8] <= 8'd3) begin
        rst_glitch(ca, cb, rv[6]);
      end else if (rv[27:25] == 3'd0) begin
        cyc_sel2(1, ca, cb, rv[6], rv[7]);
      end else begin
        cyc(1, ca, cb, (rv[24:21] < 4'd13) ? rv[6] : sel);   // sel mostly random, sometimes held
      end
    end
    @(posedge clk); #20;
    $finish;
  end

  initial begin #20_000_000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
