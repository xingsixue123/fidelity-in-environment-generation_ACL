`timescale 1ns/1ps
`default_nettype wire
module tb;
  reg clk = 0;
  always #5 clk = ~clk;                // posedge at 5, 15, 25, ...

  reg  rst;
  wire out_ref, out_dut;

  RefModule u_ref (.clk_in(clk), .rst(rst), .clk_out7(out_ref));
  TopModule u_dut (.clk_in(clk), .rst(rst), .clk_out7(out_dut));

  // The prompt does not say whether rst is sync or async: after rst goes low do not compare until the first posedge AND the
  // following negedge have passed (a sync-reset design clears its posedge flops at the posedge and its negedge flops at the negedge).
  // Reset pulses are always held low for >= 2 full clock cycles, so every style is back in the identical reset state.
  reg [1:0] pst = 2;
  always @(negedge rst) pst = 2;
  always @(posedge clk) if (pst == 2) pst = 1;
  always @(negedge clk) if (pst == 1) pst = 0;

  integer errors = 0, samples = 0;
  reg chk_en = 0;
  task automatic compare;
    if (chk_en && pst == 0) begin
      samples++;
      if (out_ref !== 1'bx && out_ref !== 1'bz && out_ref !== out_dut) begin
        errors++;
        if (errors <= 10) $display("MISMATCH t=%0t rst=%b clk_out7 ref=%b dut=%b", $time, rst, out_ref, out_dut);
      end
    end
  endtask
  // 4 samples per cycle: posedge+1, posedge+3, negedge+1, posedge+9 (the output only changes exactly at clock edges)
  always @(posedge clk) begin #1 compare; #2 compare; end
  always @(negedge clk) begin #1 compare; #3 compare; end

  // assert rst at posedge+off (off = 2 or 7), keep it low for 5*m ns (m >= 4: at least two clock cycles), release at +2 or +7 of a cycle
  task automatic rst_pulse(input integer off, input integer m);
    begin
      @(posedge clk); #(off);
      rst = 0;
      #(5 * m);
      rst = 1;
    end
  endtask
  task automatic run(input integer n);
    repeat (n) @(posedge clk);
  endtask

  integer k, o, m;
  initial begin
    rst = 0;
    run(4); #2;
    rst = 1;
    chk_en = 1;
    run(64);                                  // > 9 output periods

    // reset applied at every phase of the 7-cycle counter (both half cycles), assorted pulse lengths and release points
    for (k = 0; k < 22; k++) begin
      for (o = 0; o < 2; o++) begin
        for (m = 4; m <= 7; m++) begin
          run(1 + k);
          rst_pulse((o == 0) ? 2 : 7, m + ((k % 3) * 2));
          run(16 + (k % 5));
        end
      end
    end
    // random resets
    for (k = 0; k < 120; k++) begin
      run($urandom % 18);
      rst_pulse(($urandom % 2) ? 2 : 7, 4 + ($urandom % 10));
      run($urandom % 12);
    end
    run(140);                                 // long undisturbed run
    @(posedge clk); #9;
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule
