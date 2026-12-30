`timescale 1ps/1ps
module tb;
  logic [31:0] SrcA,SrcB; logic [3:0] Operation; wire [31:0] ALUResult,rALUResult;
  integer errors=0,samples=0,op,k;
  RefModule refm(SrcA,SrcB,Operation,ALUResult);
  TopModule dut(.SrcA(SrcA),.SrcB(SrcB),.Operation(Operation),.ALUResult(rALUResult));
  initial begin
    for(op=0;op<16;op=op+1) begin
      Operation=op;
      if(op!=11) begin
        SrcA=32'h80000000; SrcB=32'hffffffff; #1; samples=samples+1; if(ALUResult!==rALUResult) errors=errors+1;
        SrcA=32'h7fffffff; SrcB=32'h0000001f; #1; samples=samples+1; if(ALUResult!==rALUResult) errors=errors+1;
        for(k=0;k<100;k=k+1) begin SrcA=$urandom; SrcB=$urandom; #1; samples=samples+1; if(ALUResult!==rALUResult) errors=errors+1; end
      end
    end
  end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
