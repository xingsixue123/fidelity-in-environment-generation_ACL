`timescale 1ns/1ps
module tb;

  reg [7:0] A;
  wire [15:0] B_ref, B_dut;

  integer errors = 0;
  integer samples = 0;

  task check;
    begin
      samples = samples + 1;
      if ({B_ref} !== {B_dut}) begin
        errors = errors + 1;
        if (errors <= 10) $display("MISMATCH t=%0t ref=%h dut=%h", $time, {B_ref}, {B_dut});
      end
    end
  endtask

  RefModule ref_module (
      .A(A),
      .B(B_ref)
  );
  TopModule dut (
      .A(A),
      .B(B_dut)
  );

  initial begin
    A = 0;
    begin : stim_blk
      integer i;
      for (i = 0; i < 256; i = i + 1) begin
        A = i[7:0];
        #1; check;
      end
      repeat (100) begin
        A = $urandom;
        #1; check;
      end
    end
    $finish;
  end

  initial begin
    #1000000;
    $display("TIMEOUT");
    $finish;
  end

  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
