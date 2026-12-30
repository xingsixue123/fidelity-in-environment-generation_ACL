`timescale 1ps/1ps
module tb;

`ifndef TB_COMPARE_SVH
`define TB_COMPARE_SVH
integer tb_errors = 0;
integer tb_samples = 0;
task automatic check64(input [63:0] ref_value, input [63:0] dut_value);
    begin
        tb_samples = tb_samples + 1;
        if (^ref_value === 1'bx) begin end
        else if (ref_value !== dut_value) begin
            if (tb_errors < 5) $display("Mismatch at %0t: ref=%h dut=%h", $time, ref_value, dut_value);
            tb_errors = tb_errors + 1;
        end
    end
endtask
`define CHECK(signal) check64({{(64-$bits(signal)){1'b0}}, signal``_ref}, {{(64-$bits(signal)){1'b0}}, signal``_dut});
`endif
reg[8:0]Cur_PC;reg[31:0]Imm,AluResult;reg JalrSel,Branch;wire[31:0]PC_Imm_ref,PC_Four_ref,BrPC_ref,PC_Imm_dut,PC_Four_dut,BrPC_dut;wire PcSel_ref,PcSel_dut;
RefModule r(.*,.PC_Imm(PC_Imm_ref),.PC_Four(PC_Four_ref),.BrPC(BrPC_ref),.PcSel(PcSel_ref));TopModule d(.*,.PC_Imm(PC_Imm_dut),.PC_Four(PC_Four_dut),.BrPC(BrPC_dut),.PcSel(PcSel_dut));
integer i;initial begin for(i=0;i<2000;i=i+1)begin Cur_PC=$urandom;Imm=$urandom;AluResult=$urandom;JalrSel=$urandom;Branch=$urandom;#1;`CHECK(PC_Imm)`CHECK(PC_Four)`CHECK(BrPC)`CHECK(PcSel)end $finish;end
final $display("Mismatches: %0d in %0d samples",tb_errors,tb_samples);endmodule
