`timescale 1ns/1ps
`default_nettype wire
module tb;
  reg clk = 0;
  always #5 clk = ~clk;                // posedge at 5, 15, 25, ...

  reg  rst;
  wire out_ref, out_dut;

  RefModule u_ref (.clk_in(clk), .rst(rst), .clk_out(out_ref));
  TopModule u_dut (.clk_in(clk), .rst(rst), .clk_out(out_dut));

  // The prompt does not say sync or async: after rst goes low do not compare until the first posedge has passed.
  // Every reset pulse is held low across at least one posedge.
  reg pend = 1;
  always @(negedge rst) pend = 1;
  always @(posedge clk) pend = 0;

  integer errors = 0, samples = 0;
  reg chk_en = 0;
  task automatic compare;
    if (chk_en && !pend) begin
      samples++;
      if (out_ref !== 1'bx && out_ref !== 1'bz && out_ref !== out_dut) begin
        errors++;
        if (errors <= 10) $display("MISMATCH t=%0t rst=%b clk_out ref=%b dut=%b", $time, rst, out_ref, out_dut);
      end
    end
  endtask
  // 4 samples per cycle (posedge+1, +3, negedge+1, +9); the output only changes at posedge
  always @(posedge clk) begin #1 compare; #2 compare; end
  always @(negedge clk) begin #1 compare; #3 compare; end

  // assert rst at posedge+off (off = 2 or 7) and keep it low for 5*m ns (m >= 3), release at +2 or +7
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
    run(87 * 4 + 5);                           // four complete 87-cycle rounds (40 output periods, 3x8 + 7x9 each)

    // reset at every one of the 87 round phases, both assertion offsets; short run after it checks the restart phase
    for (k = 0; k < 87; k++) begin
      for (o = 0; o < 2; o++) begin
        run(k);
        rst_pulse((o == 0) ? 2 : 7, 3 + ((k + o) % 4));
        run(12 + (k % 5));
      end
    end
    // reset then a long observation of 1.5 rounds, several pulse lengths
    for (k = 0; k < 6; k++) begin
      run(3 * k + 1);
      rst_pulse((k % 2) ? 2 : 7, 3 + 5 * k);
      run(87 + 45);
    end
    // reset in each of the periods' boundary neighbourhoods (cyc 20..30, 80..90), then run through the 8->9 switch
    for (k = 20; k < 32; k++) begin
      run(k);
      rst_pulse(2, 3);
      run(40);
      run(k);
      rst_pulse(7, 4);
      run(30);
    end
    // random resets
    for (k = 0; k < 120; k++) begin
      run($urandom % 100);
      rst_pulse(($urandom % 2) ? 2 : 7, 3 + ($urandom % 10));
      run($urandom % 30);
    end
    rst_pulse(2, 3);
    run(87 * 30);                              // final long undisturbed run (30 rounds): catches slowly drifting round lengths
    @(posedge clk); #9;
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule
