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
reg [6:0] Opcode; wire ALUSrc_ref,MemtoReg_ref,RegWrite_ref,MemRead_ref,MemWrite_ref,Branch_ref,JalrSel_ref;
wire [1:0] ALUOp_ref,RWSel_ref; wire ALUSrc_dut,MemtoReg_dut,RegWrite_dut,MemRead_dut,MemWrite_dut,Branch_dut,JalrSel_dut;
wire [1:0] ALUOp_dut,RWSel_dut;
RefModule r(.*,.ALUSrc(ALUSrc_ref),.MemtoReg(MemtoReg_ref),.RegWrite(RegWrite_ref),.MemRead(MemRead_ref),.MemWrite(MemWrite_ref),.ALUOp(ALUOp_ref),.Branch(Branch_ref),.JalrSel(JalrSel_ref),.RWSel(RWSel_ref));
TopModule d(.*,.ALUSrc(ALUSrc_dut),.MemtoReg(MemtoReg_dut),.RegWrite(RegWrite_dut),.MemRead(MemRead_dut),.MemWrite(MemWrite_dut),.ALUOp(ALUOp_dut),.Branch(Branch_dut),.JalrSel(JalrSel_dut),.RWSel(RWSel_dut));
integer i; initial begin for(i=0;i<256;i=i+1)begin Opcode=i[6:0];#1;`CHECK(ALUSrc)`CHECK(MemtoReg)`CHECK(RegWrite)`CHECK(MemRead)`CHECK(MemWrite)`CHECK(ALUOp)`CHECK(Branch)`CHECK(JalrSel)`CHECK(RWSel) end $finish;end
final $display("Mismatches: %0d in %0d samples",tb_errors,tb_samples);
endmodule
