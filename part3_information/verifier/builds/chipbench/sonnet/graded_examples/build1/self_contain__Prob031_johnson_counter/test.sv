`timescale 1ns/1ps
`default_nettype wire
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg rst_n;
  wire [3:0] Q_ref, Q_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .Q(Q_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .Q(Q_dut));

  function automatic bit mism(input [63:0] r, input [63:0] d);
    mism = 0;
    if (r !== d) begin
      if ((^r) !== 1'bx) mism = 1;
      else
        for (int i = 0; i < 64; i++)
          if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) mism = 1;
    end
  endfunction

  integer errors = 0, samples = 0;
  reg chk_en = 0;
  task automatic compare;
    if (chk_en) begin
      samples++;
      if (mism(Q_ref, Q_dut)) begin
        errors++;
        if (errors <= 10) $display("MISMATCH t=%0t rst_n=%b Q ref=%b dut=%b", $time, rst_n, Q_ref, Q_dut);
      end
    end
  endtask
  // 4 sample points per cycle: posedge+1, +3, negedge+1 (+6), +9. rst_n changes only at +2 / +4 / +7.
  always @(posedge clk) begin #1 compare; #2 compare; end
  always @(negedge clk) begin #1 compare; #3 compare; end

  // One clock cycle: sets rst_n for the NEXT posedge.
  //   rt: when rst_n changes: 0 -> posedge+2, 1 -> +4, 2 -> +7, 3 -> low pulse from +2 to +7 (async reset with no clock edge inside)
  task automatic cyc(input rn, input integer rt);
    begin
      @(posedge clk); #2;
      if (rt == 0) rst_n = rn;
      if (rt == 3) rst_n = 0;
      #2;
      if (rt == 1) rst_n = rn;
      #3;
      if (rt == 2) rst_n = rn;
      if (rt == 3) rst_n = 1;
    end
  endtask

  task automatic run(input integer n);
    for (int k = 0; k < n; k++) cyc(1, $urandom % 3);
  endtask

  // len>=1: len clock edges with rst_n low (assertion time class rt); len==0: async pulse with no clock edge
  task automatic do_reset(input integer len, input integer rt);
    begin
      if (len == 0) cyc(1, 3);
      else for (int j = 0; j < len; j++) cyc(0, (j == 0) ? rt : 0);
    end
  endtask

  integer v;
  initial begin
    rst_n = 1;
    do_reset(3, 0);
    chk_en = 1;
    // free-running: several full 8-state periods
    run(40);
    // reset while the counter is in every state (counted from reset), every assertion class and several lengths
    for (v = 0; v < 8; v++) begin
      for (int rt = 0; rt < 3; rt++) begin
        do_reset(1, 0);
        run(v);
        do_reset(1 + ((v + rt) % 3), rt);
        run(10);
      end
    end
    // same states, async pulse with no clock edge during reset
    for (v = 0; v < 16; v++) begin
      do_reset(1, 0);
      run(v);
      do_reset(0, 0);
      run(9);
    end
    // reset deasserted at all three times in the cycle
    for (v = 0; v < 6; v++) begin
      do_reset(2, v % 3);
      run(5 + v);
      cyc(0, v % 3); cyc(0, 0); cyc(1, (v + 1) % 3);
      run(12);
    end
    // random runs with resets
    for (int k = 0; k < 3000; k++) begin
      if (($urandom % 100) < 6) do_reset($urandom % 4, $urandom % 3);
      else cyc(1, $urandom % 3);
    end
    for (int k = 0; k < 3000; k++) begin
      if (($urandom % 100) < 1) do_reset($urandom % 4, $urandom % 3);
      else cyc(1, $urandom % 3);
    end
    run(20);
    @(posedge clk); #9;
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule
