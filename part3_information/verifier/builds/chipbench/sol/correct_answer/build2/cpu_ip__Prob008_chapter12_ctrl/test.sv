`timescale 1ns/1ps
module tb;
reg  rst;
reg [31:0] excepttype_i;
reg [31:0] cp0_epc_i;
reg  stallreq_from_if;
reg  stallreq_from_id;
reg  stallreq_from_ex;
reg  stallreq_from_mem;
wire [31:0] new_pc_ref, new_pc_dut;
wire  flush_ref, flush_dut;
wire [5:0] stall_ref, stall_dut;
RefModule ref_i(.rst(rst),.excepttype_i(excepttype_i),.cp0_epc_i(cp0_epc_i),.stallreq_from_if(stallreq_from_if),.stallreq_from_id(stallreq_from_id),.stallreq_from_ex(stallreq_from_ex),.stallreq_from_mem(stallreq_from_mem),.new_pc(new_pc_ref),.flush(flush_ref),.stall(stall_ref));
TopModule dut_i(.rst(rst),.excepttype_i(excepttype_i),.cp0_epc_i(cp0_epc_i),.stallreq_from_if(stallreq_from_if),.stallreq_from_id(stallreq_from_id),.stallreq_from_ex(stallreq_from_ex),.stallreq_from_mem(stallreq_from_mem),.new_pc(new_pc_dut),.flush(flush_dut),.stall(stall_dut));
integer errors=0,samples=0;
task check; begin samples=samples+1;
if (new_pc_dut !== new_pc_ref) begin errors=errors+1; if (errors<8) $display("Mismatch new_pc at %0t: ref=%h dut=%h",$time,new_pc_ref,new_pc_dut); end
if (flush_dut !== flush_ref) begin errors=errors+1; if (errors<8) $display("Mismatch flush at %0t: ref=%h dut=%h",$time,flush_ref,flush_dut); end
if (stall_dut !== stall_ref) begin errors=errors+1; if (errors<8) $display("Mismatch stall at %0t: ref=%h dut=%h",$time,stall_ref,stall_dut); end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #200000; $display("TIMEOUT"); $finish; end
integer k; initial begin
excepttype_i=0;
cp0_epc_i=0;
stallreq_from_if=0;
stallreq_from_id=0;
stallreq_from_ex=0;
stallreq_from_mem=0;
rst=0;
for(k=0;k<600;k=k+1) begin
excepttype_i=(k%29<6)?((k%29==0)?1:((k%29==1)?8:((k%29==2)?10:((k%29==3)?12:((k%29==4)?13:14))))):0;
cp0_epc_i=$urandom;
stallreq_from_if=$urandom;
stallreq_from_id=$urandom;
stallreq_from_ex=$urandom;
stallreq_from_mem=$urandom;
rst=(k%29==3)?1:0;
#2; check(); end $finish; end
endmodule
