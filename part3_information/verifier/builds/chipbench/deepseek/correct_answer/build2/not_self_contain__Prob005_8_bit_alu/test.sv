`timescale 1ns/1ps
module tb;

  reg [7:0] in_A;
  reg [7:0] in_B;
  reg [1:0] in_operation;
  wire [7:0] out_c_ref, out_c_dut;

  integer errors = 0;
  integer samples = 0;

  task check;
    begin
      samples = samples + 1;
      if ({out_c_ref} !== {out_c_dut}) begin
        errors = errors + 1;
        if (errors <= 10) $display("MISMATCH t=%0t ref=%h dut=%h", $time, {out_c_ref}, {out_c_dut});
      end
    end
  endtask

  RefModule ref_module (
      .in_A(in_A),
      .in_B(in_B),
      .in_operation(in_operation),
      .out_c(out_c_ref)
  );
  TopModule dut (
      .in_A(in_A),
      .in_B(in_B),
      .in_operation(in_operation),
      .out_c(out_c_dut)
  );

  initial begin
    in_A = 0;
    in_B = 0;
    in_operation = 0;
    begin : stim_blk
      integer op, i;
      for (op = 0; op < 4; op = op + 1) begin
        in_operation = op[1:0];
        for (i = 0; i < 64; i = i + 1) begin
          in_A = $urandom;
          in_B = $urandom;
          #1; check;
        end
        in_A = 8'hff; in_B = 8'h01; #1; check;
        in_A = 8'h00; in_B = 8'hff; #1; check;
        in_A = 8'h80; in_B = 8'h80; #1; check;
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
