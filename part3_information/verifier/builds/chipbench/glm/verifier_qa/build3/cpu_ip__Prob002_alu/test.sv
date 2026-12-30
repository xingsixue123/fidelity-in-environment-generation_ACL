`timescale 1ps/1ps
module tb;
logic [31:0] SrcA,SrcB; logic [3:0] Operation; logic [31:0] ref_ALUResult,dut_ALUResult;
int errors,samples;
task compare; if(ref_ALUResult !== dut_ALUResult) begin if(!errors) $display("First mismatch op=%b A=%h B=%h ref=%h dut=%h",Operation,SrcA,SrcB,ref_ALUResult,dut_ALUResult); errors++; end samples++; endtask
initial begin
 repeat (2000) begin SrcA=$urandom; SrcB=$urandom; Operation=$urandom_range(0,15); #1 compare; end
 repeat (2000) begin SrcA=$urandom_range(-10,10); SrcB=$urandom_range(-10,10); Operation=$urandom_range(0,15); #1 compare; end
 $display("Mismatches: %0d in %0d samples",errors,samples); $finish;
end
RefModule ref_i(.SrcA,.SrcB,.Operation,.ALUResult(ref_ALUResult));
TopModule dut_i(.SrcA,.SrcB,.Operation,.ALUResult(dut_ALUResult));
endmodule
