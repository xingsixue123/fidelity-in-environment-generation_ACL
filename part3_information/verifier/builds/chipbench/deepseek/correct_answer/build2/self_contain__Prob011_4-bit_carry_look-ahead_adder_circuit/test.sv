`timescale 1ns/1ps
module tb;

  reg [3:0] A_in;
  reg [3:0] B_in;
  reg C_1;
  wire [3:0] S_ref, S_dut;
  wire CO_ref, CO_dut;

  integer errors = 0;
  integer samples = 0;

  task check;
    begin
      samples = samples + 1;
      if ({S_ref, CO_ref} !== {S_dut, CO_dut}) begin
        errors = errors + 1;
        if (errors <= 10) $display("MISMATCH t=%0t ref=%h dut=%h", $time, {S_ref, CO_ref}, {S_dut, CO_dut});
      end
    end
  endtask

  RefModule ref_module (
      .A_in(A_in),
      .B_in(B_in),
      .C_1(C_1),
      .S(S_ref),
      .CO(CO_ref)
  );
  TopModule dut (
      .A_in(A_in),
      .B_in(B_in),
      .C_1(C_1),
      .S(S_dut),
      .CO(CO_dut)
  );

  initial begin
    A_in = 0;
    B_in = 0;
    C_1 = 0;
    begin : stim_blk
      integer i;
      for (i = 0; i < 512; i = i + 1) begin
        A_in = i[8:5];
        B_in = i[4:1];
        C_1 = i[0];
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
