`timescale 1ns/1ps
`default_nettype wire
module tb;
  reg clk = 0;
  always #5 clk = ~clk;                // posedge at 5, 15, 25, ...

  reg  rst_n;
  wire data_ref, data_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .data(data_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .data(data_dut));

  integer errors = 0, samples = 0;
  reg chk_en = 0;
  task automatic compare;
    if (chk_en) begin
      samples++;
      if (data_ref !== 1'bx && data_ref !== 1'bz && data_ref !== data_dut) begin
        errors++;
        if (errors <= 10) $display("MISMATCH t=%0t rst_n=%b data ref=%b dut=%b", $time, rst_n, data_ref, data_dut);
      end
    end
  endtask
  // 4 samples per cycle, never at an edge or at an input change (inputs change at posedge+2 / posedge+7)
  always @(posedge clk) begin #1 compare; #2 compare; end
  always @(negedge clk) begin #1 compare; #3 compare; end

  // reset is ASYNCHRONOUS per the prompt: assert at posedge+off (off = 2 or 7), keep low for 5*m ns, i.e. release at +2 or +7 of some cycle.
  // With m = 1 and off = 2 the low pulse contains no posedge at all.
  task automatic rst_pulse(input integer off, input integer m);
    begin
      @(posedge clk); #(off);
      rst_n = 0;
      #(5 * m);
      rst_n = 1;
    end
  endtask
  task automatic run(input integer n);    // n clock cycles with reset released
    repeat (n) @(posedge clk);
  endtask

  integer k, o, m;
  initial begin
    rst_n = 0;
    @(posedge clk); #1;                    // reset has been applied through one clock edge
    chk_en = 1;
    @(posedge clk); @(posedge clk); #2;
    rst_n = 1;
    run(40);                               // > 6 full periods

    // reset at every phase of the 6-cycle pattern, both assertion offsets, assorted lengths (incl. pulses without any posedge)
    for (k = 0; k < 14; k++) begin
      for (o = 0; o < 2; o++) begin
        for (m = 1; m <= 5; m++) begin
          run(k);
          rst_pulse((o == 0) ? 2 : 7, (m == 5) ? 7 : m);
          run(9 + (k % 3));
        end
      end
    end
    // reset right at the clock edge neighbourhood and long resets
    for (k = 0; k < 6; k++) begin
      run(k + 1);
      rst_pulse(2, 10 * (k + 1));
      run(13);
      rst_pulse(7, 10 * k + 5);
      run(14);
    end
    // random reset pulses
    for (k = 0; k < 150; k++) begin
      run($urandom % 9);
      rst_pulse(($urandom % 2) ? 2 : 7, 1 + ($urandom % 12));
      run($urandom % 5);
    end
    run(40);
    @(posedge clk); #9;
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule
