`timescale 1ns/1ps
// Testbench for the 4-bit carry look-ahead adder (purely combinational).
// Every one of the 512 input combinations is applied several times (ascending, gray-code,
// pseudo-random order, each also starting from a different previous vector); outputs are compared 1ns
// and 9ns after every input change.
module tb;
  reg  [3:0] A_in, B_in;
  reg        C_1;
  wire [3:0] S_ref, S_dut;
  wire       CO_ref, CO_dut;

  RefModule u_ref (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_ref), .CO(CO_ref));
  TopModule u_dut (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_dut), .CO(CO_dut));

  integer errors  = 0;
  integer samples = 0;

  task automatic check;
    begin
      samples = samples + 1;
      if ({S_ref, CO_ref} !== {S_dut, CO_dut}) begin
        errors = errors + 1;
        if (errors <= 10)
          $display("MISMATCH t=%0t A=%b B=%b C1=%b | S ref=%b dut=%b | CO ref=%b dut=%b",
                   $time, A_in, B_in, C_1, S_ref, S_dut, CO_ref, CO_dut);
      end
    end
  endtask

  // apply a 9-bit vector {A,B,C1}, compare after 1 and 9 time units
  task automatic apply(input [8:0] v);
    begin
      {A_in, B_in, C_1} = v;
      #1 check;
      #8 check;
      #1;
    end
  endtask

  integer i, n;
  reg [31:0] seed = 32'h5eed_0011;
  reg [8:0]  v;
  initial begin
    A_in = 4'd0; B_in = 4'd0; C_1 = 1'b0;
    #10;
    // ascending order
    for (i = 0; i < 512; i = i + 1) apply(i[8:0]);
    // descending order
    for (i = 511; i >= 0; i = i - 1) apply(i[8:0]);
    // gray code order (single input bit toggles between consecutive vectors)
    for (i = 0; i < 512; i = i + 1) apply((i ^ (i >> 1)) & 9'h1FF);
    // each vector entered from its complement (all inputs toggle)
    for (i = 0; i < 512; i = i + 1) begin apply(~i[8:0]); apply(i[8:0]); end
    // pseudo-random order, several passes (multiplicative permutation of the 512 vectors)
    for (n = 0; n < 4; n = n + 1)
      for (i = 0; i < 512; i = i + 1) apply(((i * (2*n + 5)) + 37*n) & 9'h1FF);
    // fully random
    for (i = 0; i < 1500; i = i + 1) begin v = $random(seed); apply(v); end
    #10;
    $finish;
  end

  initial begin #5_000_000; $display("TIMEOUT"); $finish; end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
