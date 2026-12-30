`timescale 1ns/1ps
module tb;
  reg [7:0] A;
  wire [15:0] ref_B, dut_B;
  integer errors = 0, samples = 0;
  integer i;

  RefModule r(.A(A), .B(ref_B));
  TopModule d(.A(A), .B(dut_B));

  task automatic chk;
    begin
      samples = samples + 1;
      if (ref_B !== dut_B) begin
        if (errors < 10) $display("MISMATCH at %0t: A=%h ref=%h dut=%h", $time, A, ref_B, dut_B);
        errors = errors + 1;
      end
    end
  endtask

  initial begin
    for (i = 0; i < 256; i = i + 1) begin
      A = i[7:0];
      #1; chk;
    end
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
