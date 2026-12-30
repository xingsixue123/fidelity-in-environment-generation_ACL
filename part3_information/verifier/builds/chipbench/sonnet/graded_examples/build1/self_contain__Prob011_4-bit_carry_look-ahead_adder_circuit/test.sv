`timescale 1ns/1ps
`default_nettype wire
module tb;
  reg [3:0] A_in, B_in;
  reg       C_1;
  wire [3:0] S_ref, S_dut;
  wire       CO_ref, CO_dut;

  RefModule u_ref (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_ref), .CO(CO_ref));
  TopModule u_dut (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_dut), .CO(CO_dut));

  integer errors = 0, samples = 0;
  reg chk_en = 0;
  task automatic compare;
    if (chk_en) begin
      samples++;
      if ({S_ref, CO_ref} !== {S_dut, CO_dut}) begin
        errors++;
        if (errors <= 10)
          $display("MISMATCH t=%0t A=%0d B=%0d Cin=%b ref S=%b CO=%b dut S=%b CO=%b",
                   $time, A_in, B_in, C_1, S_ref, CO_ref, S_dut, CO_dut);
      end
    end
  endtask

  // purely combinational: sample 3 ns after every input change and again just before the next change
  task automatic apply(input [3:0] a, input [3:0] b, input c);
    begin
      A_in = a; B_in = b; C_1 = c;
      #3 compare;
      #6 compare;
      #1;
    end
  endtask

  integer perm [0:511];
  initial begin
    A_in = 0; B_in = 0; C_1 = 0;
    #1 chk_en = 1;
    // exhaustive, ascending order: all 2^9 combinations of A, B, carry-in
    for (int v = 0; v < 512; v++) apply(v[3:0], v[7:4], v[8]);
    // exhaustive again in a pseudo-random order (large input jumps between consecutive vectors)
    for (int v = 0; v < 512; v++) perm[v] = v;
    for (int v = 511; v > 0; v--) begin
      int j, t;
      j = $urandom % (v + 1);
      t = perm[v]; perm[v] = perm[j]; perm[j] = t;
    end
    for (int v = 0; v < 512; v++) apply(perm[v][3:0], perm[v][7:4], perm[v][8]);
    // single-input toggles from a fixed base (propagate chain / carry ripple cases)
    apply(4'b1111, 4'b0000, 1'b0); apply(4'b1111, 4'b0000, 1'b1); apply(4'b1111, 4'b0000, 1'b0);
    apply(4'b0111, 4'b1000, 1'b1); apply(4'b0111, 4'b1000, 1'b0); apply(4'b1111, 4'b1111, 1'b1);
    for (int k = 0; k < 300; k++) apply($urandom, $urandom, $urandom);
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule
