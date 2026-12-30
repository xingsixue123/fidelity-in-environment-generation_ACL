`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg [1:0] ALUOp=0;
reg [6:0] Funct7=0;
reg [2:0] Funct3=0;
wire [3:0] Operation_r,Operation_d;
RefModule ref_inst(.ALUOp(ALUOp),.Funct7(Funct7),.Funct3(Funct3),.Operation(Operation_r));
TopModule dut_inst(.ALUOp(ALUOp),.Funct7(Funct7),.Funct3(Funct3),.Operation(Operation_d));
task check; begin samples=samples+1; if((Operation_r !== Operation_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "cpu_ip__Prob005_ALU_Controller",$time);end end endtask
integer k; initial begin
ALUOp=0;
Funct7=0;
Funct3=0;
for(k=0;k<500;k=k+1) begin #5;
ALUOp=((k/8)%4);
Funct7=(k%3==0?0:k%3==1?32:$random);
Funct3=(k%8);
#2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
