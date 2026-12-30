`timescale 1ns/1ps
module tb;
reg tb_clk=0; initial forever #5 tb_clk=~tb_clk;
reg  rst;
reg  stallreq_from_if;
reg  stallreq_from_id;
reg  stallreq_from_ex;
reg  stallreq_from_mem;
reg [31:0] excepttype_i;
reg [31:0] cp0_epc_i;
wire [31:0] new_pc_ref, new_pc_dut;
wire  flush_ref, flush_dut;
wire [5:0] stall_ref, stall_dut;
RefModule ref_inst(.rst(rst),.stallreq_from_if(stallreq_from_if),.stallreq_from_id(stallreq_from_id),.stallreq_from_ex(stallreq_from_ex),.stallreq_from_mem(stallreq_from_mem),.excepttype_i(excepttype_i),.cp0_epc_i(cp0_epc_i),.new_pc(new_pc_ref),.flush(flush_ref),.stall(stall_ref));
TopModule dut_inst(.rst(rst),.stallreq_from_if(stallreq_from_if),.stallreq_from_id(stallreq_from_id),.stallreq_from_ex(stallreq_from_ex),.stallreq_from_mem(stallreq_from_mem),.excepttype_i(excepttype_i),.cp0_epc_i(cp0_epc_i),.new_pc(new_pc_dut),.flush(flush_dut),.stall(stall_dut));
integer errors=0,samples=0;
always @(posedge tb_clk or negedge tb_clk) begin
 #1; if($time>20 && (1'b1)) begin samples=samples+1; if({new_pc_ref,flush_ref,stall_ref} !== {new_pc_dut,flush_dut,stall_dut}) begin errors=errors+1; if(errors<12) $display("Mismatch at %0t ref=%h dut=%h",$time,{new_pc_ref,flush_ref,stall_ref},{new_pc_dut,flush_dut,stall_dut}); end end
end
integer step;
initial begin
 rst=1;
 stallreq_from_if=0;
 stallreq_from_id=0;
 stallreq_from_ex=0;
 stallreq_from_mem=0;
 excepttype_i=0;
 cp0_epc_i=0;
 #17;
 rst=0;
 for(step=0;step<1200;step=step+1) begin
 @(negedge tb_clk);
 rst=($urandom_range(0,149)==0)?1:0;
 stallreq_from_if=$urandom;
 stallreq_from_id=$urandom;
 stallreq_from_ex=$urandom;
 stallreq_from_mem=$urandom;
 case(step%20) 0:excepttype_i=0;1:excepttype_i=1;2:excepttype_i=8;3:excepttype_i=10;4:excepttype_i=12;5:excepttype_i=13;6:excepttype_i=14;default:excepttype_i=0;endcase
 cp0_epc_i=$urandom;
 end
 #3;$finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
