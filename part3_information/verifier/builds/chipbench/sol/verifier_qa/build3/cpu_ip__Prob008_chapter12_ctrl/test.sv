`timescale 1ns/1ps
module tb;
logic rst;
logic [31:0] excepttype_i;
logic [31:0] cp0_epc_i;
logic stallreq_from_if;
logic stallreq_from_id;
logic stallreq_from_ex;
logic stallreq_from_mem;
logic [31:0] new_pc_ref;
logic flush_ref;
logic [5:0] stall_ref;
logic [31:0] new_pc_dut;
logic flush_dut;
logic [5:0] stall_dut;
logic tick=0; always #5 tick=~tick;
RefModule good(.rst(rst),.excepttype_i(excepttype_i),.cp0_epc_i(cp0_epc_i),.stallreq_from_if(stallreq_from_if),.stallreq_from_id(stallreq_from_id),.stallreq_from_ex(stallreq_from_ex),.stallreq_from_mem(stallreq_from_mem),.new_pc(new_pc_ref),.flush(flush_ref),.stall(stall_ref));
TopModule dut(.rst(rst),.excepttype_i(excepttype_i),.cp0_epc_i(cp0_epc_i),.stallreq_from_if(stallreq_from_if),.stallreq_from_id(stallreq_from_id),.stallreq_from_ex(stallreq_from_ex),.stallreq_from_mem(stallreq_from_mem),.new_pc(new_pc_dut),.flush(flush_dut),.stall(stall_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; if(flush_ref !== 1'bx && flush_ref !== flush_dut) bad=1;
for(int k=0;k<6;k=k+1) if(stall_ref[k] !== 1'bx && stall_ref[k] !== stall_dut[k]) bad=1;
if(rst || excepttype_i || !(stallreq_from_if || stallreq_from_id || stallreq_from_ex || stallreq_from_mem)) begin for(int k=0;k<32;k=k+1) if(new_pc_ref[k] !== 1'bx && new_pc_ref[k] !== new_pc_dut[k]) bad=1;
 end samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge tick or negedge tick) begin #1; sample(); end
initial begin
rst=1;
excepttype_i=0; cp0_epc_i=0; stallreq_from_if=0; stallreq_from_id=0; stallreq_from_ex=0; stallreq_from_mem=0;
for(integer i=0;i<300;i=i+1) begin
  @(negedge tick);
  excepttype_i=$urandom;
cp0_epc_i=$urandom;
stallreq_from_if=$urandom;
stallreq_from_id=$urandom;
stallreq_from_ex=$urandom;
stallreq_from_mem=$urandom;
  rst=(i<2 || (i>=150 && i<152)) ? 1 : 0;
  
case(i%16)0:excepttype_i=1;1:excepttype_i=8;2:excepttype_i=10;3:excepttype_i=12;4:excepttype_i=13;5:excepttype_i=14;default:excepttype_i=0;endcase
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
