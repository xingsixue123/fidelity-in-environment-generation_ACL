`timescale 1ns/1ps
module tb;
  reg [31:0] SrcA, SrcB;
  reg [3:0] Operation;
  wire [31:0] ref_out, dut_out;
  integer errors = 0, samples = 0;
  integer i, op;

  RefModule r(.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ref_out));
  TopModule d(.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(dut_out));

  task automatic chk;
    begin
      samples = samples + 1;
      if (ref_out !== dut_out) begin
        if (errors < 10) $display("MISMATCH at %0t: op=%0d A=%h B=%h ref=%h dut=%h",
                                  $time, Operation, SrcA, SrcB, ref_out, dut_out);
        errors = errors + 1;
      end
    end
  endtask

  initial begin
    SrcA = 0; SrcB = 0; Operation = 0;
    for (op = 0; op < 16; op = op + 1) begin
      if (op != 11) begin
        Operation = op[3:0];
        // Signed and unsigned corner cases
        SrcA = 32'h80000000; SrcB = 32'h7fffffff; #1; chk;
        SrcA = 32'hffffffff; SrcB = 32'h00000001; #1; chk;
        SrcA = 32'h00000000; SrcB = 32'hffffffff; #1; chk;
        SrcA = 32'h12345678; SrcB = 32'h00000020; #1; chk;
        SrcA = 32'hdeadbeef; SrcB = 32'h0000001f; #1; chk;
        for (i = 0; i < 500; i = i + 1) begin
          SrcA = $urandom; SrcB = $urandom;
          #1; chk;
        end
      end
    end
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
