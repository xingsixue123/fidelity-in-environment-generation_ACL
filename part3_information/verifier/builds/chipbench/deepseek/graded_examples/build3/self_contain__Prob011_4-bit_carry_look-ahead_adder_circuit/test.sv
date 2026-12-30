`timescale 1ns/1ps
module tb;
  reg [3:0] A_in, B_in;
  reg C_1;
  wire [3:0] ref_S, dut_S;
  wire ref_CO, dut_CO;
  integer errors = 0, samples = 0;
  integer i;

  RefModule r(.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(ref_S), .CO(ref_CO));
  TopModule d(.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(dut_S), .CO(dut_CO));

  task automatic chk;
    begin
      samples = samples + 1;
      if (ref_S !== dut_S || ref_CO !== dut_CO) begin
        if (errors < 10) $display("MISMATCH at %0t: A=%h B=%h Ci=%b ref=%h/%b dut=%h/%b",
                                  $time, A_in, B_in, C_1, ref_S, ref_CO, dut_S, dut_CO);
        errors = errors + 1;
      end
    end
  endtask

  initial begin
    A_in = 0; B_in = 0; C_1 = 0;
    for (i = 0; i < 512; i = i + 1) begin
      {C_1, B_in, A_in} = i[8:0];
      #1; chk;
    end
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
