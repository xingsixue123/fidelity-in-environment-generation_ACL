module RefModule(input[1:0]ALUOp,input[6:0]Funct7,input[2:0]Funct3,output reg[3:0]Operation);
always @* begin case(ALUOp)
0:Operation=4'b0010;1:case(Funct3)0,2,3:Operation=8;1:Operation=9;4:Operation=12;5:Operation=13;6:Operation=14;default:Operation=15;endcase
2:case(Funct3)0:Operation=(Funct7==7'b0100000)?6:2;1:Operation=4;2:Operation=12;3:Operation=14;4:Operation=3;
5:Operation=(Funct7==0)?5:(Funct7==7'b0100000)?7:0;6:Operation=1;default:Operation=0;endcase
default:Operation=10;endcase end
endmodule
