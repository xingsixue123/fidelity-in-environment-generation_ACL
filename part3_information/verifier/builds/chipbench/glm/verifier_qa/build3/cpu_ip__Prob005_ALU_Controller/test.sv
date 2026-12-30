`timescale 1ps/1ps
module tb;
logic [1:0] ALUOp; logic [6:0] Funct7; logic [2:0] Funct3;
logic [3:0] ref_Operation,dut_Operation; int errors,samples;
task compare; if(ref_Operation!==dut_Operation) begin if(!errors) $display("First mismatch op=%b f7=%b f3=%b ref=%b dut=%b",ALUOp,Funct7,Funct3,ref_Operation,dut_Operation); errors++; end samples++; endtask
initial begin
 repeat (4000) begin ALUOp=$urandom_range(0,3); Funct7=$urandom; Funct3=$urandom_range(0,7); #1 compare; end
 $display("Mismatches: %0d in %0d samples",errors,samples); $finish;
end
RefModule ref_i(.ALUOp,.Funct7,.Funct3,.Operation(ref_Operation));
TopModule dut_i(.ALUOp,.Funct7,.Funct3,.Operation(dut_Operation));
endmodule
