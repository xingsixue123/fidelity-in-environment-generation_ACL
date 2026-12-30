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
reg rst,stallreq_from_if,stallreq_from_id,stallreq_from_ex,stallreq_from_mem;reg[31:0]excepttype_i,cp0_epc_i;wire[31:0]new_pc_ref,new_pc_dut;wire flush_ref,flush_dut;wire[5:0]stall_ref,stall_dut;
RefModule r(.*,.new_pc(new_pc_ref),.flush(flush_ref),.stall(stall_ref));TopModule d(.*,.new_pc(new_pc_dut),.flush(flush_dut),.stall(stall_dut));
integer i;initial begin rst=1;excepttype_i=0;cp0_epc_i=0;stallreq_from_if=0;stallreq_from_id=0;stallreq_from_ex=0;stallreq_from_mem=0;#1;`CHECK(new_pc)`CHECK(flush)`CHECK(stall)
for(i=0;i<2000;i=i+1)begin rst=0;cp0_epc_i=$urandom;case(i%12)0:excepttype_i=1;1:excepttype_i=8;2:excepttype_i=10;3:excepttype_i=12;4:excepttype_i=13;5:excepttype_i=14;default:excepttype_i=0;endcase
{stallreq_from_mem,stallreq_from_ex,stallreq_from_id,stallreq_from_if}=$urandom;#1;`CHECK(flush)`CHECK(stall)if(excepttype_i!=0)`CHECK(new_pc)end $finish;end
final $display("Mismatches: %0d in %0d samples",tb_errors,tb_samples);endmodule
