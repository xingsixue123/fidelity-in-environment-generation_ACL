`timescale 1ps/1ps
module tb;
logic [8:0] Cur_PC; logic [31:0] Imm,AluResult; logic JalrSel,Branch;
logic [31:0] ref_PC_Imm,ref_PC_Four,ref_BrPC,dut_PC_Imm,dut_PC_Four,dut_BrPC;
logic ref_PcSel,dut_PcSel; int errors,samples;
task compare;
if({ref_PC_Imm,ref_PC_Four,ref_BrPC,ref_PcSel} !== {dut_PC_Imm,dut_PC_Four,dut_BrPC,dut_PcSel}) begin
 if(!errors) $display("First mismatch pc=%h imm=%h b=%b j=%b alu=%h",Cur_PC,Imm,Branch,JalrSel,AluResult);
 errors++;
end samples++;
endtask
initial begin
 repeat (4000) begin Cur_PC=$urandom_range(0,511); Imm=$urandom; AluResult=$urandom; Branch=$urandom; JalrSel=$urandom; #1 compare; end
 $display("Mismatches: %0d in %0d samples",errors,samples); $finish;
end
RefModule ref_i(.Cur_PC,.Imm,.JalrSel,.Branch,.AluResult,.PC_Imm(ref_PC_Imm),.PC_Four(ref_PC_Four),.BrPC(ref_BrPC),.PcSel(ref_PcSel));
TopModule dut_i(.Cur_PC,.Imm,.JalrSel,.Branch,.AluResult,.PC_Imm(dut_PC_Imm),.PC_Four(dut_PC_Four),.BrPC(dut_BrPC),.PcSel(dut_PcSel));
endmodule
