`timescale 1ns/1ps
module tb;
  reg [31:0] SrcA, SrcB;
  reg [3:0] Operation;
  wire [31:0] ALUResult_r, ALUResult_d;
  integer errors = 0, samples = 0, k;

  RefModule r(.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_r));
  TopModule d(.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_d));

  task automatic apply;
    input [31:0] a, b;
    input [3:0] op;
    begin
      SrcA = a; SrcB = b; Operation = op;
      #1;
      samples = samples + 1;
      if (ALUResult_r !== ALUResult_d) begin
        errors = errors + 1;
        if (errors < 8) $display("Mismatch a=%h b=%h op=%b ref=%h dut=%h", a,b,op,ALUResult_r,ALUResult_d);
      end
    end
  endtask

  initial begin
    SrcA = 0; SrcB = 0; Operation = 0;
    for (k = 0; k < 15; k = k + 1) begin
      apply(32'h00000000, 32'h00000000, (k >= 11) ? k+1 : k);
      apply(32'hFFFFFFFF, 32'h00000001, (k >= 11) ? k+1 : k);
      apply(32'h80000000, 32'h7FFFFFFF, (k >= 11) ? k+1 : k);
      apply(32'h12345678, 32'h0000001F, (k >= 11) ? k+1 : k);
    end
    for (k = 0; k < 5000; k = k + 1) begin
      Operation = $urandom % 15;
      if (Operation >= 11) Operation = Operation + 1;
      apply($urandom, $urandom, Operation);
    end
    $finish;
  end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
