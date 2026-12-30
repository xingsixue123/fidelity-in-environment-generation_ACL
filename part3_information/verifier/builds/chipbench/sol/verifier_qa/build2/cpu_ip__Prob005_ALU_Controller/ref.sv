module RefModule(ALUOp,Funct7,Funct3,Operation);
input [1:0] ALUOp;input [6:0] Funct7;input [2:0] Funct3;
output [3:0] Operation;
reg [3:0] Operation; always @* case(ALUOp) 0: Operation=2; 1: case(Funct3) 0,2,3:Operation=8; 1:Operation=9; 4:Operation=12; 5:Operation=13; 6:Operation=14; 7:Operation=15; endcase 2: case(Funct3) 0:Operation=Funct7==7'b0100000 ?6:2; 1:Operation=4; 2:Operation=12; 3:Operation=14; 4:Operation=3; 5:Operation=Funct7==0 ? 5:Funct7==7'b0100000 ?7:0; 6:Operation=1; 7:Operation=0; endcase 3:Operation=10; endcase
endmodule
