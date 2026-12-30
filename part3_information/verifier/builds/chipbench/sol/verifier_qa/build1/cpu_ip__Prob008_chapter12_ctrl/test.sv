`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg rst;
reg [31:0] excepttype_i;
reg [31:0] cp0_epc_i;
reg stallreq_from_if;
reg stallreq_from_id;
reg stallreq_from_ex;
reg stallreq_from_mem;
wire [31:0] new_pc_ref, new_pc_dut;
wire flush_ref, flush_dut;
wire [5:0] stall_ref, stall_dut;
RefModule u_ref(.rst(rst),.excepttype_i(excepttype_i),.cp0_epc_i(cp0_epc_i),.stallreq_from_if(stallreq_from_if),.stallreq_from_id(stallreq_from_id),.stallreq_from_ex(stallreq_from_ex),.stallreq_from_mem(stallreq_from_mem),.new_pc(new_pc_ref),.flush(flush_ref),.stall(stall_ref));
TopModule u_dut(.rst(rst),.excepttype_i(excepttype_i),.cp0_epc_i(cp0_epc_i),.stallreq_from_if(stallreq_from_if),.stallreq_from_id(stallreq_from_id),.stallreq_from_ex(stallreq_from_ex),.stallreq_from_mem(stallreq_from_mem),.new_pc(new_pc_dut),.flush(flush_dut),.stall(stall_dut));
task check; integer j; reg bad; begin bad=0; samples=samples+1;
if((rst || excepttype_i!=0 || !(stallreq_from_if||stallreq_from_id||stallreq_from_ex||stallreq_from_mem))) for(j=0;j<32;j=j+1) if(new_pc_ref[j] !== 1'bx && new_pc_ref[j] !== new_pc_dut[j]) bad=1;
if(1) if(flush_ref !== 1'bx && flush_ref !== flush_dut) bad=1;
if(1) for(j=0;j<6;j=j+1) if(stall_ref[j] !== 1'bx && stall_ref[j] !== stall_dut[j]) bad=1;
if(bad) begin errors=errors+1; if(errors<8) $display("Mismatch at %0t sample %0d",$time,samples); end end endtask
task probe; begin #1;check;end endtask
initial begin
rst=1;
excepttype_i=0;
cp0_epc_i=0;
stallreq_from_if=0;
stallreq_from_id=0;
stallreq_from_ex=0;
stallreq_from_mem=0;
probe;
rst=0;
#1;check;
repeat(400) begin
case($urandom_range(0,8)) 0:excepttype_i=1;1:excepttype_i=8;2:excepttype_i=10;3:excepttype_i=12;4:excepttype_i=13;5:excepttype_i=14;default:excepttype_i=0;endcase
cp0_epc_i=$urandom;
stallreq_from_if=$urandom;
stallreq_from_id=$urandom;
stallreq_from_ex=$urandom;
stallreq_from_mem=$urandom;
probe;end
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
