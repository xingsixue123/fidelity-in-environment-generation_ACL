`timescale 1ns/1ps
`default_nettype wire
module tb;
  reg A, B, Ci;
  wire D_ref, Co_ref, D_dut, Co_dut;

  RefModule u_ref (.A(A), .B(B), .Ci(Ci), .D(D_ref), .Co(Co_ref));
  TopModule u_dut (.A(A), .B(B), .Ci(Ci), .D(D_dut), .Co(Co_dut));

  integer errors = 0, samples = 0;
  reg chk_en = 0;
  task automatic compare;
    if (chk_en) begin
      samples++;
      if (D_ref !== D_dut || Co_ref !== Co_dut) begin
        errors++;
        if (errors <= 10) $display("MISMATCH t=%0t A=%b B=%b Ci=%b ref D=%b Co=%b dut D=%b Co=%b", $time, A, B, Ci, D_ref, Co_ref, D_dut, Co_dut);
      end
    end
  endtask

  // purely combinational: sample 3 ns after every input change and again just before the next change
  task automatic apply(input [2:0] v);
    begin
      {A, B, Ci} = v;
      #3 compare;
      #6 compare;
      #1;
    end
  endtask

  initial begin
    {A, B, Ci} = 3'b000;
    #1 chk_en = 1;
    // every input combination in truth-table order
    for (int v = 0; v < 8; v++) apply(v[2:0]);
    // every ordered pair of input combinations (all 8x8 transitions, including no change and multi-bit changes)
    for (int p = 0; p < 8; p++)
      for (int q = 0; q < 8; q++) begin
        apply(p[2:0]);
        apply(q[2:0]);
      end
    // single-input toggling from every state (each input alone, both directions)
    for (int p = 0; p < 8; p++) begin
      apply(p[2:0]); apply(p[2:0] ^ 3'b100); apply(p[2:0]);
      apply(p[2:0] ^ 3'b010); apply(p[2:0]);
      apply(p[2:0] ^ 3'b001); apply(p[2:0]);
    end
    // random sequence
    for (int k = 0; k < 400; k++) apply($urandom);
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule
