`timescale 1ns/1ps
// Testbench for B = A * 0xFB (Prob024): purely combinational, all 256 inputs applied exhaustively
// (ascending, descending, single-bit-flip / complement transitions, random order),
// compared 1, 3 and 6 time units after every input change.
module tb;
  reg  [7:0]  A;
  wire [15:0] B_ref, B_dut;

  RefModule u_ref (.A(A), .B(B_ref));
  TopModule u_dut (.A(A), .B(B_dut));

  integer errors = 0;
  integer samples = 0;

  function automatic bit same(input [15:0] r, input [15:0] d);
    integer i;
    begin
      same = 1'b1;
      for (i = 0; i < 16; i = i + 1)
        if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) same = 1'b0;
    end
  endfunction

  task automatic check;
    begin
      samples = samples + 1;
      if (!same(B_ref, B_dut)) begin
        errors = errors + 1;
        if (errors <= 10) $display("MISMATCH t=%0t A=%0d (%h) ref=%h dut=%h", $time, A, A, B_ref, B_dut);
      end
    end
  endtask

  task automatic apply(input [7:0] a);
    begin
      A = a;
      #1 check;
      #2 check;
      #3 check;
      #4;
    end
  endtask

  integer i, j;
  reg [31:0] seed = 32'hFB251FB2;
  reg [31:0] rv;

  initial begin
    A = 8'd0;
    #5;
    for (i = 0; i < 256; i = i + 1) apply(i[7:0]);
    for (i = 255; i >= 0; i = i - 1) apply(i[7:0]);
    // every value followed by each single-bit flip of itself and by its complement
    for (i = 0; i < 256; i = i + 1) begin
      for (j = 0; j < 8; j = j + 1) begin
        apply(i[7:0]);
        apply(i[7:0] ^ (8'd1 << j));
      end
      apply(i[7:0]);
      apply(~i[7:0]);
    end
    // random order, with repeats
    for (i = 0; i < 4000; i = i + 1) begin
      rv = $random(seed);
      apply(rv[7:0]);
      if (rv[9:8] == 2'd0) apply(rv[7:0]);
    end
    // directed corners again
    apply(8'h00); apply(8'hFF); apply(8'h01); apply(8'h80); apply(8'h7F); apply(8'h55); apply(8'hAA); apply(8'hFE);
    #10 $finish;
  end

  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
