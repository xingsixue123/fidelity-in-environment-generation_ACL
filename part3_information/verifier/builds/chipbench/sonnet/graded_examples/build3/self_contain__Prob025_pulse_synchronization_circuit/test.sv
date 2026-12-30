`timescale 1ns/1ps
// Testbench for the pulse synchronizer (Prob025).
// clk_fast: period 10, posedges at 5,15,...   clk_slow: period 100 (10x slower), posedges at 11,111,211,...
// i.e. every 10th fast edge is followed 6 time units later by a slow edge.  data_in / rst_n change at fast posedge+2
// (rst_n may also pulse low strictly between edges).  data_out is compared at fast posedge +1,+3,+5,+7,+9
// (straddling the slow edge at +6).  data_in pulses are placed at every phase relative to the slow clock.
// Pulse "events" are separated by >= 50 fast cycles (5 slow cycles).  Events may be runs of consecutive
// high cycles (level sampling -> one toggle per sampled edge) with the same spacing afterwards.
module tb;
  reg clk_fast = 1'b0;
  reg clk_slow = 1'b0;
  always #5 clk_fast = ~clk_fast;
  initial begin
    #11 clk_slow = 1'b1;
    forever #50 clk_slow = ~clk_slow;
  end

  reg rst_n, data_in;
  wire o_ref, o_dut;

  RefModule u_ref (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(o_ref));
  TopModule u_dut (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(o_dut));

  integer errors = 0;
  integer samples = 0;
  integer fedge = 0;          // number of clk_fast rising edges so far (slow edge follows fedge%10==1)

  task automatic check;
    begin
      samples = samples + 1;
      if (o_ref !== 1'bx && o_ref !== 1'bz && o_ref !== o_dut) begin
        errors = errors + 1;
        if (errors <= 10) $display("MISMATCH t=%0t rst_n=%b data_in=%b ref=%b dut=%b", $time, rst_n, data_in, o_ref, o_dut);
      end
    end
  endtask

  always @(posedge clk_fast) begin
    fedge = fedge + 1;
    #1 check;
    #2 check;
    #2 check;
    #2 check;
    #2 check;
  end

  // Apply values now (we are at fast posedge+2); they are sampled at the next fast edge. Returns at +2 of that edge.
  task automatic fc(input r, input d);
    begin
      rst_n = r; data_in = d;
      @(posedge clk_fast); #2;
    end
  endtask
  // rst_n pulses low strictly between fast edges (+2.5 .. +4.5): async clear without a clock edge in reset
  task automatic glitch(input d);
    begin
      rst_n = 1; data_in = d;
      #0.5 rst_n = 0;
      #2   rst_n = 1;
      @(posedge clk_fast); #2;
    end
  endtask
  // rst_n low from +4 to +8 : covers the slow edge (at +6) whenever one occurs in this cycle
  task automatic glitch_wide(input d);
    begin
      rst_n = 1; data_in = d;
      #2 rst_n = 0;
      #4 rst_n = 1;
      @(posedge clk_fast); #2;
    end
  endtask
  task automatic idle(input integer n);
    begin repeat (n) fc(1, 1'b0); end
  endtask
  // wait (idle) until the next fast edge to be applied has index ph (mod 10) relative to the slow edge, then
  // drive data_in high for len consecutive fast edges
  task automatic pulse_at(input integer ph, input integer len);
    begin
      while (((fedge + 1) % 10) != ph) fc(1, 1'b0);
      repeat (len) fc(1, 1'b1);
    end
  endtask

  integer k, d, ph, len, g, h;
  reg [31:0] seed = 32'h25C0FFEE;
  reg [31:0] rv;

  initial begin
    rst_n = 1'b1; data_in = 1'b0;
    #1 rst_n = 1'b0;
    @(posedge clk_fast); #2;
    // reset held for several fast edges (and slow edges) with data_in high: no toggling allowed
    fc(0,1); fc(0,1); fc(0,0); fc(0,1);
    repeat (25) fc(0,1);
    idle(15);

    // ---- directed: single pulse at each of the 10 phases relative to the slow clock ----
    for (ph = 0; ph < 10; ph = ph + 1) begin
      pulse_at(ph, 1);
      idle(60);
    end
    for (ph = 9; ph >= 0; ph = ph - 1) begin    // again, different alignment of the long idle gap
      idle(3 + ph);
      pulse_at(ph, 1);
      idle(55);
    end
    // ---- directed: runs of consecutive high cycles (level sampled, one toggle per edge) ----
    for (len = 2; len <= 5; len = len + 1)
      for (ph = 0; ph < 10; ph = ph + 1) begin
        pulse_at(ph, len);
        idle(60);
      end
    for (ph = 0; ph < 10; ph = ph + 3) begin
      pulse_at(ph, 10); idle(60);
      pulse_at(ph, 11); idle(60);
      pulse_at(ph, 25); idle(60);
    end

    // ---- directed: reset after a pulse at every offset (pulse state in flight, pulse on output, or already done) ----
    for (d = 0; d < 130; d = d + 1) begin
      pulse_at(d % 10, 1);
      idle(d);
      if (d % 4 == 0)      fc(0, d[0]);
      else if (d % 4 == 1) begin fc(0, 1); fc(0, 1); fc(0, 0); end
      else if (d % 4 == 2) glitch(d[1]);
      else                 glitch_wide(1'b0);
      idle(60);
    end

    // ---- random events ----
    for (k = 0; k < 500; k = k + 1) begin
      rv = $random(seed);
      case (rv[3:0])
        0, 1:        len = 2;
        2:           len = 3;
        3:           len = 1 + rv[10:8];
        default:     len = 1;
      endcase
      if (rv[7:4] == 4'd15) len = 8 + rv[12:9];
      idle(50 + rv[19:16]);
      pulse_at(rv[23:20] % 10, len);
      // optional reset at random point after the event
      rv = $random(seed);
      if (rv[2:0] == 3'd0) begin
        idle(rv[15:8] % 120);
        case (rv[4:3])
          0: begin repeat (1 + rv[6:5]) fc(0, rv[7]); end
          1: glitch(rv[7]);
          2: glitch_wide(rv[7]);
          default: begin fc(0, 1); end
        endcase
        idle(10 + rv[19:16]);
      end
    end
    idle(200);
    @(posedge clk_fast); #30;
    $finish;
  end

  initial begin #200_000_000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
