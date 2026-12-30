`timescale 1ns/1ps
module tb;

  reg A;
  reg B;
  reg Ci;
  wire D_ref, D_dut;
  wire Co_ref, Co_dut;

  integer errors = 0;
  integer samples = 0;

  task check;
    begin
      samples = samples + 1;
      if ({D_ref, Co_ref} !== {D_dut, Co_dut}) begin
        errors = errors + 1;
        if (errors <= 10) $display("MISMATCH t=%0t ref=%h dut=%h", $time, {D_ref, Co_ref}, {D_dut, Co_dut});
      end
    end
  endtask

  RefModule ref_module (
      .A(A),
      .B(B),
      .Ci(Ci),
      .D(D_ref),
      .Co(Co_ref)
  );
  TopModule dut (
      .A(A),
      .B(B),
      .Ci(Ci),
      .D(D_dut),
      .Co(Co_dut)
  );

  initial begin
    A = 0;
    B = 0;
    Ci = 0;
    begin : stim_blk
      integer i;
      for (i = 0; i < 8; i = i + 1) begin
        {A, B, Ci} = i[2:0];
        #1; check;
      end
      repeat (100) begin
        {A, B, Ci} = $urandom;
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
