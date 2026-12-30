`timescale 1ps/1ps
module tb;
  logic [1:0] ALUOp; logic [6:0] Funct7; logic [2:0] Funct3; wire [3:0] Operation,rOperation;
  integer errors=0,samples=0,a,f,k;
  RefModule refm(ALUOp,Funct7,Funct3,Operation);
  TopModule dut(.ALUOp(ALUOp),.Funct7(Funct7),.Funct3(Funct3),.Operation(rOperation));
  initial begin
    for(a=0;a<4;a=a+1) for(f=0;f<8;f=f+1) begin
      ALUOp=a;Funct3=f;
      Funct7=0;#1;samples=samples+1;if(Operation!==rOperation)errors=errors+1;
      Funct7=7'b0100000;#1;samples=samples+1;if(Operation!==rOperation)errors=errors+1;
      Funct7=7'b1111111;#1;samples=samples+1;if(Operation!==rOperation)errors=errors+1;
      for(k=0;k<10;k=k+1)begin Funct7=$urandom;#1;samples=samples+1;if(Operation!==rOperation)errors=errors+1;end
    end
  end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
