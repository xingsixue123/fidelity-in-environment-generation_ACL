`timescale 1ns/1ps
`default_nettype wire
module tb;
  reg  [7:0]  A;
  wire [15:0] B_ref, B_dut;

  RefModule u_ref (.A(A), .B(B_ref));
  TopModule u_dut (.A(A), .B(B_dut));

  function automatic bit mism(input [15:0] r, input [15:0] d);
    mism = 0;
    for (int i = 0; i < 16; i++)
      if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) mism = 1;
  endfunction

  integer errors = 0, samples = 0;
  reg chk_en = 0;
  task automatic compare;
    if (chk_en) begin
      samples++;
      if (mism(B_ref, B_dut)) begin
        errors++;
        if (errors <= 10) $display("MISMATCH t=%0t A=%0d ref=%0d dut=%0d", $time, A, B_ref, B_dut);
      end
    end
  endtask
  // purely combinational: sample 3 ns after each input change and again just before the next one
  task automatic apply(input [7:0] a);
    begin
      A = a;
      #3 compare;
      #6 compare;
      #1;
    end
  endtask

  integer v, k;
  initial begin
    A = 0;
    #1 chk_en = 1;
    // exhaustive, ascending
    for (v = 0; v < 256; v++) apply(v[7:0]);
    // exhaustive, descending
    for (v = 255; v >= 0; v--) apply(v[7:0]);
    // every single-bit / walking patterns / extremes
    for (v = 0; v < 8; v++) begin apply(8'd1 << v); apply(~(8'd1 << v)); apply((8'd1 << v) - 1); end
    apply(8'h00); apply(8'hFF); apply(8'h80); apply(8'h7F); apply(8'h55); apply(8'hAA);
    // random order transitions (value changes from arbitrary previous value)
    for (k = 0; k < 2000; k++) apply($urandom);
    // back-to-back repeated values
    for (k = 0; k < 20; k++) begin v = $urandom; apply(v[7:0]); apply(v[7:0]); end
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule
